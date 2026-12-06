def build_ten_questions(company_name: str, url: str, research: dict, profile_data: dict | None = None) -> list[dict]:
    profile_data = profile_data or {}
    facts = [f.get("claim", "") for f in research.get("verified_facts", []) if f.get("claim")]
    context_hint = facts[0] if facts else f"{company_name} ({url})"
    focus_shift = profile_data.get("recent_context_shift")

    base_questions = [
        f"Based on public context ({context_hint}), what are {company_name}'s primary business lines and how does each generate revenue?",
        f"Which customer segment delivers the highest lifetime value or strategic fit for {company_name} right now?",
        f"What specific problems or bottlenecks push your target customers to look for a solution like {company_name}?",
        f"Why do customers pick {company_name} over existing alternatives, workarounds, or doing nothing?",
        f"Who are the 5-10 closest direct competitors or substitute solutions {company_name} competes against most often?",
        f"What regulatory, industry, pricing, or technology shifts in {company_name}'s market matter most this year?",
        f"What external event or market change would pose the biggest risk or opportunity to {company_name} over the next 6-12 months?",
        f"What are {company_name}'s top 2-3 growth priorities for the next 6-12 months?",
        f"What internal data (support tickets, sales calls, CRM notes, exports) currently holds insights you aren't tracking systematically?",
        f"Which recurring decisions should this Monday Morning Brief help you make faster or with higher confidence?",
    ]

    if focus_shift:
        base_questions[7] = f"Given your updated context ('{focus_shift}'), how have {company_name}'s top 6-12 month priorities changed?"

    return [{"question_number": i + 1, "question": q} for i, q in enumerate(base_questions)]

def build_follow_up(question: str, answer: str) -> str | None:
    cleaned = (answer or "").strip()
    if not cleaned or len(cleaned) < 25:
        return f"Could you share a concrete example or metric on that point ({question[:80]}...) to ground the intelligence profile?"
    return None
