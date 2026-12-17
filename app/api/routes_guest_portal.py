"""Independent public guest portal and staff QR management endpoints."""

import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agent.brain import process_with_brain
from app.api.routes_admin import require_staff
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import rate_limit
from app.models import (
    Conversation,
    ConversationStatus,
    Guest,
    GuestPortalToken,
    Hotel,
    Message,
    MessageDirection,
    MessageSender,
    Room,
    Task,
    GuestFeedback,
    TaskType,
)
from app.services.analytics import log_message_in, log_message_out_bot
from app.services.llm_client import LLMClient
from app.services.tasks import create_task_entry

logger = logging.getLogger("hotelbot.guest_portal")
router = APIRouter(tags=["guest-portal"])
admin_router = APIRouter(prefix="/api/admin/guest-portal", tags=["guest-portal-admin"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
SESSION_COOKIE = "guest_portal_session"
SESSION_MAX_AGE = 60 * 60 * 24 * 30
PORTAL_CHANNEL = "guest_portal"


@dataclass
class PortalContext:
    token: GuestPortalToken
    hotel: Hotel
    room: Optional[Room]
    token_hash: str


class CreatePortalTokenRequest(BaseModel):
    room_id: Optional[int] = None
    expires_in_days: int = Field(default=365, ge=1, le=730)


class GuestMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class GuestServiceRequest(BaseModel):
    category: Literal["HOUSEKEEPING", "MAINTENANCE", "OTHER"]
    description: str = Field(min_length=2, max_length=1000)


class GuestFeedbackRequest(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    text: Optional[str] = Field(default=None, max_length=3000)
    category: Optional[str] = Field(default=None, max_length=50)
    task_id: Optional[int] = Field(default=None, ge=1)
    language: Optional[str] = Field(default=None, max_length=10)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _normalize_datetime(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _resolve_portal_context(db: Session, raw_token: str) -> PortalContext:
    if not raw_token or len(raw_token) > 128:
        raise HTTPException(status_code=404, detail="Guest portal not found")

    token_hash = _hash_token(raw_token)
    token = db.query(GuestPortalToken).filter(GuestPortalToken.token_hash == token_hash).first()
    now = datetime.now(timezone.utc)
    if (
        not token
        or token.revoked_at is not None
        or (token.expires_at and _normalize_datetime(token.expires_at) <= now)
    ):
        raise HTTPException(status_code=404, detail="Guest portal not found")

    hotel = db.query(Hotel).filter(Hotel.id == token.hotel_id).first()
    if not hotel or not hotel.is_active:
        raise HTTPException(status_code=404, detail="Guest portal not found")

    room = None
    if token.room_id is not None:
        room = (
            db.query(Room)
            .filter(
                Room.id == token.room_id,
                Room.hotel_id == hotel.id,
                Room.is_active.is_(True),
            )
            .first()
        )
        if room is None:
            raise HTTPException(status_code=404, detail="Guest portal not found")

    return PortalContext(token=token, hotel=hotel, room=room, token_hash=token_hash)


def _session_id(request: Request) -> str:
    value = request.cookies.get(SESSION_COOKIE, "")
    if len(value) < 32 or len(value) > 80 or not all(c.isalnum() or c in "-_" for c in value):
        raise HTTPException(status_code=401, detail="Guest session is missing")
    return value


def _require_portal(
    request: Request,
    db: Session,
    raw_token: str,
) -> tuple[PortalContext, str]:
    context = _resolve_portal_context(db, raw_token)
    return context, _session_id(request)


def _portal_guest_hash(context: PortalContext, session_id: str) -> str:
    # Each QR token creates a separate guest session scope, even in the same browser.
    value = f"guest-portal:{context.token.public_id}:{session_id}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _get_or_create_conversation(
    db: Session, context: PortalContext, session_id: str
) -> tuple[Guest, Conversation]:
    guest_hash = _portal_guest_hash(context, session_id)
    guest = (
        db.query(Guest)
        .filter(Guest.hotel_id == context.hotel.id, Guest.phone_hash == guest_hash)
        .first()
    )
    if not guest:
        guest = Guest(hotel_id=context.hotel.id, phone_hash=guest_hash)
        db.add(guest)
        try:
            db.commit()
            db.refresh(guest)
        except IntegrityError:
            db.rollback()
            guest = (
                db.query(Guest)
                .filter(Guest.hotel_id == context.hotel.id, Guest.phone_hash == guest_hash)
                .first()
            )
            if not guest:
                raise

    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.hotel_id == context.hotel.id,
            Conversation.guest_id == guest.id,
            Conversation.channel == PORTAL_CHANNEL,
            Conversation.status.in_(
                [ConversationStatus.OPEN, ConversationStatus.ASSIGNED_TO_STAFF]
            ),
        )
        .order_by(Conversation.created_at.desc())
        .first()
    )
    if not conversation:
        conversation = Conversation(
            hotel_id=context.hotel.id,
            guest_id=guest.id,
            room_id=context.room.id if context.room else None,
            channel=PORTAL_CHANNEL,
            status=ConversationStatus.OPEN,
            current_handler="BOT",
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
    return guest, conversation


def _guest_features(hotel: Hotel) -> dict:
    hotel_settings = hotel.settings or {}
    menu = hotel_settings.get("hotel_products_text")
    menu = menu.strip() if isinstance(menu, str) else ""
    try:
        concierge = LLMClient().client is not None
    except Exception:
        concierge = False
    return {
        "concierge": concierge,
        "housekeeping": bool(hotel_settings.get("allow_housekeeping", False)),
        "room_service": bool(
            hotel_settings.get("allow_food_beverage", False) and menu and concierge
        ),
        "maintenance": True,
        "reception": True,
        "menu": menu if hotel_settings.get("allow_food_beverage", False) else "",
    }


def _guest_facts(hotel: Hotel) -> list[dict[str, str]]:
    profile = hotel.ai_profile
    hotel_settings = hotel.settings or {}
    fields = (
        (
            "wifi",
            "Wi-Fi",
            "واي فاي",
            profile.wifi_ssid if profile else hotel_settings.get("wifi_ssid"),
            profile.wifi_password if profile else hotel_settings.get("wifi_password"),
        ),
        (
            "breakfast",
            "Breakfast",
            "الإفطار",
            profile.breakfast_hours if profile else hotel_settings.get("breakfast_hours"),
            None,
        ),
        (
            "parking",
            "Parking",
            "مواقف السيارات",
            profile.parking_info if profile else hotel_settings.get("parking_info"),
            None,
        ),
        (
            "checkin",
            "Check-in",
            "تسجيل الوصول",
            hotel_settings.get("checkin_time"),
            None,
        ),
        (
            "checkout_time",
            "Check-out",
            "تسجيل المغادرة",
            hotel_settings.get("checkout_time"),
            None,
        ),
        (
            "late_checkout",
            "Late checkout",
            "تسجيل المغادرة المتأخر",
            profile.late_checkout_policy if profile else None,
            None,
        ),
    )
    result = []
    for key, label_en, label_ar, first, second in fields:
        values = [str(value).strip() for value in (first, second) if value and str(value).strip()]
        if values:
            result.append(
                {
                    "key": key,
                    "label_en": label_en,
                    "label_ar": label_ar,
                    "value": " · ".join(values),
                }
            )
    return result


def _public_base_url(request: Request) -> str:
    settings = get_settings()

    def usable_configured_url(value: str) -> Optional[str]:
        candidate = value.strip().rstrip("/")
        if not candidate:
            return None
        parsed = urlsplit(candidate)
        hostname = (parsed.hostname or "").rstrip(".").lower()
        if parsed.scheme not in {"http", "https"} or not hostname:
            return None
        # Ignore the template value copied from .env.example. The request host
        # is the correct fallback for localhost and reverse-tunnel testing.
        if hostname == "yourdomain.com" or hostname.endswith(".yourdomain.com"):
            return None
        return candidate

    configured = usable_configured_url(settings.public_api_base_url)
    oauth_base = usable_configured_url(settings.base_url)
    return configured or oauth_base or str(request.base_url).rstrip("/")


@router.get("/guest", response_class=HTMLResponse, include_in_schema=False)
def guest_portal_page(request: Request):
    page = templates.TemplateResponse(
        request=request,
        name="guest/portal.html",
        context={},
    )
    page.headers["Cache-Control"] = "no-store"
    page.headers["Referrer-Policy"] = "no-referrer"
    page.headers["X-Robots-Tag"] = "noindex, nofollow"
    return page


@router.get("/api/guest-portal/bootstrap")
def guest_portal_bootstrap(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    raw_token: str = Header(alias="X-Guest-Portal-Token"),
):
    context = _resolve_portal_context(db, raw_token)
    session_id = request.cookies.get(SESSION_COOKIE, "")
    valid_session = bool(
        32 <= len(session_id) <= 80 and all(c.isalnum() or c in "-_" for c in session_id)
    )
    if not valid_session:
        response.set_cookie(
            SESSION_COOKIE,
            secrets.token_urlsafe(32),
            max_age=SESSION_MAX_AGE,
            httponly=True,
            secure=(request.url.scheme == "https" or get_settings().environment == "production"),
            samesite="lax",
            path="/api/guest-portal",
        )
    response.headers["Cache-Control"] = "no-store"
    features = _guest_features(context.hotel)
    return {
        "hotel": {"name": context.hotel.name},
        "room": context.room.room_number if context.room else None,
        "features": features,
        "facts": _guest_facts(context.hotel),
    }


@router.get("/api/guest-portal/messages")
def guest_portal_messages(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    raw_token: str = Header(alias="X-Guest-Portal-Token"),
):
    response.headers["Cache-Control"] = "private, no-store"
    context, session_id = _require_portal(request, db, raw_token)
    guest_hash = _portal_guest_hash(context, session_id)
    guest = (
        db.query(Guest)
        .filter(Guest.hotel_id == context.hotel.id, Guest.phone_hash == guest_hash)
        .first()
    )
    if not guest:
        return {"messages": []}
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.hotel_id == context.hotel.id,
            Conversation.guest_id == guest.id,
            Conversation.channel == PORTAL_CHANNEL,
        )
        .order_by(Conversation.created_at.desc())
        .first()
    )
    if not conversation:
        return {"messages": []}
    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc())
        .limit(50)
        .all()
    )
    messages.reverse()
    return {
        "messages": [
            {
                "sender": (
                    message.sender_type.value
                    if hasattr(message.sender_type, "value")
                    else str(message.sender_type)
                ).lower(),
                "text": message.text,
                "created_at": message.created_at,
            }
            for message in messages
        ]
    }


