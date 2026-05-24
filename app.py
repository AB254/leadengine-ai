import sys
import os
import subprocess

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Auto-install Playwright browser on first run (needed for cloud deploy)
_pw_marker = os.path.join(os.path.dirname(__file__), ".playwright_installed")
if not os.path.exists(_pw_marker):
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=False)
    os.makedirs(os.path.dirname(_pw_marker) or ".", exist_ok=True)
    open(_pw_marker, "w").close()

import streamlit as st
import asyncio
import pandas as pd
import json
from datetime import datetime

from config import Config
from scrapers.google_maps_scraper import GoogleMapsScraper
from scrapers.website_scraper import WebsiteScraper
from scrapers.linkedin_finder import LinkedInFinder
from ai.website_analyzer import WebsiteAnalyzer
from ai.owner_extractor import OwnerExtractor
from ai.lead_scorer import LeadScorer
from exporters.csv_exporter import CSVExporter
from exporters.excel_exporter import ExcelExporter
from utils.helpers import deduplicate_leads
from utils.logger import logger

# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="LeadEngine AI",
    page_icon=":mag:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Refined CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

:root {
    --bg-primary: #06080d;
    --bg-card: #0f172a;
    --bg-card-hover: #1e293b;
    --accent: #6366f1;
    --accent-light: #a78bfa;
    --text-primary: #f1f5f9;
    --text-secondary: #94a3b8;
    --text-muted: #64748b;
    --border: rgba(99,102,241,0.12);
    --border-hover: rgba(99,102,241,0.3);
    --red: #ef4444;
    --amber: #f59e0b;
    --green: #10b981;
}

html, body, [class*="stApp"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

/* Hide Streamlit chrome */
#MainMenu, footer, header { display: none !important; }
[data-testid="stToolbar"] { display: none !important; }

/* Sidebar styling */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0a0f1a 0%, #0d1321 100%) !important;
    border-right: 1px solid var(--border) !important;
}

/* Buttons */
.stButton > button[kind="primary"],
div[data-testid="stButton"] > button[kind="primary"] {
    background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    padding: 0.6rem 1.5rem !important;
    font-weight: 600 !important;
    box-shadow: 0 4px 16px rgba(99,102,241,0.3) !important;
    transition: all 0.25s ease !important;
}
.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 8px 24px rgba(99,102,241,0.4) !important;
}

