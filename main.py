import asyncio
import sys
import os

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.panel import Panel
from rich.progress import Progress, TextColumn, BarColumn

from config import Config
from scrapers.google_maps_scraper import GoogleMapsScraper
from scrapers.website_scraper import WebsiteScraper
from scrapers.review_scraper import ReviewScraper
from scrapers.linkedin_finder import LinkedInFinder
from ai.website_analyzer import WebsiteAnalyzer
from ai.owner_extractor import OwnerExtractor
from ai.lead_scorer import LeadScorer
from exporters.csv_exporter import CSVExporter
from exporters.excel_exporter import ExcelExporter
from utils.helpers import deduplicate_leads
from utils.logger import logger

console = Console()


def print_banner():
    banner = """
    ╔══════════════════════════════════════════════╗
    ║      AI Lead Generation System v1.0          ║
    ║      Local Business Scraper & Analyzer       ║
    ╚══════════════════════════════════════════════╝
    """
    console.print(Panel(banner, style="bold cyan"))


def get_search_inputs() -> list[dict]:
    console.print("\n[bold]Available niches:[/bold]")
    for i, niche in enumerate(Config.NICHES, 1):
        console.print(f"  {i}. {niche}")
    console.print(f"  {len(Config.NICHES) + 1}. Custom")

    searches = []

    while True:
        console.print("\n[bold yellow]--- Add a search ---[/bold yellow]")

        niche_input = Prompt.ask(
            "Select niche (number or custom text)",
            default="1",
        )
        try:
            idx = int(niche_input) - 1
            if 0 <= idx < len(Config.NICHES):
                niche = Config.NICHES[idx]
            else:
                niche = Prompt.ask("Enter custom niche")
        except ValueError:
            niche = niche_input

        city = Prompt.ask("Enter city", default="Dallas")
        state = Prompt.ask("Enter state", default="TX")
        max_results = IntPrompt.ask("Max leads to scrape", default=20)

        searches.append({
            "niche": niche,
            "city": city,
            "state": state,
            "max_results": max_results,
        })

        if not Confirm.ask("Add another search?", default=False):
            break

    return searches


async def run_pipeline(searches: list[dict]):
    maps_scraper = GoogleMapsScraper()
    website_scraper = WebsiteScraper()
    review_scraper = ReviewScraper()
    linkedin_finder = LinkedInFinder()
    website_analyzer = WebsiteAnalyzer()
    owner_extractor = OwnerExtractor()
    lead_scorer = LeadScorer()
    csv_exporter = CSVExporter()
    excel_exporter = ExcelExporter()

    all_leads: list[dict] = []

    try:
        # Step 1: Google Maps scraping
        console.print("\n[bold green]Step 1: Scraping Google Maps...[/bold green]")
        await maps_scraper.start_browser()

        for search in searches:
            console.print(f"  Scraping {search['niche']} in {search['city']}, {search['state']}...")
            businesses = await maps_scraper.scrape_search(
                niche=search["niche"],
                city=search["city"],
                state=search["state"],
                max_results=search.get("max_results", 20),
            )

            console.print(f"  Found [bold]{len(businesses)}[/bold] businesses")
            all_leads.extend(businesses)

        await maps_scraper.close()
        all_leads = deduplicate_leads(all_leads)
        console.print(f"\nTotal unique businesses: [bold]{len(all_leads)}[/bold]")

        # Step 2: Website scraping
        console.print("\n[bold green]Step 2: Scraping websites...[/bold green]")
        await website_scraper.start()

        with_website = [l for l in all_leads if l.get("has_website") and l.get("website")]
        without_website = [l for l in all_leads if not l.get("has_website")]
        console.print(f"  {len(with_website)} have websites, {len(without_website)} do not (HIGH PRIORITY)")

        for i, lead in enumerate(with_website):
            console.print(f"  [{i+1}/{len(with_website)}] Scraping {lead['website'][:60]}...")
            try:
                website_data = await website_scraper.scrape_website(lead["website"])
                lead["_website_data"] = website_data
                lead["emails"] = website_data.get("emails", [])
                if website_data.get("phones") and not lead.get("phone"):
                    lead["phone"] = website_data["phones"][0]
                lead["social_links"] = website_data.get("social_links", {})
            except Exception as e:
                logger.debug(f"Website scrape failed: {e}")

        await website_scraper.close()

        # Step 3: Analyze websites
        console.print("\n[bold green]Step 3: Analyzing websites with AI...[/bold green]")
        for lead in all_leads:
            website_data = lead.get("_website_data", {})
            analysis = website_analyzer.analyze(lead, website_data)
            lead["website_score"] = analysis.get("website_score", 0)
            lead["automation_opportunities"] = analysis.get("automation_opportunities", [])

            features = website_data.get("features", {})
            lead["has_chatbot"] = features.get("has_chatbot", False)
            lead["has_booking"] = features.get("has_booking", False)
            lead["technologies"] = website_data.get("technologies", [])

        # Step 4: Extract owners
        console.print("\n[bold green]Step 4: Extracting owner information...[/bold green]")
        for lead in all_leads:
            website_data = lead.get("_website_data", {})
            if website_data:
                owner = owner_extractor.extract(lead, website_data)
                lead["owner_name"] = owner.get("owner_name", "")
                lead["owner_title"] = owner.get("owner_title", "")

            # LinkedIn search URL
            lead["linkedin_search_url"] = linkedin_finder.generate_search_url(
                lead.get("business_name", ""),
                lead.get("city", ""),
                lead.get("state", ""),
            )

        # Step 5: Score leads
        console.print("\n[bold green]Step 5: Scoring leads...[/bold green]")
        for lead in all_leads:
            website_data = lead.get("_website_data", {})
            analysis = {"website_score": lead.get("website_score", 0),
                        "automation_opportunities": lead.get("automation_opportunities", [])}
            scores = lead_scorer.score(lead, analysis)
            lead.update(scores)

        # Sort by priority and score
        priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        all_leads.sort(key=lambda x: (
            priority_order.get(x.get("lead_priority", "LOW"), 2),
            -float(x.get("overall_lead_score", 0)),
        ))

        # Step 6: Export
        console.print("\n[bold green]Step 6: Exporting leads...[/bold green]")

        # Clean internal data before export
        for lead in all_leads:
            lead.pop("_website_data", None)

        csv_path = csv_exporter.export(all_leads)
        excel_path = excel_exporter.export(all_leads)

        # Print summary
        console.print("\n")
        _print_summary(all_leads, csv_path, excel_path)

    except Exception as e:
        logger.error(f"Pipeline error: {e}")
        raise
    finally:
        try:
            await maps_scraper.close()
        except Exception:
            pass
        try:
            await website_scraper.close()
        except Exception:
            pass


