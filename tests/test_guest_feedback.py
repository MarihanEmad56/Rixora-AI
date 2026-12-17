from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api import routes_guest_portal as portal
from app.core.db import get_db
from app.main import app
from app.models import GuestFeedback


class _FeedbackDb:
    def __init__(self):
        self.added = []

    def add(self, item):
        self.added.append(item)

    def commit(self):
        pass

    def refresh(self, item):
        item.id = 71

    def rollback(self):
        pass


def test_guest_feedback_saves_rating_and_original_comment(monkeypatch):
    db = _FeedbackDb()
    context = SimpleNamespace(hotel=SimpleNamespace(id=41), token_hash="token-hash")
    conversation = SimpleNamespace(id=18)
    monkeypatch.setattr(portal, "_require_portal", lambda *_args: (context, "browser-session"))
    monkeypatch.setattr(portal, "_get_or_create_conversation", lambda *_args: (None, conversation))
    monkeypatch.setattr(portal, "rate_limit", lambda *_args, **_kwargs: None)
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    try:
        response = client.post(
            "/api/guest-portal/feedback",
            headers={"X-Guest-Portal-Token": "valid-portal-token"},
            json={"rating": 5, "text": "The room was spotless.", "category": "Cleanliness", "language": "en"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["status"] == "saved"
    record = next(item for item in db.added if isinstance(item, GuestFeedback))
    assert record.hotel_id == 41
    assert record.conversation_id == 18
    assert record.rating == 5
    assert record.original_text == "The room was spotless."
    assert record.category == "Cleanliness"


def test_guest_feedback_requires_rating_or_comment(monkeypatch):
    db = _FeedbackDb()
    context = SimpleNamespace(hotel=SimpleNamespace(id=41), token_hash="token-hash")
    conversation = SimpleNamespace(id=18)
    monkeypatch.setattr(portal, "_require_portal", lambda *_args: (context, "browser-session"))
    monkeypatch.setattr(portal, "_get_or_create_conversation", lambda *_args: (None, conversation))
    monkeypatch.setattr(portal, "rate_limit", lambda *_args, **_kwargs: None)
    app.dependency_overrides[get_db] = lambda: db
    try:
        response = TestClient(app).post(
            "/api/guest-portal/feedback",
            headers={"X-Guest-Portal-Token": "valid-portal-token"},
            json={"category": "Other"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert not any(isinstance(item, GuestFeedback) for item in db.added)