/* Download buttons */
.stDownloadButton > button {
    background: linear-gradient(135deg, #059669, #10b981) !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: linear-gradient(135deg, rgba(15,23,42,0.9), rgba(30,41,59,0.5)) !important;
    border: 1px solid var(--border) !important;
    border-radius: 14px !important;
    padding: 16px 20px !important;
    transition: border-color 0.25s ease, box-shadow 0.25s ease !important;
}
[data-testid="stMetric"]:hover {
    border-color: var(--border-hover) !important;
    box-shadow: 0 4px 20px rgba(99,102,241,0.08) !important;
}
[data-testid="stMetricLabel"] p {
    font-size: 0.78rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.06em !important;
    color: #94a3b8 !important;
    font-weight: 500 !important;
}
[data-testid="stMetricValue"] div {
    font-size: 1.9rem !important;
    font-weight: 700 !important;
    color: #f1f5f9 !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 0 !important;
    background: rgba(15,23,42,0.6) !important;
    border-radius: 12px !important;
    padding: 4px !important;
    border: 1px solid var(--border) !important;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 10px !important;
    padding: 8px 20px !important;
    font-weight: 500 !important;
    color: #94a3b8 !important;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #6366f1, #8b5cf6) !important;
    color: white !important;
}

/* Selectbox, inputs */
.stSelectbox [data-baseweb="select"] > div,
.stMultiSelect [data-baseweb="select"] > div {
    background: rgba(15,23,42,0.8) !important;
    border-color: rgba(99,102,241,0.15) !important;
    border-radius: 10px !important;
}

/* Dataframe */
[data-testid="stDataFrame"] {
    border: 1px solid var(--border) !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}

/* Dividers */
hr { border-color: rgba(99,102,241,0.08) !important; }

/* Glow line */
.glow-line {
    height: 2px;
    background: linear-gradient(90deg, transparent 0%, #6366f1 25%, #a78bfa 50%, #6366f1 75%, transparent 100%);
    border-radius: 2px;
    margin: 4px 0 20px 0;
    opacity: 0.7;
}
</style>
""", unsafe_allow_html=True)


# ── State init ───────────────────────────────────────────────────────────────
if "leads" not in st.session_state:
    st.session_state.leads = []
if "running" not in st.session_state:
    st.session_state.running = False
if "log" not in st.session_state:
    st.session_state.log = []


def add_log(msg: str, level: str = "info"):
    ts = datetime.now().strftime("%H:%M:%S")
    st.session_state.log.append({"time": ts, "msg": msg, "level": level})


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### :violet[LeadEngine] AI")
    st.caption("Local Business Intelligence Platform")
    st.markdown('<div class="glow-line"></div>', unsafe_allow_html=True)

    st.markdown("#### :gear: Search Configuration")

    niches = st.multiselect(
        "Target Niches",
        Config.NICHES,
        default=["HVAC"],
        help="Select one or more business niches to target",
    )
    custom_niche = st.text_input("Custom Niche", placeholder="e.g. Auto Repair")
    if custom_niche:
        niches.append(custom_niche)

    st.divider()
    st.markdown("#### :round_pushpin: Location")

    col_city, col_state = st.columns([2, 1])
    with col_city:
        city = st.text_input("City", value="Dallas")
    with col_state:
        state = st.text_input("State", value="TX", max_chars=2)

    max_results = st.slider("Leads per search", 5, 100, 15, 5)

    st.divider()
    st.markdown("#### :wrench: Options")

    scrape_websites = st.toggle("Scrape Websites", value=True)
    analyze_leads = st.toggle("AI Lead Scoring", value=True)
    extract_owners = st.toggle("Owner Detection", value=True)

    st.divider()
    st.markdown("#### :zap: Speed")
    delay_preset = st.select_slider(
        "Scraping Speed",
        options=["Stealth", "Balanced", "Fast"],
        value="Balanced",
    )

    st.divider()
    st.caption("v2.0 Premium Edition")


# ── Main Header ──────────────────────────────────────────────────────────────
st.markdown("# :violet[Lead Generation] Dashboard")
st.markdown("Discover, analyze, and score local business leads for outreach campaigns.")
st.markdown('<div class="glow-line"></div>', unsafe_allow_html=True)


# ── Async pipeline ───────────────────────────────────────────────────────────
async def run_scraping_pipeline(niches_list, city_val, state_val, max_res, do_websites, do_analysis, do_owners, speed):
    delays = {"Stealth": (4, 8), "Balanced": (2, 5), "Fast": (1, 3)}
    Config.DELAY_MIN, Config.DELAY_MAX = delays[speed]

    all_leads = []
    maps_scraper = GoogleMapsScraper()
    website_scraper = WebsiteScraper()
    linkedin_finder = LinkedInFinder()
    website_analyzer = WebsiteAnalyzer()
    owner_extractor_inst = OwnerExtractor()
    lead_scorer = LeadScorer()

    try:
        add_log("Launching headless browser...", "info")
        await maps_scraper.start_browser()
        add_log("Browser ready", "ok")

        for niche in niches_list:
            add_log(f"Searching: {niche} in {city_val}, {state_val}", "info")
            businesses = await maps_scraper.scrape_search(niche, city_val, state_val, max_res)
            add_log(f"Found {len(businesses)} listings for {niche}", "ok")
            all_leads.extend(businesses)

        await maps_scraper.close()
        all_leads = deduplicate_leads(all_leads)
        add_log(f"Total unique businesses: {len(all_leads)}", "ok")

        if do_websites:
            with_site = [l for l in all_leads if l.get("has_website") and l.get("website")]
            add_log(f"Scraping {len(with_site)} websites...", "info")
            await website_scraper.start()
            for i, lead in enumerate(with_site):
                try:
                    wd = await website_scraper.scrape_website(lead["website"])
                    lead["_website_data"] = wd
                    lead["emails"] = wd.get("emails", [])
                    if wd.get("phones") and not lead.get("phone"):
                        lead["phone"] = wd["phones"][0]
                    lead["social_links"] = wd.get("social_links", {})
                    add_log(f"  [{i+1}/{len(with_site)}] {lead['business_name'][:40]}", "ok")
                except Exception as e:
                    add_log(f"  Failed: {lead['business_name'][:30]} - {e}", "warn")
            await website_scraper.close()

        if do_analysis:
            add_log("Analyzing websites with AI...", "info")
            for lead in all_leads:
                wd = lead.get("_website_data", {})
                analysis = website_analyzer.analyze(lead, wd)
                lead["website_score"] = analysis.get("website_score", 0)
                lead["automation_opportunities"] = analysis.get("automation_opportunities", [])
                features = wd.get("features", {})
                lead["has_chatbot"] = features.get("has_chatbot", False)
                lead["has_booking"] = features.get("has_booking", False)
                lead["technologies"] = wd.get("technologies", [])

        if do_owners:
            add_log("Extracting owner information...", "info")
            for lead in all_leads:
                wd = lead.get("_website_data", {})
                if wd:
                    owner = owner_extractor_inst.extract(lead, wd)
                    lead["owner_name"] = owner.get("owner_name", "")
                    lead["owner_title"] = owner.get("owner_title", "")
                lead["linkedin_search_url"] = linkedin_finder.generate_search_url(
                    lead.get("business_name", ""), city_val, state_val
                )

        if do_analysis:
            add_log("Scoring leads...", "info")
            for lead in all_leads:
                analysis = {
                    "website_score": lead.get("website_score", 0),
                    "automation_opportunities": lead.get("automation_opportunities", []),
                }
                scores = lead_scorer.score(lead, analysis)
                lead.update(scores)

        po = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        all_leads.sort(key=lambda x: (po.get(x.get("lead_priority", "LOW"), 2), -float(x.get("overall_lead_score", 0))))

        for lead in all_leads:
            lead.pop("_website_data", None)

        csv_exp = CSVExporter()
        excel_exp = ExcelExporter()
        csv_path = csv_exp.export(all_leads)
        excel_path = excel_exp.export(all_leads)
        add_log(f"Exported {len(all_leads)} leads", "ok")

        return all_leads, csv_path, excel_path

    except Exception as e:
        add_log(f"Pipeline error: {e}", "err")
        return all_leads, None, None
    finally:
        try: await maps_scraper.close()
        except Exception: pass
        try: await website_scraper.close()
        except Exception: pass


# ── Launch controls ──────────────────────────────────────────────────────────
total_searches = len(niches)
launch_col, info_col = st.columns([1, 3])

with launch_col:
    run_btn = st.button(
        f":rocket: Launch Scraper ({total_searches} {'niche' if total_searches == 1 else 'niches'})",
        disabled=(total_searches == 0 or not city),
        use_container_width=True,
        type="primary",
    )

with info_col:
    est_time = total_searches * max_results * 5
    cols = st.columns(3)
    cols[0].markdown(f"**Est. time:** ~{est_time // 60}m {est_time % 60}s")
    cols[1].markdown(f"**Target:** ~{total_searches * max_results} leads")
    cols[2].markdown(f"**Mode:** {delay_preset}")


# ── Run pipeline ─────────────────────────────────────────────────────────────
if run_btn and not st.session_state.running:
    st.session_state.running = True
    st.session_state.log = []
    add_log("Pipeline started", "info")

    with st.status(":hourglass_flowing_sand: Scraping in progress...", expanded=True) as status:
        st.markdown("**Live Log**")
        log_area = st.empty()

        loop = asyncio.new_event_loop()
        leads, csv_path, excel_path = loop.run_until_complete(
            run_scraping_pipeline(niches, city, state, max_results, scrape_websites, analyze_leads, extract_owners, delay_preset)
        )
        loop.close()

        st.session_state.leads = leads
        st.session_state.csv_path = csv_path
        st.session_state.excel_path = excel_path
        st.session_state.running = False

        # Render log
        log_lines = []
        for entry in st.session_state.log:
            icon = {"ok": ":white_check_mark:", "warn": ":warning:", "err": ":x:"}.get(entry["level"], ":blue_circle:")
            log_lines.append(f"`{entry['time']}` {icon} {entry['msg']}")
        log_area.markdown("\n\n".join(log_lines))

        add_log(f"Complete - {len(leads)} leads generated", "ok")
        status.update(label=f":white_check_mark: Done - {len(leads)} leads scraped", state="complete")

st.markdown("")

# ── Results Dashboard ────────────────────────────────────────────────────────
if st.session_state.leads:
    leads = st.session_state.leads
    df = pd.DataFrame(leads)

    # ── KPI metrics row ──
    st.markdown("### :bar_chart: Performance Overview")
    st.markdown('<div class="glow-line"></div>', unsafe_allow_html=True)

    total = len(leads)
    high_ct = sum(1 for l in leads if l.get("lead_priority") == "HIGH")
    med_ct = sum(1 for l in leads if l.get("lead_priority") == "MEDIUM")
    low_ct = sum(1 for l in leads if l.get("lead_priority") == "LOW")
    with_email = sum(1 for l in leads if l.get("emails") or l.get("email"))
    with_phone = sum(1 for l in leads if l.get("phone"))

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Total Leads", total)
    k2.metric("HIGH Priority", high_ct)
    k3.metric("MEDIUM Priority", med_ct)
    k4.metric("LOW Priority", low_ct)
    k5.metric("With Email", with_email)
    k6.metric("With Phone", with_phone)

    st.markdown("")

    # ── Tabs ──
    tab_table, tab_analytics, tab_export = st.tabs([":clipboard: Lead Table", ":chart_with_upwards_trend: Analytics", ":arrow_down: Export"])

    # ── TAB: Lead Table ──
    with tab_table:
        st.markdown("### :card_file_box: Lead Database")

        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            filter_priority = st.multiselect("Filter Priority", ["HIGH", "MEDIUM", "LOW"], default=["HIGH", "MEDIUM", "LOW"])
        with fc2:
            filter_website = st.selectbox("Website Status", ["All", "Has Website", "No Website"])
        with fc3:
            search_term = st.text_input("Search", placeholder="Business name...")

        display_cols = [
            "business_name", "niche", "city", "phone", "website",
            "has_website", "rating", "reviews_count",
            "website_score", "ai_receptionist_score", "automation_score",
            "overall_lead_score", "lead_priority", "notes",
        ]
        available = [c for c in display_cols if c in df.columns]
        filtered = df[available].copy()

        if "lead_priority" in filtered.columns:
            filtered = filtered[filtered["lead_priority"].isin(filter_priority)]
        if filter_website == "Has Website" and "has_website" in filtered.columns:
            filtered = filtered[filtered["has_website"] == True]
        elif filter_website == "No Website" and "has_website" in filtered.columns:
            filtered = filtered[filtered["has_website"] == False]
        if search_term:
            filtered = filtered[filtered["business_name"].str.contains(search_term, case=False, na=False)]

        rename = {
            "business_name": "Business", "niche": "Niche", "city": "City",
            "phone": "Phone", "website": "Website", "has_website": "Has Site",
            "rating": "Rating", "reviews_count": "Reviews",
            "website_score": "Web Score", "ai_receptionist_score": "AI Recep.",
            "automation_score": "Auto Score", "overall_lead_score": "Lead Score",
            "lead_priority": "Priority", "notes": "Notes",
        }
        filtered = filtered.rename(columns={k: v for k, v in rename.items() if k in filtered.columns})

        st.dataframe(
            filtered,
            use_container_width=True,
            height=500,
            column_config={
                "Priority": st.column_config.TextColumn(width="small"),
                "Lead Score": st.column_config.ProgressColumn(min_value=0, max_value=10, format="%.1f"),
                "Web Score": st.column_config.ProgressColumn(min_value=0, max_value=10, format="%d"),
                "AI Recep.": st.column_config.ProgressColumn(min_value=0, max_value=10, format="%d"),
                "Auto Score": st.column_config.ProgressColumn(min_value=0, max_value=10, format="%d"),
                "Rating": st.column_config.NumberColumn(format="%.1f"),
                "Has Site": st.column_config.CheckboxColumn(),
            },
        )
        st.caption(f"Showing {len(filtered)} of {total} leads")

    # ── TAB: Analytics ──
    with tab_analytics:
        st.markdown("### :chart_with_upwards_trend: Lead Analytics")

        ac1, ac2 = st.columns(2)
        with ac1:
            st.markdown("**Priority Distribution**")
            pri_df = pd.DataFrame({"Priority": ["HIGH", "MEDIUM", "LOW"], "Count": [high_ct, med_ct, low_ct]})
            st.bar_chart(pri_df, x="Priority", y="Count", color="#6366f1", horizontal=False)

        with ac2:
            st.markdown("**Website Status**")
            no_web = sum(1 for l in leads if not l.get("has_website"))
            has_web = total - no_web
            web_df = pd.DataFrame({"Status": ["Has Website", "No Website"], "Count": [has_web, no_web]})
            st.bar_chart(web_df, x="Status", y="Count", color="#8b5cf6")

        st.divider()

        ac3, ac4 = st.columns(2)
        with ac3:
            st.markdown("**Top Automation Opportunities**")
            opp_counts: dict[str, int] = {}
            for lead in leads:
                for opp in lead.get("automation_opportunities", []):
                    opp_counts[opp] = opp_counts.get(opp, 0) + 1
            if opp_counts:
                opp_df = pd.DataFrame(list(opp_counts.items()), columns=["Opportunity", "Count"]).sort_values("Count", ascending=False)
                st.bar_chart(opp_df, x="Opportunity", y="Count", color="#a78bfa")
            else:
                st.info("No automation data yet")

        with ac4:
            st.markdown("**Score Distribution**")
            if "overall_lead_score" in df.columns:
                scores = df["overall_lead_score"].dropna().astype(float)
                if not scores.empty:
                    st.bar_chart(scores.value_counts().sort_index(), color="#6366f1")

        st.divider()
        st.markdown("**Key Insights**")
        ic1, ic2, ic3, ic4 = st.columns(4)
        no_chatbot = sum(1 for l in leads if not l.get("has_chatbot", True))
        no_booking = sum(1 for l in leads if not l.get("has_booking", True))
        with_owner = sum(1 for l in leads if l.get("owner_name"))
        no_web_ct = sum(1 for l in leads if not l.get("has_website"))
        ic1.metric("No Website", no_web_ct)
        ic2.metric("No Chatbot", no_chatbot)
        ic3.metric("No Booking", no_booking)
        ic4.metric("Owner Found", with_owner)

    # ── TAB: Export ──
    with tab_export:
        st.markdown("### :arrow_down: Export Leads")
        st.markdown("Download your scraped leads in multiple formats.")

        ec1, ec2, ec3 = st.columns(3)

        csv_path = st.session_state.get("csv_path")
        excel_path = st.session_state.get("excel_path")

        if csv_path and os.path.exists(csv_path):
            with open(csv_path, "rb") as f:
                ec1.download_button(
                    ":page_facing_up: Download CSV",
                    data=f.read(),
                    file_name=os.path.basename(csv_path),
                    mime="text/csv",
                    use_container_width=True,
                )

        if excel_path and os.path.exists(excel_path):
            with open(excel_path, "rb") as f:
                ec2.download_button(
                    ":bar_chart: Download Excel",
                    data=f.read(),
                    file_name=os.path.basename(excel_path),
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )

        json_str = json.dumps(leads, indent=2, default=str)
        ec3.download_button(
            ":package: Download JSON",
            data=json_str,
            file_name=f"leads_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True,
        )

        st.divider()
        st.markdown("**Full Data Preview**")
        st.dataframe(df, use_container_width=True, height=350)

else:
    # ── Empty state ──
    st.markdown("")
    st.markdown("")

    empty1, empty2, empty3 = st.columns([1, 2, 1])
    with empty2:
        st.markdown("### :mag: Ready to Generate Leads")
        st.markdown("""
        Configure your target **niches** and **location** in the sidebar,
        then hit **Launch Scraper** to begin scraping Google Maps.

        ---

        **How it works:**
        1. :earth_americas: **Search** Google Maps for businesses in your target niche & city
        2. :globe_with_meridians: **Scrape** their websites for emails, phones, tech stack & features
        3. :brain: **Analyze** website quality, automation gaps, and AI opportunities
        4. :dart: **Score** each lead by outreach potential (website need + AI receptionist + automation)
        5. :arrow_down: **Export** to CSV / Excel with color-coded priority rankings

        ---

        **Supported niches:** HVAC, Salons, Construction, Roofing, Plumbing,
        Dental Clinics, Med Spas, Real Estate, Home Services, and custom niches.
        """)
