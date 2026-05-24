import asyncio
import re
from playwright.async_api import async_playwright, Page, Browser
from utils.logger import logger
from utils.helpers import human_delay, random_user_agent, clean_text
from utils.validators import is_valid_phone
from config import Config
from tenacity import retry, stop_after_attempt, wait_exponential


class GoogleMapsScraper:
    def __init__(self):
        self.browser: Browser | None = None
        self._pw = None
        self.seen_names: set[str] = set()

    async def start_browser(self) -> None:
        self._pw = await async_playwright().start()
        self.browser = await self._pw.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )

    async def close(self) -> None:
        if self.browser:
            await self.browser.close()
        if self._pw:
            await self._pw.stop()

    async def _new_page(self) -> Page:
        context = await self.browser.new_context(
            user_agent=random_user_agent(),
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
        )
        page = await context.new_page()
        await page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        return page

    async def _dismiss_dialogs(self, page: Page) -> None:
        for btn_text in ["Keep using web", "Stay on web", "Accept all", "Accept", "Reject all"]:
            try:
                btn = page.locator(f'button:has-text("{btn_text}")')
                if await btn.count() > 0:
                    await btn.first.click()
                    await human_delay(1, 2)
                    logger.info(f"Dismissed dialog: '{btn_text}'")
            except Exception:
                pass

    async def scrape_search(
        self, niche: str, city: str, state: str, max_results: int = 50
    ) -> list[dict]:
        query = f"{niche} in {city}, {state}"
        logger.info(f"Searching Google Maps: {query}")
        page = await self._new_page()
        results: list[dict] = []

        try:
            url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"
            await page.goto(url, wait_until="networkidle", timeout=45000)
            await human_delay(3, 5)

            await self._dismiss_dialogs(page)
            await human_delay(2, 3)

            # Scroll the results panel to load listings
            scroll_attempts = 0
            max_scrolls = max_results // 3 + 10

            for _ in range(max_scrolls):
                if len(self.seen_names) >= max_results:
                    break
                # Scroll the left panel
                await page.evaluate("""
                    () => {
                        const panels = document.querySelectorAll('div[role="main"], div[role="feed"]');
                        for (const p of panels) {
                            p.scrollTop = p.scrollHeight;
                        }
                    }
                """)
                await human_delay(1.5, 2.5)
                scroll_attempts += 1

                # Check end of list
                end = await page.evaluate("""
                    () => document.body.innerText.includes("You've reached the end")
                """)
                if end:
                    logger.info("Reached end of results list")
                    break

            # Now collect all place links visible
            links = await page.evaluate("""
                () => {
                    const results = [];
                    const anchors = document.querySelectorAll('a[href*="/maps/place/"]');
                    for (const a of anchors) {
                        const label = a.getAttribute('aria-label') || '';
                        const href = a.href || '';
                        if (label && href) results.push({name: label, href: href});
                    }
                    return results;
                }
            """)

            unique_links = []
            for link in links:
                name_key = link["name"].lower().strip()
                if name_key not in self.seen_names:
                    self.seen_names.add(name_key)
                    unique_links.append(link)
                if len(unique_links) >= max_results:
                    break

            logger.info(f"Found {len(unique_links)} unique listings, extracting details...")

            # Click each listing to open detail pane and extract data
            for idx, link_info in enumerate(unique_links):
                try:
                    biz = {
                        "business_name": clean_text(link_info["name"]),
                        "niche": niche,
                        "city": city,
                        "state": state,
                        "google_maps_url": link_info["href"],
                        "website": "",
                        "has_website": False,
                        "phone": "",
                        "address": "",
                        "rating": "",
                        "reviews_count": "",
                        "category": "",
                        "hours": "",
                        "description": "",
                    }

                    # Click the listing link to open the detail pane
                    listing_el = page.locator(f'a[aria-label="{link_info["name"]}"]').first
                    if await listing_el.count() > 0:
                        await listing_el.click()
                        await human_delay(2, 4)
                        await self._dismiss_dialogs(page)

                        # Save debug screenshot on first detail
                        if idx == 0:
                            await page.screenshot(path=f"{Config.DATA_RAW}/debug_detail.png")
                            logger.info("Saved detail pane debug screenshot")

                        # Extract detail data from the side pane
                        detail = await self._extract_detail_from_pane(page)
                        biz.update({k: v for k, v in detail.items() if v})
                        if biz.get("website"):
                            biz["has_website"] = True

                        logger.info(
                            f"  [{idx+1}/{len(unique_links)}] {biz['business_name']} | "
                            f"Ph: {biz.get('phone', '-')} | Web: {'Y' if biz.get('has_website') else 'N'} | "
                            f"Rating: {biz.get('rating', '-')}"
                        )

                        # Navigate back to results
                        back_btn = page.locator('button[aria-label="Back"]')
                        if await back_btn.count() > 0:
                            await back_btn.first.click()
                            await human_delay(1.5, 2.5)
                        else:
                            await page.go_back()
                            await human_delay(2, 3)

                    results.append(biz)

                except Exception as e:
                    logger.debug(f"Error extracting detail for {link_info['name']}: {e}")
                    results.append(biz)

            return results

        except Exception as e:
            logger.error(f"Search failed for '{query}': {e}")
            try:
                await page.screenshot(path=f"{Config.DATA_RAW}/debug_error.png")
            except Exception:
                pass
            return results
        finally:
            await page.close()

    async def _extract_detail_from_pane(self, page: Page) -> dict:
        return await page.evaluate(r"""
            () => {
                const result = {rating: '', reviews_count: '', category: '', address: '', phone: '', website: '', hours: ''};

                // Rating
                const spans = document.querySelectorAll('span[aria-hidden="true"]');
                for (const el of spans) {
                    const t = el.textContent.trim();
                    if (/^\d\.\d$/.test(t)) { result.rating = t; break; }
                }

                // Reviews count
                for (const el of document.querySelectorAll('span')) {
                    const lbl = el.getAttribute('aria-label') || '';
                    if (lbl.includes('review')) {
                        const m = lbl.match(/[\d,]+/);
                        if (m) result.reviews_count = m[0].replace(/,/g, '');
                        break;
                    }
                    const t = el.textContent.trim();
                    if (/^\([\d,]+\)$/.test(t)) {
                        result.reviews_count = t.replace(/[(),]/g, '');
                    }
                }

                // Category
                const catBtn = document.querySelector('button[jsaction*="category"]');
                if (catBtn) result.category = catBtn.textContent.trim();

                // Address
                const addrBtn = document.querySelector('button[data-item-id="address"]');
                if (addrBtn) result.address = addrBtn.textContent.trim();

                // Phone
                const phoneBtn = document.querySelector('button[data-item-id*="phone"]');
                if (phoneBtn) {
                    const t = phoneBtn.textContent.trim();
                    const digits = t.replace(/\D/g, '');
                    if (digits.length >= 10) result.phone = t;
                }

                // Website
                const webEl = document.querySelector('a[data-item-id="authority"]');
                if (webEl) {
                    result.website = webEl.href || '';
                }

                // Hours
                const hoursEl = document.querySelector('[aria-label*="hours"]');
                if (hoursEl) result.hours = hoursEl.getAttribute('aria-label') || '';

                return result;
            }
        """)

    async def scrape_bulk(
        self,
        searches: list[dict],
        max_results_per: int = 30,
    ) -> list[dict]:
        all_results: list[dict] = []
        for search in searches:
            results = await self.scrape_search(
                niche=search["niche"],
                city=search["city"],
                state=search["state"],
                max_results=max_results_per,
            )
            all_results.extend(results)
            await human_delay(5, 10)
        return all_results
