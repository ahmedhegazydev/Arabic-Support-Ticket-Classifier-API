from pydantic import BaseModel, Field

from app.core.settings import settings


class TicketIn(BaseModel):
    # Rejected by FastAPI with 422 before any model, database or LLM work.
    text: str = Field(..., min_length=3, max_length=settings.MAX_TICKET_CHARS)


class TicketOut(BaseModel):
    request_id: str
    category: str
    category_confidence: float
    priority: str
    latency_ms: float
    needs_human_review: bool
    model_version: str