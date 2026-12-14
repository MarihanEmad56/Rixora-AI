from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import urlsplit

from fastapi.testclient import TestClient

from app.api import routes_guest_portal as portal
from app.api.routes_admin import require_staff
from app.core.db import get_db
from app.main import app
from app.models import GuestPortalToken, Hotel, Room, TaskStatus, TaskType


class _Query:
    def __init__(self, result):
        self.result = result

    def filter(self, *expressions, **_kwargs):
        for expression in expressions:
            if self.result is None:
                break
            left = getattr(expression, "left", None)
            right = getattr(expression, "right", None)
            key = getattr(left, "key", None)
            operator = getattr(getattr(expression, "operator", None), "__name__", "")
            if not key:
                continue
            actual = getattr(self.result, key, None)
            if operator == "eq":
                expected = getattr(right, "value", None)
                if actual != expected:
                    self.result = None
            elif operator == "is_":
                right_name = type(right).__name__
                expected = True if right_name == "True_" else None
                if actual is not expected:
                    self.result = None
        return self

    def first(self):
        return self.result


class _PortalDb:
    def __init__(self, token, hotel, room=None):
        self.token = token
        self.hotel = hotel
        self.room = room
        self.added = []

    def query(self, model):
        if model is GuestPortalToken:
            return _Query(self.token)
        if model is Hotel:
            return _Query(self.hotel)
        if model is Room:
            return _Query(self.room)
        return _Query(None)

    def add(self, item):
        self.added.append(item)

    def commit(self):
        pass

    def refresh(self, item):
        pass


def _fixtures(*, revoked_at=None, expires_at=None, room=None):
    hotel = Hotel(id=41, name="Harbor House", is_active=True, settings={})
    token = GuestPortalToken(
        id=1,
        public_id="portal-public-id",
        hotel_id=41,
        room_id=room.id if room else None,
        token_hash=portal._hash_token("valid-portal-token"),
        revoked_at=revoked_at,
        expires_at=expires_at,
    )
    return token, hotel, room


def test_valid_portal_token_resolves_hotel_and_room():
    room = Room(id=9, hotel_id=41, room_number="120", is_active=True)
    token, hotel, _ = _fixtures(room=room)

    context = portal._resolve_portal_context(_PortalDb(token, hotel, room), "valid-portal-token")

    assert context.hotel.name == "Harbor House"
    assert context.room.room_number == "120"


def test_invalid_revoked_and_expired_portal_tokens_are_rejected():
    token, hotel, _ = _fixtures()
    db = _PortalDb(token, hotel)

    for raw, revoked, expiry in [
        ("wrong-token", None, None),
        ("valid-portal-token", datetime.now(timezone.utc), None),
        ("valid-portal-token", None, datetime.now(timezone.utc) - timedelta(seconds=1)),
    ]:
        token.revoked_at = revoked
        token.expires_at = expiry
        try:
            portal._resolve_portal_context(db, raw)
        except Exception as exc:
            assert getattr(exc, "status_code", None) == 404
        else:
            raise AssertionError("Invalid, revoked, and expired tokens must be rejected")


def test_token_cannot_resolve_room_from_another_hotel():
    room = Room(id=7, hotel_id=42, room_number="foreign", is_active=True)
    token, hotel, _ = _fixtures(room=Room(id=9, hotel_id=41, room_number="120", is_active=True))
    token.room_id = 9

    try:
        portal._resolve_portal_context(_PortalDb(token, hotel, room), "valid-portal-token")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 404
    else:
        raise AssertionError("A portal token must not resolve a room outside its hotel")


