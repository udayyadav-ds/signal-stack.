from datetime import datetime, timezone

def score_signal(
    title: str,
    snippet: str,
    category: str,
    published_at: datetime | None,
    credibility_score: float = 0.75,
    is_new_record: bool = True,
) -> dict:
    text = f"{title} {snippet}".lower()

    relevance = 0.65
    if category in ("Customers", "Competitors", "Internal"):
        relevance += 0.10
    if any(k in text for k in ["pricing", "admission", "student", "university", "ai", "launch", "policy", "churn", "objection", "risk"]):
        relevance = min(1.0, relevance + 0.15)

    impact = 0.60
    if any(k in text for k in ["regulation", "policy", "funding", "acquisition", "pricing", "lost", "complaint", "demand"]):
        impact = min(1.0, impact + 0.25)

    urgency = 0.55
    if any(k in text for k in ["deadline", "urgent", "change", "new", "update", "issue", "risk"]):
        urgency = min(1.0, urgency + 0.25)

    novelty = 0.90 if is_new_record else 0.35

    now = datetime.now(timezone.utc)
    if published_at:
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (now - published_at).total_seconds() / 86400.0)
        recency = max(0.4, round(1.0 / (1.0 + age_days / 14.0), 3))
    else:
        recency = 0.70

    weighted_total = round(
        (relevance * 0.25)
        + (impact * 0.25)
        + (urgency * 0.15)
        + (credibility_score * 0.15)
        + (recency * 0.10)
        + (novelty * 0.10),
        3,
    )

    return {
        "relevance_score": round(relevance, 3),
        "impact_score": round(impact, 3),
        "urgency_score": round(urgency, 3),
        "credibility_score": round(credibility_score, 3),
        "recency_score": recency,
        "novelty_score": novelty,
        "composite_rank": weighted_total,
    }
