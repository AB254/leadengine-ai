import re
from playwright.async_api import Page
from utils.logger import logger
from utils.helpers import human_delay, clean_text


PAIN_POINT_KEYWORDS = {
    "missed_calls": [
        "no answer", "didn't answer", "never answered", "can't reach",
        "no one picked up", "went to voicemail", "never called back",
        "hard to reach", "unreachable", "no response", "didn't respond",
    ],
    "poor_communication": [
        "no communication", "poor communication", "never updated",
        "didn't inform", "no follow up", "ghosted", "ignored",
        "unprofessional", "rude", "terrible service",
    ],
    "appointment_issues": [
        "late", "no show", "missed appointment", "rescheduled",
        "cancelled", "waited hours", "delayed", "stood up",
    ],
    "slow_response": [
        "slow", "took forever", "waited weeks", "took days",
        "still waiting", "very slow", "unresponsive",
    ],
}


class ReviewScraper:
    async def scrape_reviews(
        self, page: Page, maps_url: str, max_reviews: int = 20
    ) -> dict:
        result = {
            "reviews": [],
            "pain_points": {},
            "negative_count": 0,
            "avg_sentiment": "neutral",
        }

        try:
            await page.goto(maps_url, wait_until="domcontentloaded", timeout=30000)
            await human_delay(2, 3)

            # Click reviews tab
            reviews_tab = page.locator('button[aria-label*="Reviews"]')
            if await reviews_tab.count() > 0:
                await reviews_tab.first.click()
                await human_delay(2, 3)

            # Sort by newest
            try:
                sort_btn = page.locator('button[aria-label="Sort reviews"]')
                if await sort_btn.count() > 0:
                    await sort_btn.click()
                    await human_delay(1, 2)
                    newest = page.locator('div[role="menuitemradio"]:has-text("Newest")')
                    if await newest.count() > 0:
                        await newest.click()
                        await human_delay(2, 3)
            except Exception:
                pass

            # Scroll and collect reviews
            reviews_container = page.locator('div[role="main"]')
            for _ in range(min(max_reviews // 3, 10)):
                await reviews_container.evaluate("el => el.scrollTop += 500")
                await human_delay(1, 2)

            review_elements = page.locator('div[data-review-id]')
            count = min(await review_elements.count(), max_reviews)

            for i in range(count):
                try:
                    el = review_elements.nth(i)
                    # Expand "More" buttons
                    more_btn = el.locator('button:has-text("More")')
                    if await more_btn.count() > 0:
                        await more_btn.click()
                        await human_delay(0.5, 1)

                    text_el = el.locator("span.wiI7pd")
                    text = ""
                    if await text_el.count() > 0:
                        text = clean_text(await text_el.inner_text())

                    stars_el = el.locator('span[role="img"]')
                    stars = ""
                    if await stars_el.count() > 0:
                        label = await stars_el.get_attribute("aria-label") or ""
                        nums = re.findall(r"\d", label)
                        if nums:
                            stars = nums[0]

                    if text:
                        result["reviews"].append({"text": text, "rating": stars})
                except Exception:
                    continue

            result["pain_points"] = self._analyze_pain_points(result["reviews"])
            result["negative_count"] = sum(
                1 for r in result["reviews"] if r.get("rating") in ("1", "2")
            )

        except Exception as e:
            logger.debug(f"Review scraping failed: {e}")

        return result

    def _analyze_pain_points(self, reviews: list[dict]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for review in reviews:
            text = review.get("text", "").lower()
            for category, keywords in PAIN_POINT_KEYWORDS.items():
                if any(kw in text for kw in keywords):
                    counts[category] = counts.get(category, 0) + 1
        return counts

    def analyze_reviews_for_scoring(self, review_data: dict) -> dict:
        pain = review_data.get("pain_points", {})
        missed = pain.get("missed_calls", 0)
        comm = pain.get("poor_communication", 0)
        appt = pain.get("appointment_issues", 0)
        slow = pain.get("slow_response", 0)

        ai_boost = min((missed * 3 + comm * 2 + appt * 2 + slow), 10)
        return {
            "ai_receptionist_boost": ai_boost,
            "communication_issues": missed + comm,
            "scheduling_issues": appt,
            "responsiveness_issues": slow,
            "total_pain_points": sum(pain.values()),
        }
