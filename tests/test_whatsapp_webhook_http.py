"""Real-socket regression coverage for WhatsApp webhook verification."""

import socket
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import uvicorn

from app.api.routes_webhook_whatsapp import get_db
from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.main import create_app


class _EmptyQuery:
    def filter(self, *_args, **_kwargs):
        return self

    def first(self):
        return None


class _EmptyDatabase:
    def query(self, *_args, **_kwargs):
        return _EmptyQuery()


def test_env_file_is_resolved_from_project_root(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    assert Settings.model_config["env_file"] == PROJECT_ROOT / ".env"
    assert get_settings().whatsapp_verify_token


def test_uvicorn_http_verification_accepts_configured_token_and_rejects_wrong_one():
    token = get_settings().whatsapp_verify_token
    assert token

    app = create_app()

    def override_db():
        yield _EmptyDatabase()

    app.dependency_overrides[get_db] = override_db

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", lifespan="off")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started, "Uvicorn did not start"

        base_url = f"http://127.0.0.1:{port}/webhook/whatsapp/1?"
        good_query = urlencode(
            {"hub.mode": "subscribe", "hub.verify_token": token, "hub.challenge": "http-check"}
        )
        with urlopen(base_url + good_query, timeout=5) as response:
            assert response.status == 200
            assert response.read().decode() == "http-check"

        bad_query = urlencode(
            {
                "hub.mode": "subscribe",
                "hub.verify_token": "definitely-not-the-configured-token",
                "hub.challenge": "http-check",
            }
        )
        try:
            urlopen(base_url + bad_query, timeout=5)
        except HTTPError as error:
            assert error.code == 403
            assert b"Verification failed" in error.read()
        else:
            raise AssertionError("A wrong verify token should be rejected")
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        app.dependency_overrides.clear()
