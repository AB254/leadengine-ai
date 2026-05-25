import asyncio
import re
from urllib.parse import quote_plus, urlparse
import aiohttp
from bs4 import BeautifulSoup
from utils.logger import logger
from utils.helpers import human_delay, random_user_agent, clean_text
from utils.validators import is_valid_phone, clean_url, is_valid_website
from utils.email_extractor import extract_phones_from_text
from config import Config
from tenacity import retry, stop_after_attempt, wait_exponential

SKIP_DOMAINS = {
    "yelp.com", "yellowpages.com", "bbb.org", "wikipedia.org",
    "facebook.com", "instagram.com", "youtube.com", "reddit.com",
    "homeadvisor.com", "angi.com", "thumbtack.com", "nextdoor.com",
    "mapquest.com", "manta.com", "superpages.com", "citysearch.com",
    "merchantcircle.com", "chamberofcommerce.com", "buildzoom.com",
    "porch.com", "houzz.com", "expertise.com", "bark.com",
    "hvacapproved.com", "bestpickreports.com", "heatingin.com",
    "homeservicesreview.com", "networx.com", "fixr.com",
    "thermostat.com", "furnacecompare.com", "improvenet.com",
    "google.com", "google.co", "bing.com", "duckduckgo.com",
    "amazon.com", "linkedin.com", "twitter.com", "x.com",
    "pinterest.com", "tiktok.com", "craigslist.org",
    "forbes.com", "bobvila.com", "thisoldhouse.com",
    "angieslist.com", "kudzu.com", "trustdale.com",
}

GENERIC_TITLES = {
    "home", "about", "about us", "contact", "contact us", "services",
    "reviews", "pricing", "blog", "news", "login", "search results",
    "find", "faq", "gallery", "portfolio", "testimonials", "careers",
    "our services", "our team", "get a quote", "free estimate",
    "schedule", "locations", "areas we serve", "privacy policy",
}


