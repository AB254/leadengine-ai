from utils.logger import logger


class LeadScorer:
    def score(
        self,
        business: dict,
        website_analysis: dict,
        review_analysis: dict | None = None,
    ) -> dict:
        has_website = business.get("has_website", False)
        website_score = website_analysis.get("website_score", 0)
        features = business.get("_website_data", {}).get("features", {})
        reviews_count = int(business.get("reviews_count") or 0)
        rating = float(business.get("rating") or 0)

        # Website need score
        if not has_website:
            website_need = 10
        elif website_score <= 3:
            website_need = 8
        elif website_score <= 5:
            website_need = 6
        elif website_score <= 7:
            website_need = 4
        else:
            website_need = 2

        # AI receptionist score
        ai_score = 5
        if not features.get("has_chatbot", False):
            ai_score += 2
        if not features.get("has_booking", False):
            ai_score += 1
        if not features.get("has_contact_form", False):
            ai_score += 1

        if review_analysis:
            boost = review_analysis.get("ai_receptionist_boost", 0)
            ai_score = min(10, ai_score + boost)

        if reviews_count > 50 and rating and rating < 3.5:
            ai_score = min(10, ai_score + 2)

        ai_score = min(10, max(1, ai_score))

        # Automation score
        opps = website_analysis.get("automation_opportunities", [])
        auto_score = min(10, max(1, len(opps) * 2 + 2))

        # Overall lead score
        overall = round((website_need * 0.3 + ai_score * 0.35 + auto_score * 0.35), 1)
        overall = min(10, max(1, overall))

        # Priority
        if overall >= 7 or not has_website:
            priority = "HIGH"
        elif overall >= 4.5:
            priority = "MEDIUM"
        else:
            priority = "LOW"

        # Generate pitch
        pitches = []
        if website_need >= 7:
            pitches.append("professional website development")
        if ai_score >= 6:
            pitches.append("AI receptionist to handle missed calls")
        if auto_score >= 6:
            pitches.append("business automation")

        pitch = f"Could benefit from {' and '.join(pitches)}." if pitches else "General outreach."

        notes_parts = []
        if not has_website:
            notes_parts.append("NO WEBSITE")
        if website_score and website_score <= 4:
            notes_parts.append(f"Weak website ({website_score}/10)")
        if not features.get("has_chatbot", False):
            notes_parts.append("No chatbot")
        if not features.get("has_booking", False):
            notes_parts.append("No booking system")

        return {
            "website_need_score": website_need,
            "ai_receptionist_score": ai_score,
            "automation_score": auto_score,
            "overall_lead_score": overall,
            "lead_priority": priority,
            "suggested_pitch": pitch,
            "notes": "; ".join(notes_parts),
        }
