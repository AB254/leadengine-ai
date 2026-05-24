import re
import tldextract


def is_valid_email(email: str) -> bool:
    if not email:
        return False
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    if not re.match(pattern, email):
        return False
    garbage = [
        "example.com", "test.com", "sentry.io", "wixpress.com",
        "googleapis.com", "squarespace.com", "wordpress.com",
        "placeholder.com", "domain.com", "email.com",
    ]
    domain = email.split("@")[1].lower()
    return domain not in garbage


def is_valid_website(url: str) -> bool:
    if not url:
        return False
    extracted = tldextract.extract(url)
    if not extracted.domain or not extracted.suffix:
        return False
    skip_domains = [
        "facebook", "instagram", "twitter", "linkedin", "youtube",
        "yelp", "google", "apple", "tripadvisor", "bbb",
    ]
    return extracted.domain.lower() not in skip_domains


def is_valid_phone(phone: str) -> bool:
    if not phone:
        return False
    digits = re.sub(r"\D", "", phone)
    return len(digits) in (10, 11)


def clean_url(url: str) -> str:
    if not url:
        return ""
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url.rstrip("/")
