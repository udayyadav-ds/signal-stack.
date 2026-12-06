from datetime import datetime, timezone
from sqlalchemy import select
from ..database import AsyncSessionLocal
from ..models import Company, IntelligenceSource, IntelligenceSignal, MondayBrief, SchedulerRun
from .crawler import crawl_source_url
from .ranker import score_signal
from .brief_gen import build_monday_brief

async def run_weekly_brief_job(company_id: str | None = None) -> dict:
    async with AsyncSessionLocal() as db:
        try:
            stmt = select(Company)
            if company_id:
                stmt = stmt.where(Company.id == company_id)
            companies = (await db.execute(stmt)).scalars().all()

            created_briefs = []
            for comp in companies:
                src_rows = (await db.execute(
                    select(IntelligenceSource).where(
                        IntelligenceSource.company_id == comp.id,
                        IntelligenceSource.is_active == True,  # noqa: E712
                    )
                )).scalars().all()

                for src in src_rows:
                    src.last_crawled_at = datetime.now(timezone.utc)
                    if src.url:
                        res = await crawl_source_url(comp.id, src.id, src.category, src.source_name, src.url)
                        src.health_status = res["health_status"]
                        for rec in res["records"]:
                            existing = (await db.execute(
                                select(IntelligenceSignal).where(IntelligenceSignal.content_hash == rec["content_hash"])
                            )).scalar_one_or_none()
                            scores = score_signal(
                                rec["title"],
                                rec["evidence_snippet"],
                                rec["category"],
                                rec.get("published_at"),
                                is_new_record=existing is None,
                            )
                            if not existing:
                                sig = IntelligenceSignal(
                                    company_id=comp.id,
                                    source_id=src.id,
                                    title=rec["title"],
                                    content_hash=rec["content_hash"],
                                    evidence_snippet=rec["evidence_snippet"],
                                    source_url=rec["source_url"],
                                    published_at=rec.get("published_at"),
                                    category=rec["category"],
                                    relevance_score=scores["relevance_score"],
                                    impact_score=scores["impact_score"],
                                    urgency_score=scores["urgency_score"],
                                    credibility_score=scores["credibility_score"],
                                    strategic_interpretation=f"Composite rank {scores['composite_rank']}: monitor relevance to {comp.name}.",
                                    is_verified=rec.get("is_verified", True),
                                )
                                db.add(sig)

                await db.flush()
                all_sigs = (await db.execute(
                    select(IntelligenceSignal).where(IntelligenceSignal.company_id == comp.id)
                )).scalars().all()

                sig_dicts = [
                    {
                        "title": s.title,
                        "evidence_snippet": s.evidence_snippet,
                        "source_url": s.source_url,
                        "published_at": s.published_at.isoformat() if s.published_at else None,
                        "category": s.category,
                        "is_verified": s.is_verified,
                        "strategic_interpretation": s.strategic_interpretation,
                        "composite_rank": round(
                            (s.relevance_score * 0.25)
                            + (s.impact_score * 0.25)
                            + (s.urgency_score * 0.15)
                            + (s.credibility_score * 0.15)
                            + 0.15,
                            3,
                        ),
                    }
                    for s in all_sigs
                ]
                src_dicts = [{"source_name": s.source_name, "url": s.url, "category": s.category} for s in src_rows]
                brief_payload = build_monday_brief(comp.name, comp.url, sig_dicts, src_dicts)
                brief = MondayBrief(company_id=comp.id, brief_data=brief_payload)
                db.add(brief)
                await db.flush()
                created_briefs.append({"brief_id": brief.id, "company_id": comp.id, "company_name": comp.name})

            run_log = SchedulerRun(
                job_type="Weekly_Brief",
                status="Success",
                log_details=f"Generated {len(created_briefs)} brief(s).",
            )
            db.add(run_log)
            await db.commit()
            return {"status": "Success", "briefs": created_briefs}
        except Exception as exc:
            await db.rollback()
            async with AsyncSessionLocal() as err_db:
                err_db.add(SchedulerRun(
                    job_type="Weekly_Brief",
                    status="Failed",
                    log_details=f"{type(exc).__name__}: {exc}",
                ))
                await err_db.commit()
            return {"status": "Failed", "error": str(exc)}

async def run_monthly_audit_job(company_id: str | None = None) -> dict:
    async with AsyncSessionLocal() as db:
        try:
            stmt = select(IntelligenceSource)
            if company_id:
                stmt = stmt.where(IntelligenceSource.company_id == company_id)
            sources = (await db.execute(stmt)).scalars().all()

            audit_items = []
            seen_urls: dict[str, str] = {}
            for src in sources:
                status_note = "Healthy"
                recommendation = "Keep active"
                if src.url:
                    if src.url in seen_urls:
                        status_note = "Duplicate URL"
                        recommendation = f"Consider disabling duplicate of source {seen_urls[src.url]}"
                    else:
                        seen_urls[src.url] = src.id
                    res = await crawl_source_url(src.company_id, src.id, src.category, src.source_name, src.url)
                    src.last_crawled_at = datetime.now(timezone.utc)
                    src.health_status = res["health_status"]
                    if not res["ok"]:
                        status_note = res["health_status"]
                        recommendation = "Review or replace unreachable/blocked source"
                else:
                    status_note = "Internal Upload Channel"
                    recommendation = "Verify periodic CSV/XLSX/PDF/TXT uploads"

                audit_items.append({
                    "source_id": src.id,
                    "source_name": src.source_name,
                    "category": src.category,
                    "url": src.url,
                    "audit_status": status_note,
                    "recommendation": recommendation,
                })

            run_log = SchedulerRun(
                job_type="Monthly_Audit",
                status="Success",
                log_details=f"Audited {len(audit_items)} source(s).",
            )
            db.add(run_log)
            await db.commit()
            return {"status": "Success", "audited_count": len(audit_items), "items": audit_items}
        except Exception as exc:
            await db.rollback()
            async with AsyncSessionLocal() as err_db:
                err_db.add(SchedulerRun(
                    job_type="Monthly_Audit",
                    status="Failed",
                    log_details=f"{type(exc).__name__}: {exc}",
                ))
                await err_db.commit()
            return {"status": "Failed", "error": str(exc)}


