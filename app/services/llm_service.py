from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging_config import logger
from app.db.models import TicketPrediction
from app.services.llm_provider import (
    build_llm_classification_prompt,
    call_llm_provider,
    parse_llm_response,
)
from app.services.injection_guard import detect_prompt_injection
from app.services.pii_masking import mask_pii



# def get_llm_second_opinion(
#     db: Session,
#     request_id: str,
#     threshold: float = 0.80,
# ) -> dict | None:
#     stmt = (
#         select(
#             TicketPrediction.request_id,
#             TicketPrediction.original_text,
#             TicketPrediction.predicted_category,
#             TicketPrediction.confidence,
#             TicketPrediction.needs_human_review,
#             TicketPrediction.review_status,
#             TicketPrediction.model_version,
#         )
#         .where(TicketPrediction.request_id == request_id)
#     )

#     row = db.execute(stmt).one_or_none()

#     if row is None:
#         return None

#     should_use_llm = (
#         row.confidence < threshold or row.needs_human_review
#     )

#     if not should_use_llm:
#         return {
#             "request_id": row.request_id,
#             "baseline_prediction": row.predicted_category,
#             "baseline_confidence": row.confidence,
#             "model_version": row.model_version,
#             "llm_enabled": False,
#             "llm_suggested_category": None,
#             "llm_reasoning": None,
#             "recommended_final_action": "auto_accept",
#         }

#     # placeholder behavior for now
#     return {
#         "request_id": row.request_id,
#         "baseline_prediction": row.predicted_category,
#         "baseline_confidence": row.confidence,
#         "model_version": row.model_version,
#         "llm_enabled": True,
#         "llm_suggested_category": row.predicted_category,
#         "llm_reasoning": "LLM fallback placeholder: second-opinion integration not yet connected.",
#         "recommended_final_action": "send_to_review",
#     }




def get_llm_second_opinion(
    db: Session,
    request_id: str,
    threshold: float = 0.80,
) -> dict | None:
    stmt = (
        select(
            TicketPrediction.request_id,
            TicketPrediction.original_text,
            TicketPrediction.predicted_category,
            TicketPrediction.confidence,
            TicketPrediction.needs_human_review,
            TicketPrediction.review_status,
            TicketPrediction.model_version,
        )
        .where(TicketPrediction.request_id == request_id)
    )

    row = db.execute(stmt).one_or_none()

    if row is None:
        return None

    should_use_llm = (
        row.confidence < threshold or row.needs_human_review
    )

    if not should_use_llm:
        return {
            "request_id": row.request_id,
            "baseline_prediction": row.predicted_category,
            "baseline_confidence": row.confidence,
            "model_version": row.model_version,
            "llm_enabled": False,
            "llm_suggested_category": None,
            "llm_reasoning": None,
            "recommended_final_action": "auto_accept",
        }

    # Personal data never leaves our system: hide it before building the prompt.
    masked = mask_pii(row.original_text)
    if masked.found:
        logger.info(
            "event=pii_masked request_id=%s types=%s", row.request_id, masked.found
        )

    # A ticket that tries to give orders to the LLM goes straight to a human.
    injection = detect_prompt_injection(masked.text)
    if injection.is_suspicious:
        logger.warning(
            "event=prompt_injection_suspected request_id=%s rules=%s",
            row.request_id,
            injection.matched_rules,
        )
        return {
            "request_id": row.request_id,
            "baseline_prediction": row.predicted_category,
            "baseline_confidence": row.confidence,
            "model_version": row.model_version,
            "llm_enabled": False,
            "llm_suggested_category": None,
            "llm_reasoning": "Blocked before the LLM: possible prompt injection.",
            "recommended_final_action": "send_to_review",
        }

    # The LLM does not see the baseline answer, so its opinion stays independent.
    prompt = build_llm_classification_prompt(masked.text)

    try:
        raw_llm_output = call_llm_provider(prompt)
        parsed = parse_llm_response(raw_llm_output)

        recommended_final_action = (
            "auto_accept"
            if parsed.suggested_category == row.predicted_category
            else "send_to_review"
        )

        return {
            "request_id": row.request_id,
            "baseline_prediction": row.predicted_category,
            "baseline_confidence": row.confidence,
            "model_version": row.model_version,
            "llm_enabled": True,
            "llm_suggested_category": parsed.suggested_category,
            "llm_reasoning": parsed.reasoning,
            "recommended_final_action": recommended_final_action,
        }

    except Exception:
        logger.exception(
            "event=llm_second_opinion_failed request_id=%s", row.request_id
        )
        return {
            "request_id": row.request_id,
            "baseline_prediction": row.predicted_category,
            "baseline_confidence": row.confidence,
            "model_version": row.model_version,
            "llm_enabled": True,
            "llm_suggested_category": None,
            "llm_reasoning": "LLM provider call failed or returned invalid output.",
            "recommended_final_action": "send_to_review",
        }