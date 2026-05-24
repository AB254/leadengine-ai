WEBSITE_ANALYSIS_PROMPT = """Analyze this business website content and provide a structured assessment.

Business: {business_name}
Niche: {niche}
Website Text Content:
{content}

Provide your analysis as JSON with these fields:
{{
    "website_quality": 1-10 score,
    "mobile_responsive_likely": true/false,
    "design_quality": "poor/average/good/excellent",
    "has_clear_cta": true/false,
    "has_trust_signals": true/false (testimonials, certifications, badges),
    "seo_basics": "poor/average/good" (based on content structure),
    "automation_opportunities": ["list of automation opportunities"],
    "services_offered": ["list of services"],
    "pain_points": ["potential business pain points"],
    "summary": "2-3 sentence summary of the website quality"
}}
"""

OWNER_EXTRACTION_PROMPT = """Extract any owner/founder/decision-maker information from this text.

Business: {business_name}
Text Content:
{content}

Owner hints found:
{owner_hints}

Return JSON:
{{
    "owner_name": "name if found, else empty string",
    "owner_title": "title if found (Owner/Founder/CEO/etc), else empty string",
    "confidence": "high/medium/low",
    "source": "where this was found"
}}
"""

LEAD_SCORING_PROMPT = """Score this business lead for outreach selling web development, AI receptionist, and automation services.

Business: {business_name}
Niche: {niche}
Has Website: {has_website}
Website Score: {website_score}
Technologies: {technologies}
Features: {features}
Review Pain Points: {pain_points}
Reviews Count: {reviews_count}
Rating: {rating}

Return JSON:
{{
    "website_need_score": 1-10 (higher = needs website services more),
    "ai_receptionist_score": 1-10 (higher = would benefit from AI receptionist),
    "automation_score": 1-10 (higher = needs automation),
    "overall_lead_score": 1-10,
    "priority": "HIGH/MEDIUM/LOW",
    "reasoning": "brief explanation",
    "suggested_pitch": "one sentence pitch angle"
}}
"""
