import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    USE_OLLAMA = os.getenv("USE_OLLAMA", "true").lower() == "true"
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

    PROXY_URL = os.getenv("PROXY_URL", "")
    PROXY_USERNAME = os.getenv("PROXY_USERNAME", "")
    PROXY_PASSWORD = os.getenv("PROXY_PASSWORD", "")

    MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT_SCRAPERS", "3"))
    DELAY_MIN = float(os.getenv("DELAY_MIN_SECONDS", "2"))
    DELAY_MAX = float(os.getenv("DELAY_MAX_SECONDS", "5"))
    MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

    EXPORT_FORMAT = os.getenv("EXPORT_FORMAT", "csv")

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_RAW = os.path.join(BASE_DIR, "data", "raw")
    DATA_PROCESSED = os.path.join(BASE_DIR, "data", "processed")
    DATA_EXPORTS = os.path.join(BASE_DIR, "data", "exports")

    NICHES = [
        "HVAC",
        "Salons",
        "Construction",
        "Roofing",
        "Plumbing",
        "Dental clinics",
        "Med spas",
        "Real estate agencies",
        "Home services",
    ]

    TARGET_PAGES = ["about", "contact", "team", "services"]

    HEADERS = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
    }
