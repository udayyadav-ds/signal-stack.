from datetime import datetime, timezone

EMPTY_NOTE = "No meaningful new development captured in this category for the current window."

def build_monday_brief(company_name: str, url: str, signals: list[dict], sources: list[dict]) -> dict:
    by_cat: dict[str, list[dict]] = {
        "Customers": [],
        "Competitors": [],
        "Market": [],
        "Internal": [],
    }
    for s in signals:
        by_cat.setdefault(s.get("category", "Market"), []).append(s)

    ranked_all = sorted(signals, key=lambda x: x.get("composite_rank", 0.0), reverse=True)
    top_five = ranked_all[:5]

    def fmt_signal(s: dict) -> dict:
        return {
            "title": s.get("title"),
            "evidence_snippet": s.get("evidence_snippet"),
            "source_url": s.get("source_url"),
            "published_at": s.get("published_at"),
            "is_verified": s.get("is_verified", True),
            "strategic_interpretation": s.get("strategic_interpretation") or "Requires founder review against current quarter goals.",
            "composite_rank": s.get("composite_rank", 0.0),
        }

    opportunities = []
    for idx, s in enumerate(ranked_all[:3]):
        opportunities.append({
            "title": f"Opportunity from: {s.get('title', 'Captured Signal')[:90]}",
            "evidence": s.get("evidence_snippet", ""),
            "source_url": s.get("source_url", ""),
            "impact": "Medium-High (inferred from ranked signal)",
            "next_step": "Validate positioning or outreach message with target users this week.",
            "priority": f"P{idx + 1}",
        })
    while len(opportunities) < 3:
        opportunities.append({
            "title": f"Expand verified {company_name} intelligence coverage (#{len(opportunities) + 1})",
            "evidence": "Limited signal volume collected so far; additional public sources or internal exports needed.",
            "source_url": url,
            "impact": "Baseline",
            "next_step": "Approve additional domain-specific sources or upload internal CSV/PDF notes.",
            "priority": f"P{len(opportunities) + 1}",
        })

    risks = [
        {
            "risk": f"Signal coverage & verification gap for {company_name}",
            "evidence": f"{len(signals)} total signals and {len(sources)} registered sources currently in database.",
            "impact": "Decisions based on sparse or unverified items may miss fast market shifts.",
            "urgency": "High" if len(signals) == 0 else "Medium",
        }
    ]
    for s in ranked_all[:2]:
        risks.append({
            "risk": f"Watch impact: {s.get('title', 'Signal')[:95]}",
            "evidence": s.get("evidence_snippet", ""),
            "impact": s.get("strategic_interpretation", "Monitor competitor/market reaction."),
            "urgency": "Medium",
        })

    actions = [
        {
            "action": f"Review top 5 ranked signals for {company_name} and separate verified facts from team assumptions.",
            "reason": "Prevents acting on unverified claims or noise.",
            "owner": "Founder / Strategy Lead",
            "priority": "P1",
        },
        {
            "action": "Audit active Signal Stack sources and disable any dead or low-signal feeds.",
            "reason": "Keeps weekly monitoring focused and reliable.",
            "owner": "Ops / Growth",
            "priority": "P2",
        },
    ]

    appendix = [
        {
            "source_name": s.get("title"),
            "source_url": s.get("source_url"),
            "published_at": s.get("published_at"),
            "discovery_date": datetime.now(timezone.utc).isoformat(),
            "evidence_snippet": s.get("evidence_snippet"),
            "verification_status": "Verified Source Record" if s.get("is_verified", True) else "Unverified / Limitation Logged",
        }
        for s in signals
    ]

    return {
        "company_name": company_name,
        "website": url,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "1_executive_summary": [fmt_signal(s) for s in top_five] if top_five else [EMPTY_NOTE],
        "2_customer_signals": [fmt_signal(s) for s in by_cat["Customers"]] if by_cat["Customers"] else [EMPTY_NOTE],
        "3_competitor_intelligence": [fmt_signal(s) for s in by_cat["Competitors"]] if by_cat["Competitors"] else [EMPTY_NOTE],
        "4_market_intelligence": [fmt_signal(s) for s in by_cat["Market"]] if by_cat["Market"] else [EMPTY_NOTE],
        "5_internal_business_intelligence": [fmt_signal(s) for s in by_cat["Internal"]] if by_cat["Internal"] else [EMPTY_NOTE],
        "6_opportunities_identified": opportunities,
        "7_risks_and_threats": risks,
        "8_recommended_actions_this_week": actions,
        "9_what_we_should_watch": [
            "Upcoming changes in competitor positioning, pricing, or product announcements.",
            "Recurring buyer objections or support themes in uploaded internal logs.",
            "Source health status and any blocked/dead URLs flagged during audits.",
        ],
        "10_source_appendix": appendix,
    }
