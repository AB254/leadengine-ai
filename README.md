# AI Lead Generation System

Local business lead scraper and analyzer for cold outreach campaigns targeting website development, AI receptionist, and automation services.

## Features

- **Google Maps Scraping** — Playwright-based scraper with anti-detection, auto-scrolling, and detail page extraction
- **Website Analysis** — Crawls business websites, detects technologies, chatbots, booking systems, and extracts emails/phones/socials
- **AI Lead Scoring** — Scores leads on website quality, AI receptionist need, and automation potential
- **Owner Extraction** — Finds decision-maker names from website content and schema markup
- **Review Analysis** — Detects pain points (missed calls, poor communication) from Google reviews
- **CSV/Excel Export** — Color-coded priority exports ready for outreach

## Target Niches

HVAC, Salons, Construction, Roofing, Plumbing, Dental Clinics, Med Spas, Real Estate, Home Services

## Setup

```bash
# 1. Clone and enter directory
cd lead-gen-system

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install Playwright browsers
playwright install chromium

# 5. Copy env file
copy .env.example .env       # Windows
# cp .env.example .env       # Mac/Linux
```

## Usage

### Interactive Mode
```bash
python main.py
# Select "interactive", choose niches, cities, and number of leads
```

### Quick Mode
```bash
python main.py
# Select "quick", enter niche/city/state/count
```

### Bulk Mode
```bash
python main.py
# Select "bulk", enter multiple cities — runs all niches across all cities
```

## Project Structure

```
lead-gen-system/
├── main.py                 # Entry point with 3 modes
├── config.py               # Configuration and settings
├── scrapers/
│   ├── google_maps_scraper.py   # Google Maps Playwright scraper
│   ├── website_scraper.py       # Website content scraper
│   ├── review_scraper.py        # Google review pain point analyzer
│   └── linkedin_finder.py       # LinkedIn search URL generator
├── ai/
│   ├── website_analyzer.py      # Website quality scoring
│   ├── owner_extractor.py       # Decision-maker name extraction
│   └── lead_scorer.py           # Lead priority scoring engine
├── exporters/
│   ├── csv_exporter.py          # CSV export
│   └── excel_exporter.py        # Excel export with color-coding
├── utils/
│   ├── logger.py                # Rich logging
│   ├── helpers.py               # Delays, user agents, dedup
│   ├── validators.py            # Email/phone/URL validation
│   └── email_extractor.py       # Email, phone, social extraction
├── prompts/
│   └── scraping_prompts.py      # AI prompt templates
└── data/exports/                # Output directory
```

## Lead Scoring

| Priority | Criteria |
|----------|----------|
| HIGH | No website, outdated website, poor reviews, no chatbot/booking |
| MEDIUM | Decent website but weak automation |
| LOW | Modern optimized website |

## CSV Output Columns

business_name, niche, city, state, website, has_website, phone, email, owner_name, owner_title, linkedin_search_url, facebook_url, instagram_url, google_maps_url, reviews_count, rating, website_score, ai_receptionist_score, automation_score, overall_lead_score, lead_priority, technologies, has_chatbot, has_booking, automation_opportunities, suggested_pitch, notes

## Configuration

Edit `.env` to customize:
- `MAX_CONCURRENT_SCRAPERS` — parallel website scrapes (default: 3)
- `DELAY_MIN_SECONDS` / `DELAY_MAX_SECONDS` — human-like delays
- `MAX_RETRIES` — retry failed requests
- `OPENAI_API_KEY` — optional, for ScrapeGraphAI enhanced extraction
- `USE_OLLAMA` — use free local AI models

## Notes

- Uses human-like delays and randomized user agents
- No paid APIs required — fully independent
- Respects rate limits with configurable delays
- Deduplicates businesses automatically
- Validates emails and phone numbers
