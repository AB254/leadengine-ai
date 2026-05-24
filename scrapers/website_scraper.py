import asyncio
import aiohttp
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from utils.logger import logger
from utils.helpers import human_delay, random_user_agent, clean_text
from utils.email_extractor import extract_emails_from_text, extract_phones_from_text, extract_social_links
from utils.validators import clean_url
from config import Config
from tenacity import retry, stop_after_attempt, wait_exponential


class WebsiteScraper:
    def __init__(self):
        self.session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        timeout = aiohttp.ClientTimeout(total=20)
        self.session = aiohttp.ClientSession(timeout=timeout)

    async def close(self) -> None:
        if self.session:
            await self.session.close()

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=5))
    async def _fetch_page(self, url: str) -> str:
        headers = {**Config.HEADERS, "User-Agent": random_user_agent()}
        async with self.session.get(url, headers=headers, ssl=False) as resp:
            if resp.status == 200:
                return await resp.text(errors="replace")
            return ""

    def _find_subpages(self, base_url: str, html: str) -> dict[str, str]:
        soup = BeautifulSoup(html, "lxml")
        parsed_base = urlparse(base_url)
        pages: dict[str, str] = {}
        target_keywords = {
            "about": ["about", "about-us", "our-story", "who-we-are"],
            "contact": ["contact", "contact-us", "get-in-touch", "reach-us"],
            "team": ["team", "our-team", "staff", "meet-the-team", "leadership"],
            "services": ["services", "our-services", "what-we-do"],
        }

        for link in soup.find_all("a", href=True):
            href = link["href"].lower().strip()
            full_url = urljoin(base_url, link["href"])
            parsed = urlparse(full_url)

            if parsed.netloc != parsed_base.netloc:
                continue

            for page_type, keywords in target_keywords.items():
                if page_type not in pages:
                    for kw in keywords:
                        if kw in href or kw in (link.get_text() or "").lower():
                            pages[page_type] = full_url
                            break
        return pages

    def _extract_technologies(self, html: str) -> list[str]:
        techs = []
        checks = {
            "WordPress": ["wp-content", "wp-includes", "wordpress"],
            "Wix": ["wix.com", "wixsite", "_wix"],
            "Squarespace": ["squarespace.com", "sqsp"],
            "Shopify": ["shopify", "cdn.shopify"],
            "React": ["react", "_next"],
            "Next.js": ["_next/static", "__next"],
            "Webflow": ["webflow.com"],
            "GoDaddy": ["godaddy", "secureserver"],
            "jQuery": ["jquery"],
            "Bootstrap": ["bootstrap"],
        }
        html_lower = html.lower()
        for tech, indicators in checks.items():
            if any(ind in html_lower for ind in indicators):
                techs.append(tech)
        return techs

    def _detect_features(self, html: str) -> dict[str, bool]:
        html_lower = html.lower()
        return {
            "has_chatbot": any(
                x in html_lower
                for x in [
                    "tawk.to", "intercom", "drift", "livechat", "zendesk",
                    "hubspot", "crisp", "tidio", "chatbot", "live chat",
                ]
            ),
            "has_booking": any(
                x in html_lower
                for x in [
                    "calendly", "acuity", "booksy", "scheduling", "book now",
                    "book online", "schedule", "appointment", "vagaro",
                    "mindbody", "housecallpro", "jobber",
                ]
            ),
            "has_contact_form": any(
                x in html_lower
                for x in [
                    '<form', "contact form", "formspree", "typeform",
                    "jotform", "google forms",
                ]
            ),
            "has_ssl": "https" in html_lower[:200],
            "has_analytics": any(
                x in html_lower
                for x in ["google-analytics", "gtag", "gtm", "analytics"]
            ),
        }

    async def scrape_website(self, url: str) -> dict:
        url = clean_url(url)
        if not url:
            return {}

        logger.info(f"Scraping website: {url}")
        result = {
            "url": url,
            "emails": [],
            "phones": [],
            "social_links": {},
            "technologies": [],
            "features": {},
            "pages_scraped": [],
            "all_text": "",
            "owner_hints": [],
        }

        try:
            homepage_html = await self._fetch_page(url)
            if not homepage_html:
                logger.warning(f"Could not fetch: {url}")
                return result

            result["pages_scraped"].append(url)
            all_text = homepage_html

            # Find subpages
            subpages = self._find_subpages(url, homepage_html)
            for page_type, page_url in subpages.items():
                await human_delay(1, 2)
                try:
                    html = await self._fetch_page(page_url)
                    if html:
                        all_text += "\n" + html
                        result["pages_scraped"].append(page_url)
                except Exception as e:
                    logger.debug(f"Failed to fetch {page_type} page: {e}")

            result["emails"] = extract_emails_from_text(all_text)
            result["phones"] = extract_phones_from_text(all_text)
            result["social_links"] = extract_social_links(all_text)
            result["technologies"] = self._extract_technologies(all_text)
            result["features"] = self._detect_features(all_text)

            # Extract owner hints from about/team pages
            soup = BeautifulSoup(all_text, "lxml")
            result["owner_hints"] = self._extract_owner_hints(soup)
            result["all_text"] = clean_text(soup.get_text(separator=" ")[:10000])

        except Exception as e:
            logger.error(f"Website scrape failed for {url}: {e}")

        return result

    def _extract_owner_hints(self, soup: BeautifulSoup) -> list[str]:
        hints = []
        title_keywords = [
            "owner", "founder", "ceo", "president", "director",
            "principal", "managing", "proprietor",
        ]
        for el in soup.find_all(["h1", "h2", "h3", "h4", "p", "span", "div"]):
            text = clean_text(el.get_text())
            text_lower = text.lower()
            if any(kw in text_lower for kw in title_keywords) and len(text) < 200:
                hints.append(text)

        # Schema markup
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                import json
                data = json.loads(script.string or "")
                if isinstance(data, dict):
                    for field in ["founder", "employee", "author", "name"]:
                        if field in data:
                            val = data[field]
                            if isinstance(val, str):
                                hints.append(f"{field}: {val}")
                            elif isinstance(val, dict) and "name" in val:
                                hints.append(f"{field}: {val['name']}")
            except Exception:
                pass

        return hints[:10]

    async def scrape_batch(self, urls: list[str]) -> list[dict]:
        sem = asyncio.Semaphore(Config.MAX_CONCURRENT)

        async def _scrape(url: str) -> dict:
            async with sem:
                result = await self.scrape_website(url)
                await human_delay()
                return result

        return await asyncio.gather(*[_scrape(u) for u in urls])
