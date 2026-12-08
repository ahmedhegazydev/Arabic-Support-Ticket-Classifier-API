from unittest.mock import MagicMock, patch
from app.services.inference_service import (
    normalize_text,
    predict_priority_by_rules,
)
from app.services.inference_service import classify_ticket


def test_normalize_text_removes_extra_spaces_and_lowercases():
    text = "   HELLO   World   "
    result = normalize_text(text)

    assert result == "hello world"


def test_predict_priority_by_rules_returns_high():
    text = "النظام متوقف ولا أستطيع الدخول"
    result = predict_priority_by_rules(text)

    assert result == "High"


def test_predict_priority_by_rules_returns_medium():
    text = "هناك خطأ بسيط وتأخير في النظام"
    result = predict_priority_by_rules(text)

    assert result == "Medium"


def test_predict_priority_by_rules_returns_low():
    text = "أريد الاستفسار عن حالة الطلب"
    result = predict_priority_by_rules(text)

    assert result == "Low"


def _classify_with_mocks(text: str, mock_prediction: dict):
    """Run classify_ticket with the model and database replaced by mocks."""
    db = MagicMock()
    with patch(
        "app.services.inference_service.cached_category_prediction",
        return_value=mock_prediction,
    ), patch(
        "app.services.inference_service.create_ticket_prediction"
    ) as save_prediction, patch(
        "app.services.inference_service.create_pending_review"
    ) as queue_review:
        result = classify_ticket(text, db)
    return result, save_prediction, queue_review


def test_classify_ticket_sets_human_review_true_when_confidence_low():
    result, save_prediction, queue_review = _classify_with_mocks(
        "أحتاج مساعدة في شيء غير واضح",
        {"category": "استفسار عام", "category_confidence": 0.20},
    )

    assert result["needs_human_review"] is True
    save_prediction.assert_called_once()
    queue_review.assert_called_once()


def test_classify_ticket_sets_human_review_false_when_confidence_high():
    result, save_prediction, queue_review = _classify_with_mocks(
        "لا أستطيع تسجيل الدخول والنظام متوقف",
        {"category": "مشكلة تسجيل دخول", "category_confidence": 0.90},
    )

    assert result["needs_human_review"] is False
    save_prediction.assert_called_once()
    queue_review.assert_not_called()

def test_security_ticket_goes_to_human_review_even_when_confident():
    from app.core.settings import settings

    result, _, queue_review = _classify_with_mocks(
        "حسابي اتسرق وفيه عمليات ما عملتها",
        {"category": settings.SECURITY_CATEGORIES[0], "category_confidence": 0.97},
    )

    assert result["needs_human_review"] is True
    assert result["priority"] == "High"
    queue_review.assert_called_once()


def test_security_keyword_flags_ticket_even_when_model_misses_it():
    result, _, queue_review = _classify_with_mocks(
        "حد دخل على حسابي من جهاز غريب",
        {"category": "مشكلة تسجيل دخول", "category_confidence": 0.90},
    )

    assert result["needs_human_review"] is True
    assert result["priority"] == "High"
    queue_review.assert_called_once()
