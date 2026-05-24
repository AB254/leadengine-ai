import re
from utils.logger import logger
from utils.helpers import clean_text


class OwnerExtractor:
    TITLE_PATTERNS = [
        r"(?:owner|founder|ceo|president|principal|director|proprietor)[:\s,–-]+([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})",
        r"([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})[,\s–-]+(?:owner|founder|ceo|president|principal|director|proprietor)",
        r"(?:meet|about)\s+([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})[,.\s]",
        r"(?:founded by|owned by|started by|led by)\s+([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,2})",
    ]

    def extract(self, business: dict, website_data: dict) -> dict:
        result = {
            "owner_name": "",
            "owner_title": "",
            "confidence": "low",
        }

        hints = website_data.get("owner_hints", [])
        all_text = website_data.get("all_text", "")

        # Try hints first
        for hint in hints:
            name = self._extract_name_from_hint(hint)
            if name:
                result["owner_name"] = name
                result["confidence"] = "medium"

                title_kws = ["owner", "founder", "ceo", "president", "principal", "director"]
                for kw in title_kws:
                    if kw in hint.lower():
                        result["owner_title"] = kw.title()
                        result["confidence"] = "high"
                        break
                break

        # Try regex patterns on full text
        if not result["owner_name"] and all_text:
            for pattern in self.TITLE_PATTERNS:
                match = re.search(pattern, all_text, re.IGNORECASE)
                if match:
                    name = clean_text(match.group(1))
                    if self._is_valid_name(name):
                        result["owner_name"] = name
                        result["confidence"] = "medium"
                        break

        return result

    def _extract_name_from_hint(self, hint: str) -> str:
        for pattern in self.TITLE_PATTERNS:
            match = re.search(pattern, hint, re.IGNORECASE)
            if match:
                name = clean_text(match.group(1))
                if self._is_valid_name(name):
                    return name

        # Try to find capitalized name patterns
        words = hint.split()
        for i, word in enumerate(words):
            if word[0].isupper() and i + 1 < len(words) and words[i + 1][0].isupper():
                candidate = f"{word} {words[i + 1]}"
                candidate = re.sub(r"[,.\-–:]", "", candidate).strip()
                if self._is_valid_name(candidate):
                    return candidate
        return ""

    def _is_valid_name(self, name: str) -> bool:
        if not name or len(name) < 3:
            return False
        parts = name.split()
        if len(parts) < 2 or len(parts) > 4:
            return False
        skip = {
            "the", "our", "about", "meet", "contact", "services",
            "home", "page", "company", "business", "team", "staff",
            "inc", "llc", "corp", "read", "more", "click", "here",
        }
        return not any(p.lower() in skip for p in parts)
