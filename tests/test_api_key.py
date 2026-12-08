from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.settings import settings
from app.main import app
from tests.conftest import AUTH_HEADERS

client = TestClient(app)
TICKET = {"text": "لا أستطيع الدخول إلى الحساب"}


def _classify(headers: dict):
    with patch("app.api.routes.classify_ticket") as classify:
        response = client.post("/classify", json=TICKET, headers=headers)
    return response, classify


def test_rejects_a_request_without_a_key():
    response, classify = _classify({})

    assert response.status_code == 401
    classify.assert_not_called()


def test_rejects_a_wrong_key():
    response, classify = _classify({"X-API-Key": "wrong-key"})

    assert response.status_code == 401
    classify.assert_not_called()


def test_non_ascii_key_is_rejected_not_a_server_error():
    # Raw bytes, as curl or an attacker's script would send them.
    response, _ = _classify({"X-API-Key": "clé".encode("latin-1")})

    assert response.status_code == 401


def test_locks_the_api_when_no_key_is_configured(monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", SecretStr(""))

    response, classify = _classify(AUTH_HEADERS)

    assert response.status_code == 503
    classify.assert_not_called()


def test_health_stays_open_without_a_key():
    assert client.get("/health").status_code == 200


def test_review_data_needs_a_key():
    assert client.get("/review/queue").status_code == 401
