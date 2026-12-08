import pytest
from pydantic import SecretStr

from app.core.rate_limit import _limiter
from app.core.settings import settings

TEST_API_KEY = "test-api-key"
AUTH_HEADERS = {"X-API-Key": TEST_API_KEY}


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    """Every test runs with a known API key, never the real one from .env."""
    monkeypatch.setattr(settings, "API_KEY", SecretStr(TEST_API_KEY))


@pytest.fixture(autouse=True)
def fresh_rate_limit():
    """Each test starts with empty rate-limit counters."""
    _limiter.cache_clear()
    yield
    _limiter.cache_clear()
