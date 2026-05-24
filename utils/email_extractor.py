import re
from utils.validators import is_valid_email


def extract_emails_from_text(text: str) -> list[str]:
    if not text:
        return []
    pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
    raw = re.findall(pattern, text)
    return list({e.lower() for e in raw if is_valid_email(e)})


def extract_phones_from_text(text: str) -> list[str]:
    if not text:
        return []
    patterns = [
        r"\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
        r"\+?1[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
    ]
    phones = set()
    for p in patterns:
        for match in re.findall(p, text):
            digits = re.sub(r"\D", "", match)
            if len(digits) in (10, 11):
                phones.add(match.strip())
    return list(phones)


def extract_social_links(text: str) -> dict[str, str]:
    socials: dict[str, str] = {}
    patterns = {
        "facebook": r"https?://(?:www\.)?facebook\.com/[a-zA-Z0-9._-]+/?",
        "instagram": r"https?://(?:www\.)?instagram\.com/[a-zA-Z0-9._-]+/?",
        "linkedin": r"https?://(?:www\.)?linkedin\.com/(?:in|company)/[a-zA-Z0-9._-]+/?",
        "twitter": r"https?://(?:www\.)?(?:twitter|x)\.com/[a-zA-Z0-9._-]+/?",
        "youtube": r"https?://(?:www\.)?youtube\.com/(?:c/|channel/|@)[a-zA-Z0-9._-]+/?",
    }
    for platform, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            socials[platform] = match.group(0)
    return socials
