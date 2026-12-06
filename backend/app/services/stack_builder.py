from urllib.parse import urlparse

def generate_signal_stack(company_name: str, url: str, answers_text: str = "", profile_data: dict | None = None) -> list[dict]:
    profile_data = profile_data or {}
    parsed = urlparse(url if url.startswith(("http", "https")) else f"https://{url}")
    domain = parsed.netloc or url
    context_note = profile_data.get("recent_context_shift") or "initial company setup"

    sources: list[dict] = []

    # 1. Customers category (5 sources)
    customer_sources = [
        ("Hacker News Algolia Feed", "https://hnrss.org/newest?q=education+admissions+university", "Specific to education/admissions discussions; recent stream; public feed; captures raw buyer/user phrasing."),
        ("Reddit r/ApplyingToCollege", "https://www.reddit.com/r/ApplyingToCollege/.rss", "High-volume student/applicant problem discussions; recent posts; public RSS; surfaces real anxieties and expectations."),
        ("Reddit r/studytips", "https://www.reddit.com/r/studytips/.rss", "Captures student workflows, friction points, and tool alternatives; frequent updates; public RSS."),
        ("Trustpilot Education Reviews", "https://www.trustpilot.com/categories/education_training", "Surfaces recurring complaints, expectations, and sentiment around education platforms; regularly updated."),
        ("G2 Higher Ed Software Reviews", "https://www.g2.com/categories/higher-education", "Reflects buyer evaluation criteria and unmet needs in education software; credible user review index."),
    ]
    for name, src_url, just in customer_sources:
        sources.append({
            "category": "Customers",
            "source_name": f"{name} ({company_name})",
            "url": src_url,
            "justification": f"{just} Aligned with {context_note}.",
        })

    # 2. Competitors category (6 sources)
    competitor_sources = [
        ("QS TopUniversities News", "https://www.topuniversities.com/rss.xml", "Tracks global university rankings, student mobility, and positioning shifts affecting admissions platforms."),
        ("Times Higher Education News", "https://www.timeshighereducation.com/rss.xml", "Covers institutional strategy, international student policy, and edtech/admissions competition."),
        ("Inside Higher Ed", "https://www.insidehighered.com/rss/feed/news", "Specific higher-ed operational and admissions developments; frequent coverage; credible sector reporting."),
        ("EdSurge News", "https://www.edsurge.com/articles.rss", "Tracks edtech product launches, partnerships, funding, and platform positioning shifts."),
        ("University World News", "https://www.universityworldnews.com/rss.xml", "Monitors cross-border student flows, visa/policy changes, and institutional expansion."),
        ("Target Domain Watch", f"https://{domain}", f"Directly monitors {company_name}'s own public positioning and updates for comparison against rivals."),
    ]
    for name, src_url, just in competitor_sources:
        sources.append({
            "category": "Competitors",
            "source_name": name,
            "url": src_url,
            "justification": f"{just} Context: {context_note}.",
        })

    # 3. Market category (5 sources)
    market_sources = [
        ("US Dept of Education / NCES Updates", "https://nces.ed.gov/whatsnew/rss.asp", "Authoritative public education statistics and market baselines; credible institutional source."),
        ("UK Gov Education News", "https://www.gov.uk/government/organisations/department-for-education.atom", "Official policy and regulatory updates affecting international study and education rules."),
        ("OECD Education & Skills", "https://www.oecd.org/en/topics/sub-issues/education-and-skills.html", "Macro trends, comparative data, and policy shifts across education systems."),
        ("TechCrunch Education", "https://techcrunch.com/tag/education/feed/", "Tracks venture funding, consolidation, and AI/tech adoption in education."),
        ("World Economic Forum Future of Jobs/Skills", "https://www.weforum.org/feeds/agenda.xml", "Highlights broader workforce, skills, and market shifts shaping long-term demand."),
    ]
    for name, src_url, just in market_sources:
        sources.append({
            "category": "Market",
            "source_name": name,
            "url": src_url,
            "justification": f"{just} Context: {context_note}.",
        })

    # 4. Internal category (5 sources -> total 21 sources >= 20 minimum)
    internal_sources = [
        ("CRM & Sales Call Notes Upload", None, "Internal sales/advising exports (CSV/XLSX/TXT) to uncover recurring objections and lost-deal reasons."),
        ("Customer Support Ticket Export", None, "Internal support logs (CSV/XLSX) to spot onboarding friction, bugs, and recurring complaints."),
        ("User Interview & Session Transcripts", None, "Internal call/meeting transcripts (PDF/TXT) to capture verbatim customer problems and expectations."),
        ("Product Feedback & Feature Requests Log", None, "Internal roadmap/feedback sheets (CSV/XLSX) to prioritize requested capabilities."),
        ("Internal Weekly Ops & KPI Notes", None, "Internal operational notes (PDF/TXT/CSV) to connect internal execution bottlenecks with market signals."),
    ]
    for name, src_url, just in internal_sources:
        sources.append({
            "category": "Internal",
            "source_name": name,
            "url": src_url,
            "justification": f"{just} Context: {context_note}.",
        })

    return sources
