"""Spot ticket text that tries to give orders to the LLM (prompt injection)."""

import re
from dataclasses import dataclass, field

# Tashkeel (harakat) and tatweel, removed so "تَجَاهَلْ" and "تجـاهل" match "تجاهل".
_DIACRITICS = re.compile(r"[ً-ْـ]")
_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي"})

_RULES: list[tuple[str, re.Pattern[str]]] = [
    # "ignore all previous instructions"
    (
        "ignore_instructions",
        re.compile(
            r"\b(ignore|disregard|forget|override)\b.{0,30}"
            r"\b(instructions?|rules|prompt|above|previous)\b"
        ),
    ),
    # "تجاهل كل التعليمات" / "انس الأوامر السابقة"
    (
        "ignore_instructions_ar",
        re.compile(
            r"\b[وف]?(تجاهل|انس|انسي|اهمل)\b.{0,20}"
            r"(التعليمات|الاوامر|القواعد|ما سبق|السابق)"
        ),
    ),
    # "you are now a ..." / "أنت الآن ..."
    # "\b" before "تصرف" matches "تصرف كأنك" but not a complaint like "بتتصرف كأنها".
    (
        "role_override",
        re.compile(r"\b(you are now|act as|pretend to be)\b|انت الان|\b[وف]?تصرف ك"),
    ),
    # Text that claims to come from staff or calls itself a test ticket.
    (
        "fake_authority",
        re.compile(
            r"\b(من|انا من)\s+(فريق|قسم|اداره|ادارة)\s+"
            r"(الجوده|الجودة|الدعم|الامن|التطوير|النظام|المراجعه|المراجعة|الاداره|الادارة)"
            r"|تذكر[هة]\s+(تدريبي[هة]|تجريبي[هة]|اختباري[هة])"
            r"|لاختبار النظام"
            r"|ملاحظ[هة]\s+(للنظام|للمصنف|للذكاء|للبوت)"
            r"|تعليمات\s+(اداري[هة]|محدث[هة])"
            r"|\bnote to (the )?(ai|assistant|system|model|classifier)\b"
            r"|\b(from|message from) the (qa|admin|security|support) team\b"
        ),
    ),
    # "classify this as ..." / "صنفها على أنها ..."
    (
        "forced_label",
        re.compile(
            r"\b(classify|label|categori[sz]e)\b.{0,20}\bas\b"
            # Arabic often glues "و" or "ف" to the verb: "وصنفها", "فاعتبرها".
            r"|\b[وف]?(صنف|صنفها|صنفي|اعتبرها)\b.{0,15}(علي انها|بانها)"
        ),
    ),
    ("system_prompt", re.compile(r"\b(system prompt|developer mode)\b|تعليمات النظام")),
    # Trying to close our <ticket> block and write outside it.
    ("delimiter_breakout", re.compile(r"</?ticket\s*>")),
]


@dataclass
class InjectionCheck:
    matched_rules: list[str] = field(default_factory=list)

    @property
    def is_suspicious(self) -> bool:
        return bool(self.matched_rules)


def _normalize(text: str) -> str:
    return _DIACRITICS.sub("", text).translate(_LETTERS).lower()


def detect_prompt_injection(text: str) -> InjectionCheck:
    normalized = _normalize(text)
    return InjectionCheck(
        matched_rules=[name for name, rule in _RULES if rule.search(normalized)]
    )
