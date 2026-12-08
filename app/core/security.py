import secrets

from fastapi import Header, HTTPException, status

from app.core.settings import settings


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Allow the request only with the right X-API-Key header."""
    expected = settings.API_KEY.get_secret_value()

    # Fail closed: a missing setting must lock the API, never open it.
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API key is not configured on the server",
        )

    # compare_digest takes the same time whatever matches, so the key cannot
    # be guessed character by character from response times. Comparing bytes
    # also avoids a crash on non-ASCII input.
    if x_api_key is None or not secrets.compare_digest(
        x_api_key.encode(), expected.encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
