import pytest
from pydantic import SecretStr

from app.core.settings import settings

TEST_API_KEY = "test-api-key"
AUTH_HEADERS = {"X-API-Key": TEST_API_KEY}


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    """Every test runs with a known API key, never the real one from .env."""
    monkeypatch.setattr(settings, "API_KEY", SecretStr(TEST_API_KEY))