def _print_summary(leads: list[dict], csv_path: str, excel_path: str):
    table = Table(title="Lead Generation Summary", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    total = len(leads)
    high = sum(1 for l in leads if l.get("lead_priority") == "HIGH")
    medium = sum(1 for l in leads if l.get("lead_priority") == "MEDIUM")
    low = sum(1 for l in leads if l.get("lead_priority") == "LOW")
    no_website = sum(1 for l in leads if not l.get("has_website"))
    with_email = sum(1 for l in leads if l.get("emails") or l.get("email"))
    with_owner = sum(1 for l in leads if l.get("owner_name"))

    table.add_row("Total Leads", str(total))
    table.add_row("HIGH Priority", f"[red]{high}[/red]")
    table.add_row("MEDIUM Priority", f"[yellow]{medium}[/yellow]")
    table.add_row("LOW Priority", f"[green]{low}[/green]")
    table.add_row("No Website", str(no_website))
    table.add_row("With Email", str(with_email))
    table.add_row("Owner Found", str(with_owner))
    table.add_row("CSV Export", csv_path)
    table.add_row("Excel Export", excel_path)

    console.print(table)

    # Top leads preview
    if leads:
        top_table = Table(title="Top 10 Leads", show_header=True, show_lines=True)
        top_table.add_column("#", width=3)
        top_table.add_column("Business", width=30)
        top_table.add_column("Priority", width=8)
        top_table.add_column("Score", width=6)
        top_table.add_column("Website", width=5)
        top_table.add_column("Phone", width=15)
        top_table.add_column("Email", width=25)

        for i, lead in enumerate(leads[:10], 1):
            priority = lead.get("lead_priority", "")
            style = {"HIGH": "red", "MEDIUM": "yellow", "LOW": "green"}.get(priority, "")
            emails = lead.get("emails", []) or [lead.get("email", "")]
            top_table.add_row(
                str(i),
                lead.get("business_name", "")[:30],
                f"[{style}]{priority}[/{style}]",
                str(lead.get("overall_lead_score", "")),
                "Yes" if lead.get("has_website") else "[red]No[/red]",
                lead.get("phone", ""),
                (emails[0] if emails and emails[0] else "")[:25],
            )

        console.print(top_table)


async def run_quick(niche: str, city: str, state: str, max_results: int = 20):
    searches = [{"niche": niche, "city": city, "state": state, "max_results": max_results}]
    await run_pipeline(searches)


def main():
    print_banner()

    mode = Prompt.ask(
        "Select mode",
        choices=["interactive", "quick", "bulk"],
        default="interactive",
    )

    if mode == "interactive":
        searches = get_search_inputs()
        asyncio.run(run_pipeline(searches))

    elif mode == "quick":
        niche = Prompt.ask("Niche", default="HVAC")
        city = Prompt.ask("City", default="Dallas")
        state = Prompt.ask("State", default="TX")
        max_results = IntPrompt.ask("Max results", default=20)
        asyncio.run(run_quick(niche, city, state, max_results))

    elif mode == "bulk":
        console.print("[bold]Bulk mode: processing all niches across multiple cities[/bold]")
        cities_input = Prompt.ask(
            "Enter cities (comma-separated)",
            default="Dallas TX, Houston TX, Miami FL",
        )
        max_per = IntPrompt.ask("Max leads per search", default=15)

        searches = []
        for city_state in cities_input.split(","):
            parts = city_state.strip().rsplit(" ", 1)
            if len(parts) == 2:
                city, state = parts
            else:
                city, state = parts[0], "TX"

            for niche in Config.NICHES:
                searches.append({
                    "niche": niche,
                    "city": city.strip(),
                    "state": state.strip(),
                    "max_results": max_per,
                })

        console.print(f"Total searches to run: [bold]{len(searches)}[/bold]")
        if Confirm.ask("Proceed?", default=True):
            asyncio.run(run_pipeline(searches))


if __name__ == "__main__":
    main()