@router.post("/api/guest-portal/messages")
def guest_portal_send_message(
    payload: GuestMessageRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    raw_token: str = Header(alias="X-Guest-Portal-Token"),
):
    response.headers["Cache-Control"] = "private, no-store"
    context, session_id = _require_portal(request, db, raw_token)
    message_text = payload.message.strip()
    if not message_text:
        raise HTTPException(status_code=422, detail="Message cannot be empty")
    if not _guest_features(context.hotel)["concierge"]:
        raise HTTPException(status_code=503, detail="The concierge is not configured")

    client_host = request.client.host if request.client else "unknown"
    request_hash = hashlib.sha256(
        f"{context.token_hash}:{session_id}:{client_host}".encode("utf-8")
    ).hexdigest()[:24]
    shared_hash = hashlib.sha256(f"{context.token_hash}:{client_host}".encode("utf-8")).hexdigest()[
        :24
    ]
    rate_limit(f"guest-portal-session:{request_hash}", limit=12, window_seconds=60)
    rate_limit(f"guest-portal-shared:{shared_hash}", limit=120, window_seconds=60)
    _guest, conversation = _get_or_create_conversation(db, context, session_id)
    incoming = Message(
        conversation_id=conversation.id,
        sender_type=MessageSender.GUEST,
        direction=MessageDirection.INCOMING,
        text=message_text,
        raw_payload_json={"source": PORTAL_CHANNEL},
    )
    db.add(incoming)
    db.commit()
    db.refresh(incoming)

    try:
        log_message_in(db, hotel_id=context.hotel.id, metadata={"conversation_id": conversation.id})
    except Exception as exc:
        logger.warning("Guest portal incoming analytics failed: %s", type(exc).__name__)

    if conversation.is_bot_paused:
        reply_text = "A hotel team member will reply here shortly."
        if context.hotel.interface_language == "ar":
            reply_text = "سيرد عليك أحد أعضاء فريق الفندق هنا قريبًا."
        reply = Message(
            conversation_id=conversation.id,
            sender_type=MessageSender.BOT,
            direction=MessageDirection.OUTGOING,
            text=reply_text,
        )
        db.add(reply)
        db.commit()
        return {"reply": reply.text}

    reply = process_with_brain(db, incoming)
    if not reply:
        raise HTTPException(status_code=503, detail="The concierge could not process the message")
    try:
        log_message_out_bot(
            db, hotel_id=context.hotel.id, metadata={"conversation_id": conversation.id}
        )
    except Exception as exc:
        logger.warning("Guest portal outgoing analytics failed: %s", type(exc).__name__)
    return {"reply": reply.text}