def test_bootstrap_creates_private_session_cookie_and_returns_scoped_hotel(monkeypatch):
    token, hotel, _ = _fixtures()
    db = _PortalDb(token, hotel)
    monkeypatch.setattr(portal, "_guest_features", lambda _hotel: {"concierge": False})
    app.dependency_overrides[get_db] = lambda: db
    try:
        response = TestClient(app).get(
            "/api/guest-portal/bootstrap",
            headers={"X-Guest-Portal-Token": "valid-portal-token"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["hotel"]["name"] == "Harbor House"
    assert response.headers["cache-control"] == "no-store"
    cookie = response.cookies.get(portal.SESSION_COOKIE)
    assert cookie and len(cookie) >= 32
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "/api/guest-portal" in response.headers["set-cookie"]


def test_public_messages_require_valid_token_and_session(monkeypatch):
    token, hotel, _ = _fixtures()
    db = _PortalDb(token, hotel)
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    try:
        no_session = client.get(
            "/api/guest-portal/messages",
            headers={"X-Guest-Portal-Token": "valid-portal-token"},
        )
        invalid_token = client.get(
            "/api/guest-portal/messages",
            headers={"X-Guest-Portal-Token": "wrong-token"},
            cookies={portal.SESSION_COOKIE: "s" * 40},
        )
    finally:
        app.dependency_overrides.clear()

    assert no_session.status_code == 401
    assert invalid_token.status_code == 404


def test_guest_page_is_public_but_admin_qr_endpoints_require_staff():
    db = _PortalDb(None, None)
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        page = client.get("/guest")
        admin = client.get("/api/admin/guest-portal/rooms")
    finally:
        app.dependency_overrides.clear()

    assert page.status_code == 200
    assert "guest_portal.js" in page.text
    assert page.headers["cache-control"] == "no-store"
    assert admin.status_code == 401


def test_staff_qr_uses_configured_public_application_url(monkeypatch):
    room = Room(id=9, hotel_id=41, room_number="120", is_active=True)
    token, hotel, _ = _fixtures(room=room)
    db = _PortalDb(token, hotel, room)
    monkeypatch.setattr(
        portal,
        "get_settings",
        lambda: SimpleNamespace(
            public_api_base_url="https://guest-app.example.test/",
            base_url="https://oauth.example.test",
        ),
    )
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_staff] = lambda: SimpleNamespace(hotel_id=41)
    try:
        response = TestClient(app).post(
            "/api/admin/guest-portal/tokens",
            json={"room_id": 9, "expires_in_days": 90},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    result = response.json()
    assert result["room"] == "120"
    assert result["portal_url"].startswith("https://guest-app.example.test/guest#")
    parsed_url = urlsplit(result["portal_url"])
    assert parsed_url.path == "/guest"
    raw_token = parsed_url.fragment
    created = next(item for item in db.added if isinstance(item, GuestPortalToken))
    assert created.room_id == room.id
    assert created.hotel_id == hotel.id
    assert created.token_hash == portal._hash_token(raw_token)
    assert created.token_hash != raw_token


def test_placeholder_public_url_falls_back_to_request_host(monkeypatch):
    from starlette.requests import Request

    monkeypatch.setattr(
        portal,
        "get_settings",
        lambda: SimpleNamespace(
            public_api_base_url="https://yourdomain.com",
            base_url="",
        ),
    )
    for scheme, host, port, expected in [
        ("http", "127.0.0.1", 8000, "http://127.0.0.1:8000"),
        ("https", "tunnel.example.test", 443, "https://tunnel.example.test"),
    ]:
        request = Request(
            {
                "type": "http",
                "scheme": scheme,
                "server": (host, port),
                "headers": [
                    (b"host", (host if port == 443 else f"{host}:{port}").encode())
                ],
            }
        )
        assert portal._public_base_url(request) == expected


def test_staff_cannot_create_a_qr_for_another_hotels_room():
    foreign_room = Room(id=12, hotel_id=42, room_number="foreign", is_active=True)
    token, hotel, _ = _fixtures()
    db = _PortalDb(token, hotel, foreign_room)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_staff] = lambda: SimpleNamespace(hotel_id=41)
    try:
        response = TestClient(app).post(
            "/api/admin/guest-portal/tokens",
            json={"room_id": 12},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert not any(isinstance(item, GuestPortalToken) for item in db.added)


def test_chat_endpoint_persists_message_and_uses_existing_ai_brain(monkeypatch):
    token, hotel, _ = _fixtures()
    db = _PortalDb(token, hotel)
    guest = SimpleNamespace(id=7)
    conversation = SimpleNamespace(id=18, is_bot_paused=False, hotel_id=41)
    seen = {}

    monkeypatch.setattr(portal, "_get_guest_features", portal._guest_features, raising=False)
    monkeypatch.setattr(portal, "_guest_features", lambda _hotel: {"concierge": True})
    monkeypatch.setattr(portal, "_get_or_create_conversation", lambda *_: (guest, conversation))
    monkeypatch.setattr(portal, "log_message_in", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(portal, "log_message_out_bot", lambda *_args, **_kwargs: None)

    def existing_brain(_db, message):
        seen["message"] = message
        return SimpleNamespace(text="Grounded response", conversation_id=message.conversation_id)

    monkeypatch.setattr(portal, "process_with_brain", existing_brain)
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    client.cookies.set(portal.SESSION_COOKIE, "s" * 40, path="/api/guest-portal")
    try:
        response = client.post(
            "/api/guest-portal/messages",
            headers={"X-Guest-Portal-Token": "valid-portal-token"},
            json={"message": "What time is breakfast?"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["reply"] == "Grounded response"
    assert seen["message"].conversation_id == conversation.id
    assert seen["message"].text == "What time is breakfast?"
    assert seen["message"].raw_payload_json["source"] == "guest_portal"
    assert seen["message"] in db.added


def test_room_request_uses_existing_task_workflow_and_room_scope(monkeypatch):
    room = Room(id=9, hotel_id=41, room_number="120", is_active=True)
    token, hotel, _ = _fixtures(room=room)
    db = _PortalDb(token, hotel, room)
    conversation = SimpleNamespace(id=18)
    task = SimpleNamespace(status=TaskStatus.OPEN)
    observed = {}

    monkeypatch.setattr(
        portal,
        "_guest_features",
        lambda _hotel: {
            "housekeeping": True,
            "maintenance": True,
            "reception": True,
        },
    )
    monkeypatch.setattr(portal, "_get_or_create_conversation", lambda *_: (SimpleNamespace(id=7), conversation))

    def existing_task_workflow(db_arg, hotel_id, stay_id, task_type, task_payload, **kwargs):
        observed.update(
            hotel_id=hotel_id,
            stay_id=stay_id,
            task_type=task_type,
            task_payload=task_payload,
            room_number=kwargs.get("room_number"),
            hotel=kwargs.get("hotel"),
        )
        db_arg.add(task)
        db_arg.commit()
        return task, "Request saved"

    monkeypatch.setattr(portal, "create_task_entry", existing_task_workflow)
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    client.cookies.set(portal.SESSION_COOKIE, "r" * 40, path="/api/guest-portal")
    try:
        response = client.post(
            "/api/guest-portal/requests",
            headers={"X-Guest-Portal-Token": "valid-portal-token"},
            json={"category": "HOUSEKEEPING", "description": "Please bring two towels"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "OPEN"
    assert observed["hotel_id"] == hotel.id
    assert observed["stay_id"] is None
    assert observed["task_type"] == TaskType.HOUSEKEEPING
    assert observed["task_payload"]["room_number"] == "120"
    assert observed["task_payload"]["conversation_id"] == conversation.id
    assert observed["room_number"] == "120"
    assert task in db.added


def test_guest_sessions_are_isolated_per_qr_and_browser_session():
    token_a, hotel, _ = _fixtures()
    token_b = GuestPortalToken(
        public_id="different-public-id",
        hotel_id=41,
        token_hash=portal._hash_token("another-portal-token"),
    )
    context_a = portal.PortalContext(token_a, hotel, None, token_a.token_hash)
    context_b = portal.PortalContext(token_b, hotel, None, token_b.token_hash)

    assert portal._portal_guest_hash(context_a, "browser-session-a") != portal._portal_guest_hash(
        context_a, "browser-session-b"
    )
    assert portal._portal_guest_hash(context_a, "browser-session-a") != portal._portal_guest_hash(
        context_b, "browser-session-a"
    )


def test_guest_portal_has_arabic_and_english_direction_support():
    from pathlib import Path

    script = Path("static/js/guest_portal.js").read_text(encoding="utf-8")
    stylesheet = Path("static/guest_portal.css").read_text(encoding="utf-8")
    assert 'data-language="ar"' in Path("templates/guest/portal.html").read_text(encoding="utf-8")
    assert 'document.documentElement.dir = language === "ar" ? "rtl" : "ltr"' in script
    assert "html[dir=\"rtl\"]" in stylesheet
