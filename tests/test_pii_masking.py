import pytest

from app.services.pii_masking import mask_pii


@pytest.mark.parametrize(
    ("text", "expected_text", "expected_found"),
    [
        ("رقمي 0551234567 وما أقدر أدخل", "رقمي [PHONE] وما أقدر أدخل", {"PHONE": 1}),
        ("رقمي ٠٥٥١٢٣٤٥٦٧", "رقمي [PHONE]", {"PHONE": 1}),
        ("كلمني على +966551234567", "كلمني على [PHONE]", {"PHONE": 1}),
        ("أو على 00966551234567", "أو على [PHONE]", {"PHONE": 1}),
        ("بريدي ali.hassan+test@gmail.com", "بريدي [EMAIL]", {"EMAIL": 1}),
        (
            "الهوية 1012345678 والإقامة 2234567890",
            "الهوية [NATIONAL_ID] والإقامة [NATIONAL_ID]",
            {"NATIONAL_ID": 2},
        ),
        ("الآيبان SA03 8000 0000 6080 1016 7519", "الآيبان [IBAN]", {"IBAN": 1}),
        ("الكارت 4111 1111 1111 1111 انخصم", "الكارت [CARD] انخصم", {"CARD": 1}),
    ],
)
def test_masks_personal_data(text, expected_text, expected_found):
    result = mask_pii(text)

    assert result.text == expected_text
    assert result.found == expected_found


def test_keeps_numbers_that_are_not_personal():
    text = "رقم الطلب 12345 والمبلغ 250 ريال"

    result = mask_pii(text)

    assert result.text == text
    assert result.found == {}