@router.post("/api/guest-portal/requests")
def guest_portal_create_request(
    payload: GuestServiceRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    raw_token: str = Header(alias="X-Guest-Portal-Token"),
):
    response.headers["Cache-Control"] = "private, no-store"
    context, session_id = _require_portal(request, db, raw_token)
    features = _guest_features(context.hotel)
    category = payload.category
    enabled = {
        "HOUSEKEEPING": features["housekeeping"],
        "MAINTENANCE": features["maintenance"],
        "OTHER": features["reception"],
    }
    if not enabled[category]:
        raise HTTPException(status_code=409, detail="This service is not available")
    if category == "HOUSEKEEPING" and not context.room:
        raise HTTPException(
            status_code=409, detail="Scan the QR code in your room to request this service"
        )

    client_host = request.client.host if request.client else "unknown"
    request_hash = hashlib.sha256(
        f"{context.token_hash}:{session_id}:{client_host}".encode("utf-8")
    ).hexdigest()[:24]
    shared_hash = hashlib.sha256(f"{context.token_hash}:{client_host}".encode("utf-8")).hexdigest()[
        :24
    ]
    rate_limit(f"guest-portal-request-session:{request_hash}", limit=6, window_seconds=300)
    rate_limit(f"guest-portal-request-shared:{shared_hash}", limit=60, window_seconds=300)
    _guest, conversation = _get_or_create_conversation(db, context, session_id)
    task_type = TaskType(category)
    room_number = context.room.room_number if context.room else None
    text = payload.description.strip()
    incoming = Message(
        conversation_id=conversation.id,
        sender_type=MessageSender.GUEST,
        direction=MessageDirection.INCOMING,
        text=text,
        raw_payload_json={"source": PORTAL_CHANNEL, "request_type": category},
    )
    db.add(incoming)
    try:
        task, ack = create_task_entry(
            db,
            context.hotel.id,
            None,
            task_type,
            {
                "source": PORTAL_CHANNEL,
                "room_number": room_number,
                "description": text,
                "conversation_id": conversation.id,
            },
            hotel=context.hotel,
            user_message_text=text,
            room_number=room_number,
            staff_language=context.hotel.staff_language,
        )
    except Exception as exc:
        db.rollback()
        logger.error("Guest portal task creation failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="The request could not be sent") from exc

    acknowledgement = Message(
        conversation_id=conversation.id,
        sender_type=MessageSender.BOT,
        direction=MessageDirection.OUTGOING,
        text=ack,
    )
    db.add(acknowledgement)
    db.commit()
    return {"status": task.status.value, "message": ack}


@router.post("/api/guest-portal/feedback", status_code=201)
def guest_portal_submit_feedback(
    payload: GuestFeedbackRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    raw_token: str = Header(alias="X-Guest-Portal-Token"),
):
    """Save guest feedback without turning it into a service task."""
    response.headers["Cache-Control"] = "private, no-store"
    context, session_id = _require_portal(request, db, raw_token)
    original_text = payload.text if payload.text and payload.text.strip() else None
    if payload.rating is None and original_text is None:
        raise HTTPException(status_code=422, detail="Provide a rating or feedback comment")

    client_host = request.client.host if request.client else "unknown"
    limit_key = hashlib.sha256(
        f"{context.token_hash}:{session_id}:{client_host}".encode("utf-8")
    ).hexdigest()[:24]
    rate_limit(f"guest-portal-feedback:{limit_key}", limit=5, window_seconds=3600)
    _guest, conversation = _get_or_create_conversation(db, context, session_id)

    related_task_id = None
    if payload.task_id is not None:
        related_task = (
            db.query(Task)
            .filter(
                Task.id == payload.task_id,
                Task.hotel_id == context.hotel.id,
                Task.payload_json["conversation_id"].astext == str(conversation.id),
            )
            .first()
        )
        if not related_task:
            raise HTTPException(status_code=404, detail="Related task not found")
        related_task_id = related_task.id

    feedback = GuestFeedback(
        hotel_id=context.hotel.id,
        conversation_id=conversation.id,
        task_id=related_task_id,
        rating=payload.rating,
        original_text=payload.text,
        category=payload.category.strip() if payload.category else None,
        source="GUEST_PORTAL",
        language=payload.language if payload.language in {"ar", "en"} else None,
    )
    db.add(feedback)
    try:
        db.commit()
        db.refresh(feedback)
    except Exception as exc:
        db.rollback()
        logger.error("Guest feedback save failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Feedback could not be saved") from exc
    return {"status": "saved", "feedback_id": feedback.id}


@admin_router.get("/rooms")
def list_guest_portal_rooms(db: Session = Depends(get_db), staff=Depends(require_staff)):
    if not staff:
        raise HTTPException(status_code=401, detail="Unauthorized")
    rooms = (
        db.query(Room)
        .filter(Room.hotel_id == staff.hotel_id, Room.is_active.is_(True))
        .order_by(Room.room_number.asc())
        .all()
    )
    return [{"id": room.id, "label": room.room_number} for room in rooms]


@admin_router.get("/tokens")
def list_guest_portal_tokens(db: Session = Depends(get_db), staff=Depends(require_staff)):
    if not staff:
        raise HTTPException(status_code=401, detail="Unauthorized")
    now = datetime.now(timezone.utc)
    records = (
        db.query(GuestPortalToken)
        .filter(GuestPortalToken.hotel_id == staff.hotel_id)
        .order_by(GuestPortalToken.created_at.desc())
        .all()
    )
    return [
        {
            "public_id": record.public_id,
            "room": record.room.room_number if record.room else None,
            "created_at": record.created_at,
            "expires_at": record.expires_at,
            "revoked": record.revoked_at is not None,
            "expired": bool(record.expires_at and _normalize_datetime(record.expires_at) <= now),
        }
        for record in records
    ]


@admin_router.post("/tokens")
def create_guest_portal_token(
    payload: CreatePortalTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
    staff=Depends(require_staff),
):
    if not staff:
        raise HTTPException(status_code=401, detail="Unauthorized")
    hotel = db.query(Hotel).filter(Hotel.id == staff.hotel_id).first()
    if not hotel:
        raise HTTPException(status_code=404, detail="Hotel not found")
    room = None
    if payload.room_id is not None:
        room = (
            db.query(Room)
            .filter(
                Room.id == payload.room_id,
                Room.hotel_id == staff.hotel_id,
                Room.is_active.is_(True),
            )
            .first()
        )
        if not room:
            raise HTTPException(status_code=404, detail="Room not found")

    raw_token = secrets.token_urlsafe(32)
    record = GuestPortalToken(
        public_id=secrets.token_urlsafe(18),
        hotel_id=staff.hotel_id,
        room_id=room.id if room else None,
        token_hash=_hash_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days),
    )
    db.add(record)
    try:
        db.commit()
        db.refresh(record)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=503, detail="Could not generate a portal QR")

    portal_url = f"{_public_base_url(request)}/guest#{raw_token}"
    return {
        "public_id": record.public_id,
        "portal_url": portal_url,
        "room": room.room_number if room else None,
        "expires_at": record.expires_at,
    }


@admin_router.delete("/tokens/{public_id}", status_code=204)
def revoke_guest_portal_token(
    public_id: str,
    db: Session = Depends(get_db),
    staff=Depends(require_staff),
):
    if not staff:
        raise HTTPException(status_code=401, detail="Unauthorized")
    record = (
        db.query(GuestPortalToken)
        .filter(
            GuestPortalToken.public_id == public_id,
            GuestPortalToken.hotel_id == staff.hotel_id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Portal QR not found")
    if record.revoked_at is None:
        record.revoked_at = datetime.now(timezone.utc)
        db.add(record)
        db.commit()
    return Response(status_code=204)
