from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.settings import settings
from app.main import app
from tests.conftest import AUTH_HEADERS

client = TestClient(app)
TICKET = {"text": "لا أستطيع الدخول إلى الحساب"}
RESULT = {
    "request_id": "r",
    "category": "مشكلة تسجيل دخول",
    "category_confidence": 0.9,
    "priority": "High",
    "needs_human_review": False,
    "latency_ms": 1.0,
    "model_version": "v1.0.0",
}


def test_blocks_requests_above_the_limit_with_retry_after(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT", "2/minute")

    with patch("app.api.routes.classify_ticket", return_value=RESULT) as classify:
        codes = [
            client.post("/classify", json=TICKET, headers=AUTH_HEADERS).status_code
            for _ in range(3)
        ]
        blocked = client.post("/classify", json=TICKET, headers=AUTH_HEADERS)

    assert codes == [200, 200, 429]
    assert int(blocked.headers["Retry-After"]) >= 1
    # The blocked calls never reached the classifier (no model or LLM cost).
    assert classify.call_count == 2


def test_requests_without_a_key_do_not_use_the_counter(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT", "1/minute")

    for _ in range(3):
        assert client.post("/classify", json=TICKET).status_code == 401

    with patch("app.api.routes.classify_ticket", return_value=RESULT):
        response = client.post("/classify", json=TICKET, headers=AUTH_HEADERS)

    assert response.status_code == 200


def test_health_is_not_rate_limited(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT", "1/minute")

    assert all(client.get("/health").status_code == 200 for _ in range(5))
