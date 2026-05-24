import json
from utils.logger import logger


class WebsiteAnalyzer:
    def analyze(self, business: dict, website_data: dict) -> dict:
        scores = {
            "website_score": 5,
            "design_quality": "average",
            "has_clear_cta": False,
            "has_trust_signals": False,
            "seo_basics": "average",
            "automation_opportunities": [],
            "summary": "",
        }

        if not website_data or not website_data.get("all_text"):
            scores["website_score"] = 0
            scores["summary"] = "No website found"
            return scores

        features = website_data.get("features", {})
        techs = website_data.get("technologies", [])
        text = website_data.get("all_text", "")
        text_lower = text.lower()

        # Score website quality
        score = 5

        if features.get("has_ssl"):
            score += 1
        if features.get("has_analytics"):
            score += 0.5
        if features.get("has_contact_form"):
            score += 0.5
        if features.get("has_chatbot"):
            score += 1
        if features.get("has_booking"):
            score += 1

        # Technology penalties
        if "Wix" in techs or "GoDaddy" in techs:
            score -= 1
        if "Next.js" in techs or "React" in techs:
            score += 1

        # Content quality signals
        trust_words = ["testimonial", "certified", "licensed", "insured", "award", "years of experience"]
        trust_count = sum(1 for w in trust_words if w in text_lower)
        if trust_count >= 3:
            scores["has_trust_signals"] = True
            score += 0.5

        cta_words = ["call now", "get a quote", "free estimate", "book now", "schedule", "contact us"]
        if any(w in text_lower for w in cta_words):
            scores["has_clear_cta"] = True
            score += 0.5

        # Content length as quality proxy
        word_count = len(text.split())
        if word_count < 200:
            score -= 1
            scores["seo_basics"] = "poor"
        elif word_count > 1000:
            score += 0.5
            scores["seo_basics"] = "good"

        score = max(1, min(10, round(score)))
        scores["website_score"] = score

        if score <= 3:
            scores["design_quality"] = "poor"
        elif score <= 5:
            scores["design_quality"] = "average"
        elif score <= 7:
            scores["design_quality"] = "good"
        else:
            scores["design_quality"] = "excellent"

        # Automation opportunities
        opps = []
        if not features.get("has_chatbot"):
            opps.append("AI chatbot / receptionist")
        if not features.get("has_booking"):
            opps.append("Online booking system")
        if not features.get("has_contact_form"):
            opps.append("Contact form / lead capture")
        if not features.get("has_analytics"):
            opps.append("Analytics & tracking")
        if "Wix" in techs or "GoDaddy" in techs:
            opps.append("Website rebuild with modern stack")

        scores["automation_opportunities"] = opps
        scores["summary"] = (
            f"Website scores {score}/10. "
            f"Tech: {', '.join(techs) if techs else 'Unknown'}. "
            f"{'Has' if features.get('has_chatbot') else 'No'} chatbot, "
            f"{'has' if features.get('has_booking') else 'no'} booking system. "
            f"{len(opps)} automation opportunities identified."
        )

        return scores
