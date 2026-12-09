from typing import List
from pydantic import ConfigDict, SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@db:5432/tickets_db"
    MODEL_VERSION: str = "v1.0.0"

    MODEL_NAME: str = "MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli"
    # Exact Hugging Face commit of the model. A pinned revision means an upstream
    # change can never swap the model under us (supply-chain safety).
    MODEL_REVISION: str = "0a71e92a985b6e1ad1828cf67ce9c459639c1dca"
    CONFIDENCE_THRESHOLD: float = 0.45
    CACHE_SIZE: int = 256

    # A real ticket is a few lines. Longer input only costs LLM tokens and time.
    MAX_TICKET_CHARS: int = 2000

    # Clients send it in the X-API-Key header. Empty means every call is refused.
    API_KEY: SecretStr = SecretStr("")

    # Requests allowed per API key, e.g. "60/minute" or "1000/day".
    RATE_LIMIT: str = "60/minute"
    # Where the counters live: "memory://" for one process, "redis://host:6379"
    # when several instances must share one limit.
    RATE_LIMIT_STORAGE_URI: str = "memory://"

    # LLM second opinion (Gemini). The key is read from .env and never logged.
    GEMINI_API_KEY: SecretStr = SecretStr("")
    LLM_MODEL: str = "gemini-3.5-flash-lite"
    LLM_TIMEOUT_SECONDS: float = 10.0

    CATEGORIES: List[str] = [
        "مشكلة تسجيل دخول",
        "مشكلة دفع أو فاتورة",
        "مشكلة في الحساب",
        "مشكلة تقنية بالنظام",
        "طلب دعم",
        "استفسار عام",
        "شكوى",
        "اقتراح",
        "اشتباه اختراق حساب",
        "احتيال أو تصيد",
        "تسريب بيانات",
    ]

    # High-risk categories: a human always reviews them, whatever the confidence,
    # and the LLM second opinion can never auto-accept them.
    SECURITY_CATEGORIES: List[str] = [
        "اشتباه اختراق حساب",
        "احتيال أو تصيد",
        "تسريب بيانات",
    ]

    # Safety net: these words mark a ticket as a security issue on their own,
    # even when the model misses it. A false alarm only costs a quick human look.
    SECURITY_KEYWORDS: List[str] = [
        "اتسرق",
        "انسرق",
        "سرقة",
        "مسروق",
        "اختراق",
        "اخترق",
        "مخترق",
        "تهكير",
        "اتهكر",
        "جهاز غريب",
        "جهاز غير معروف",
        "عمليات ما عملتها",
        "احتيال",
        "نصب",
        "تصيد",
        "رابط مشبوه",
        "تطلب رمز",
        "طلب مني رمز",
        "تسريب",
        "تسرب",
        "hacked",
        "phishing",
        "fraud",
    ]

    HIGH_PRIORITY_KEYWORDS: List[str] = [
        "عاجل",
        "متوقف",
        "مش شغال",
        "لا استطيع الدخول",
        "لا أستطيع الدخول",
        "down",
        "urgent",
        "cannot login",
        "ما اقدر ادخل",
        "ما أقدر أدخل",
    ]

    MEDIUM_PRIORITY_KEYWORDS: List[str] = [
        "بطئ",
        "بطيء",
        "مشكلة",
        "error",
        "خطأ",
        "تأخير",
        "لا يعمل بشكل جيد",
    ]

    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()