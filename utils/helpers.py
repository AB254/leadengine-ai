import asyncio
import random
from config import Config
from fake_useragent import UserAgent

ua = UserAgent()


async def human_delay(min_s: float | None = None, max_s: float | None = None) -> None:
    low = min_s or Config.DELAY_MIN
    high = max_s or Config.DELAY_MAX
    await asyncio.sleep(random.uniform(low, high))


def random_user_agent() -> str:
    return ua.random


def clean_text(text: str) -> str:
    if not text:
        return ""
    return " ".join(text.split()).strip()


def normalize_phone(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    if len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    if len(digits) == 11 and digits[0] == "1":
        return f"({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    return phone.strip()


def deduplicate_leads(leads: list[dict], key: str = "business_name") -> list[dict]:
    seen = set()
    unique = []
    for lead in leads:
        identifier = lead.get(key, "").lower().strip()
        if identifier and identifier not in seen:
            seen.add(identifier)
            unique.append(lead)
    return unique