class GoogleMapsScraper:
    def __init__(self):
        self.seen_names: set[str] = set()
        self.session: aiohttp.ClientSession | None = None

    async def start_browser(self) -> None:
        timeout = aiohttp.ClientTimeout(total=30)
        self.session = aiohttp.ClientSession(timeout=timeout)

    async def close(self) -> None:
        if self.session:
            await self.session.close()

    def _headers(self) -> dict:
        return {
            "User-Agent": random_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
        }

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=3, max=10))
    async def _fetch(self, url: str) -> str:
        async with self.session.get(url, headers=self._headers(), ssl=False, allow_redirects=True) as resp:
            if resp.status == 200:
                html = await resp.text(errors="replace")
                if "anomaly" in html[:500].lower() or "botnet" in html[:500].lower():
                    logger.warning("Rate limited, backing off")
                    return ""
                return html
            logger.warning(f"HTTP {resp.status} for {url[:80]}")
            return ""

    async def scrape_search(
        self, niche: str, city: str, state: str, max_results: int = 50
    ) -> list[dict]:
        query = f"{niche} in {city}, {state}"
        logger.info(f"Searching: {query}")
        all_results: list[dict] = []

        ddg = await self._scrape_duckduckgo(niche, city, state)
        all_results.extend(ddg)
        logger.info(f"  DuckDuckGo query 1: {len(ddg)} businesses")

        await human_delay(5, 8)

        ddg2 = await self._scrape_duckduckgo_alt(niche, city, state)
        all_results.extend(ddg2)
        logger.info(f"  DuckDuckGo query 2: {len(ddg2)} businesses")

        if len(all_results) < max_results:
            await human_delay(5, 8)
            ddg3 = await self._scrape_duckduckgo_variation(niche, city, state)
            all_results.extend(ddg3)
            logger.info(f"  DuckDuckGo query 3: {len(ddg3)} businesses")

        unique = []
        for biz in all_results:
            key = biz["business_name"].lower().strip()
            if key not in self.seen_names and len(unique) < max_results:
                self.seen_names.add(key)
                unique.append(biz)

        logger.info(f"  Total unique: {len(unique)} businesses")
        return unique

    async def _scrape_duckduckgo(self, niche: str, city: str, state: str) -> list[dict]:
        query = f"{niche} companies {city} {state} phone address"
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
        html = await self._fetch(url)
        if not html:
            return []
        return self._parse_ddg_html(html, niche, city, state)

    async def _scrape_duckduckgo_alt(self, niche: str, city: str, state: str) -> list[dict]:
        query = f"best {niche} near {city} {state} reviews"
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
        html = await self._fetch(url)
        if not html:
            return []
        return self._parse_ddg_html(html, niche, city, state)

    async def _scrape_duckduckgo_variation(self, niche: str, city: str, state: str) -> list[dict]:
        niche_lower = niche.lower()
        alt_terms = {
            "hvac": "heating and cooling contractor",
            "plumbing": "plumber",
            "roofing": "roofer",
            "construction": "general contractor",
            "dental": "dentist office",
            "salon": "hair salon barbershop",
            "med spa": "medical spa aesthetics",
            "real estate": "real estate agent realtor",
            "home services": "handyman home repair",
        }
        alt = alt_terms.get(niche_lower, niche)
        query = f"{alt} {city} {state} local business"
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
        html = await self._fetch(url)
        if not html:
            return []
        return self._parse_ddg_html(html, niche, city, state)

    def _parse_ddg_html(self, html: str, niche: str, city: str, state: str) -> list[dict]:
        results = []
        soup = BeautifulSoup(html, "lxml")

        for result_div in soup.select(".result"):
            try:
                title_el = result_div.select_one(".result__a")
                if not title_el:
                    continue
                title = clean_text(title_el.get_text())
                link = title_el.get("href", "")

                snippet_el = result_div.select_one(".result__snippet")
                snippet = clean_text(snippet_el.get_text()) if snippet_el else ""

                url_el = result_div.select_one(".result__url")
                display_url = clean_text(url_el.get_text()) if url_el else ""

                url_lower = (link + display_url).lower()
                if any(d in url_lower for d in SKIP_DOMAINS):
                    continue

                if self._is_aggregator_page(title, display_url, snippet):
                    continue

                biz_name = self._extract_business_name(title, niche)
                if not biz_name or len(biz_name) < 3:
                    continue

                biz = self._build_business(biz_name, niche, city, state)

                actual_url = self._extract_best_url(link, display_url)
                if actual_url:
                    biz["website"] = actual_url
                    biz["has_website"] = True

                phones = extract_phones_from_text(snippet)
                if phones:
                    biz["phone"] = phones[0]

                rating_match = re.search(r'(\d\.\d)\s*(?:star|rating|/\s*5|out of)', snippet, re.IGNORECASE)
                if rating_match:
                    biz["rating"] = rating_match.group(1)

                review_match = re.search(r'(\d[\d,]*)\s*(?:review|rating)', snippet, re.IGNORECASE)
                if review_match:
                    biz["reviews_count"] = review_match.group(1).replace(",", "")

                results.append(biz)
            except Exception as e:
                logger.debug(f"DDG parse error: {e}")
                continue

        return results

    def _is_aggregator_page(self, title: str, url: str, snippet: str) -> bool:
        title_lower = title.lower()
        agg_patterns = [
            r'\d+\s+best\b', r'top\s+\d+\b', r'\brated\s+by\b',
            r'\bcompare\b.*\bquotes?\b', r'\bfind\s+(?:the\s+)?best\b',
            r'\bhiring guide\b', r'\bcost guide\b', r'\bvs\.?\b',
            r'\d+\s+(?:companies|contractors|services)\s+in\b',
        ]
        for pat in agg_patterns:
            if re.search(pat, title_lower):
                return True

        url_lower = url.lower()
        agg_url_parts = [
            "/top-", "/best-", "/compare", "/cost-guide",
            "/hiring-guide", "/directory", "/listings",
        ]
        if any(p in url_lower for p in agg_url_parts):
            return True

        return False

    def _extract_best_url(self, link: str, display_url: str) -> str:
        for raw in [display_url, link]:
            if not raw:
                continue
            url = raw.strip()
            if not url.startswith("http"):
                url = "https://" + url
            parsed = urlparse(url)
            if not parsed.netloc:
                continue
            domain = parsed.netloc.lower().replace("www.", "")
            if any(d in domain for d in SKIP_DOMAINS):
                continue
            root = f"https://{parsed.netloc}"
            if parsed.path and parsed.path != "/":
                clean_path = parsed.path.rstrip("/")
                depth = clean_path.count("/")
                if depth <= 1:
                    return root + clean_path
                return root
            return root
        return ""

    def _extract_business_name(self, title: str, niche: str) -> str:
        # Split on pipe first, then dash - ordered by priority
        pipe_parts = [p.strip() for p in re.split(r'\s+\|\s+', title) if p.strip()]

        # Take first pipe segment, then split on dash within it
        segment = pipe_parts[0] if pipe_parts else title
        dash_parts = [p.strip() for p in re.split(r'\s+[-–—]\s+', segment) if p.strip()]
        first = dash_parts[0] if dash_parts else segment

        # Clean the candidate
        name = self._clean_name(first, niche)

        # If first part looks generic, try second parts
        if not name or self._looks_like_description(name):
            for fallback_list in [pipe_parts[1:], dash_parts[1:]]:
                for fb in fallback_list:
                    cleaned = self._clean_name(fb, niche)
                    if cleaned and not self._looks_like_description(cleaned):
                        name = cleaned
                        break
                if name and not self._looks_like_description(name):
                    break

        if not name or name.lower() in GENERIC_TITLES or len(name) < 3:
            return ""
        if self._looks_like_description(name):
            return ""
        if self._looks_like_tagline(name):
            return ""
        if len(name) > 70:
            return ""

        return name

    def _clean_name(self, raw: str, niche: str) -> str:
        name = re.sub(r'\s*\.{2,}\s*$', '', raw).strip()
        name = re.sub(r',?\s*(?:Dallas|Houston|Austin|San Antonio|Fort Worth|DFW|' +
                       r'Phoenix|Denver|Miami|Atlanta|Chicago|Los Angeles|New York|Seattle)\s*'
                       r',?\s*(?:TX|Texas|AZ|CO|FL|GA|IL|CA|NY|WA)?\s*$', '', name, flags=re.IGNORECASE).strip()
        name = re.sub(r'\s*,?\s*(?:LLC|Inc|Corp|Co|Ltd)\s*\.?\s*$', '', name, flags=re.IGNORECASE).strip()
        name = re.sub(r'\s*[-–—]\s+A\s+Dave\s+Lennox.*$', '', name, flags=re.IGNORECASE).strip()
        name = re.sub(r'\s*,?\s*$', '', name).strip()
        return name

    def _looks_like_tagline(self, text: str) -> bool:
        tagline_patterns = [
            r'^same[-\s]day\b', r'^honest\b', r'^affordable\b',
            r'^licensed\b', r'^trusted\b', r'^reliable\b',
            r'^quality\b.*\b(?:service|work|repair)', r'^fast\b.*\b(?:service|response)',
            r'^free\s+(?:estimate|quote)', r'^call\s+(?:us|now|today)',
            r'^get\s+a\s+(?:free|quote)', r'^schedule\b',
            r'^(?:ac|hvac),?\s+(?:heating|cooling|hvac|furnace)\b.*(?:repair|service)',
            r'^(?:ac|hvac)[,\s]+(?:hvac|furnace|heating|cooling)\s*&\s*(?:furnace|repair|service)',
        ]
        for pat in tagline_patterns:
            if re.search(pat, text, re.IGNORECASE):
                return True
        return False

    def _looks_like_description(self, text: str) -> bool:
        patterns = [
            r'^(?:the\s+)?(?:\d+\s+)?best\s+.+\s+(?:in|near|for)\b',
            r'^\d+\s+(?:best|top)\s+',
            r'\s+(?:in|near|for)\s+\d{4,}$',
            r'^(?:ac|hvac|plumbing|roofing)\s+(?:services?|repairs?|installation)\s+(?:in|near)\b',
            r'^(?:top|best)\s*[-‑]?\s*rated\b',
            r'^heating\s+&\s+air\s+conditioning\s+(?:repair|service)\s+in\b',
            r'^local\s+.+\s+(?:company|contractor|plumber|service)',
            r'^(?:ac|hvac|plumbing|roofing|heating|cooling)\s+(?:services?|repairs?)\s+in\b',
            r'(?:companies|contractors|services)\s+(?:in|near)\s+',
        ]
        for pat in patterns:
            if re.search(pat, text, re.IGNORECASE):
                return True
        return False

    def _build_business(self, name: str, niche: str, city: str, state: str) -> dict:
        return {
            "business_name": clean_text(name),
            "niche": niche,
            "city": city,
            "state": state,
            "google_maps_url": f"https://www.google.com/maps/search/{quote_plus(name + ' ' + city + ' ' + state)}",
            "website": "",
            "has_website": False,
            "phone": "",
            "address": "",
            "rating": "",
            "reviews_count": "",
            "category": niche,
            "hours": "",
            "description": "",
        }

    async def scrape_bulk(self, searches: list[dict], max_results_per: int = 30) -> list[dict]:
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
