import os
import pandas as pd
from datetime import datetime
from utils.logger import logger
from config import Config


CSV_COLUMNS = [
    "business_name",
    "niche",
    "city",
    "state",
    "website",
    "has_website",
    "phone",
    "email",
    "owner_name",
    "owner_title",
    "linkedin_search_url",
    "facebook_url",
    "instagram_url",
    "google_maps_url",
    "reviews_count",
    "rating",
    "website_score",
    "ai_receptionist_score",
    "automation_score",
    "overall_lead_score",
    "lead_priority",
    "technologies",
    "has_chatbot",
    "has_booking",
    "automation_opportunities",
    "suggested_pitch",
    "notes",
]


class CSVExporter:
    def export(self, leads: list[dict], filename: str | None = None) -> str:
        os.makedirs(Config.DATA_EXPORTS, exist_ok=True)

        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"leads_{timestamp}.csv"

        filepath = os.path.join(Config.DATA_EXPORTS, filename)

        rows = []
        for lead in leads:
            socials = lead.get("social_links", {})
            row = {
                "business_name": lead.get("business_name", ""),
                "niche": lead.get("niche", ""),
                "city": lead.get("city", ""),
                "state": lead.get("state", ""),
                "website": lead.get("website", ""),
                "has_website": lead.get("has_website", False),
                "phone": lead.get("phone", ""),
                "email": "; ".join(lead.get("emails", [])) if isinstance(lead.get("emails"), list) else lead.get("email", ""),
                "owner_name": lead.get("owner_name", ""),
                "owner_title": lead.get("owner_title", ""),
                "linkedin_search_url": lead.get("linkedin_search_url", ""),
                "facebook_url": socials.get("facebook", ""),
                "instagram_url": socials.get("instagram", ""),
                "google_maps_url": lead.get("google_maps_url", ""),
                "reviews_count": lead.get("reviews_count", ""),
                "rating": lead.get("rating", ""),
                "website_score": lead.get("website_score", ""),
                "ai_receptionist_score": lead.get("ai_receptionist_score", ""),
                "automation_score": lead.get("automation_score", ""),
                "overall_lead_score": lead.get("overall_lead_score", ""),
                "lead_priority": lead.get("lead_priority", ""),
                "technologies": "; ".join(lead.get("technologies", [])) if isinstance(lead.get("technologies"), list) else "",
                "has_chatbot": lead.get("has_chatbot", ""),
                "has_booking": lead.get("has_booking", ""),
                "automation_opportunities": "; ".join(lead.get("automation_opportunities", [])) if isinstance(lead.get("automation_opportunities"), list) else "",
                "suggested_pitch": lead.get("suggested_pitch", ""),
                "notes": lead.get("notes", ""),
            }
            rows.append(row)

        df = pd.DataFrame(rows, columns=CSV_COLUMNS)
        df.to_csv(filepath, index=False, encoding="utf-8-sig")
        logger.info(f"Exported {len(rows)} leads to {filepath}")
        return filepath
