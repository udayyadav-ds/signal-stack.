import hashlib
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from .database import engine, Base, get_db
from . import models
from .models import (
    Company,
    InterviewResponse,
    IntelligenceSource,
    IntelligenceSignal,
    MondayBrief,
    SchedulerRun,
)
from .services.research import run_initial_research
from .services.interview import build_ten_questions, build_follow_up
from .services.stack_builder import generate_signal_stack
from .services.internal_parser import parse_internal_file
from .services.ranker import score_signal
from .services.scheduler import run_weekly_brief_job, run_monthly_audit_job

scheduler = AsyncIOScheduler()

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    if not scheduler.running:
        scheduler.add_job(run_weekly_brief_job, "cron", day_of_week="mon", hour=8, minute=0, id="weekly_brief", replace_existing=True)
        scheduler.add_job(run_monthly_audit_job, "cron", day=1, hour=9, minute=0, id="monthly_audit", replace_existing=True)
        scheduler.start()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)

app = FastAPI(title="Signal Stack API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class CompanyCreateIn(BaseModel):
    name: str
    url: str

class ProfileUpdateIn(BaseModel):
    profile_data: dict
    reassess_sources: bool = True

class InterviewAnswerIn(BaseModel):
    answer: str | None = None
    is_skipped: bool = False

class SourceCreateIn(BaseModel):
    category: str
    source_name: str
    url: str | None = None
    justification: str
    is_active: bool = True

@app.get("/")
async def root():
    return {"service": "Signal Stack API", "status": "running", "docs": "/docs"}

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/companies")
async def create_company(payload: CompanyCreateIn, db: AsyncSession = Depends(get_db)):
    research = await run_initial_research(payload.name.strip(), payload.url.strip())
    comp = Company(
        name=research["company_name"],
        url=research["url"],
        research_facts=research["verified_facts"],
        research_assumptions=research["assumptions"],
        profile_data={"fetch_status": research["fetch_status"], "summary": research["page_summary"]},
    )
    db.add(comp)
    await db.flush()

    questions = build_ten_questions(comp.name, comp.url, research, comp.profile_data)
    for q in questions:
        db.add(InterviewResponse(
            company_id=comp.id,
            question_number=q["question_number"],
            question=q["question"],
        ))

    sources = generate_signal_stack(comp.name, comp.url, "", comp.profile_data)
    for s in sources:
        db.add(IntelligenceSource(
            company_id=comp.id,
            category=s["category"],
            source_name=s["source_name"],
            url=s["url"],
            justification=s["justification"],
            is_active=True,
        ))

    await db.commit()
    await db.refresh(comp)
    return {
        "company_id": comp.id,
        "name": comp.name,
        "url": comp.url,
        "research_facts": comp.research_facts,
        "research_assumptions": comp.research_assumptions,
        "profile_data": comp.profile_data,
        "questions_created": len(questions),
        "sources_created": len(sources),
    }

@app.get("/companies")
async def list_companies(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Company))).scalars().all()
    return [
        {"id": c.id, "name": c.name, "url": c.url, "profile_data": c.profile_data, "created_at": c.created_at.isoformat()}
        for c in rows
    ]

@app.get("/companies/{company_id}")
async def get_company(company_id: str, db: AsyncSession = Depends(get_db)):
    comp = (await db.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")
    return {
        "id": comp.id,
        "name": comp.name,
        "url": comp.url,
        "research_facts": comp.research_facts,
        "research_assumptions": comp.research_assumptions,
        "profile_data": comp.profile_data,
    }

@app.patch("/companies/{company_id}/profile")
async def update_profile(company_id: str, payload: ProfileUpdateIn, db: AsyncSession = Depends(get_db)):
    comp = (await db.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")
    merged = {**(comp.profile_data or {}), **(payload.profile_data or {})}
    comp.profile_data = merged

    added_sources = 0
    if payload.reassess_sources:
        existing_sources = (await db.execute(
            select(IntelligenceSource).where(IntelligenceSource.company_id == comp.id)
        )).scalars().all()
        existing_names = {s.source_name for s in existing_sources}
        shift_note = merged.get("recent_context_shift", "updated profile")
        for s in existing_sources:
            if s.is_active:
                s.justification = f"{s.justification} | Reassessed after context update: {shift_note}"

        new_candidates = generate_signal_stack(comp.name, comp.url, str(merged), merged)
        for cand in new_candidates:
            tag_name = f"{cand['source_name']} [Updated Context]"
            if tag_name not in existing_names and len(existing_sources) + added_sources < 25:
                db.add(IntelligenceSource(
                    company_id=comp.id,
                    category=cand["category"],
                    source_name=tag_name,
                    url=cand["url"],
                    justification=f"Recommended after context update ('{shift_note}'): {cand['justification']}",
                    is_active=True,
                ))
                added_sources += 1

    await db.commit()
    return {"company_id": comp.id, "profile_data": comp.profile_data, "reassessed_added_sources": added_sources}

@app.get("/companies/{company_id}/interview")
async def get_interview(company_id: str, db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(
        select(InterviewResponse)
        .where(InterviewResponse.company_id == company_id)
        .order_by(InterviewResponse.question_number)
    )).scalars().all()
    return [
        {
            "id": r.id,
            "question_number": r.question_number,
            "question": r.question,
            "answer": r.answer,
            "is_skipped": r.is_skipped,
            "follow_up_qa": r.follow_up_qa,
        }
        for r in rows
    ]

@app.post("/companies/{company_id}/interview/{question_number}/answer")
async def submit_interview_answer(company_id: str, question_number: int, payload: InterviewAnswerIn, db: AsyncSession = Depends(get_db)):
    row = (await db.execute(
        select(InterviewResponse).where(
            InterviewResponse.company_id == company_id,
            InterviewResponse.question_number == question_number,
        )
    )).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Question not found")

    row.answer = None if payload.is_skipped else (payload.answer or "")
    row.is_skipped = payload.is_skipped

    follow_up = None if payload.is_skipped else build_follow_up(row.question, row.answer or "")
    if follow_up:
        fups = list(row.follow_up_qa or [])
        fups.append({"follow_up_question": follow_up, "follow_up_answer": None})
        row.follow_up_qa = fups

    comp = (await db.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
    if comp and not payload.is_skipped and row.answer:
        prof = dict(comp.profile_data or {})
        answers_map = dict(prof.get("interview_answers") or {})
        answers_map[f"q{question_number}"] = {"question": row.question, "answer": row.answer}
        prof["interview_answers"] = answers_map
        comp.profile_data = prof

    await db.commit()
    return {
        "question_number": row.question_number,
        "answer": row.answer,
        "is_skipped": row.is_skipped,
        "suggested_follow_up": follow_up,
    }

@app.get("/companies/{company_id}/sources")
async def list_sources(company_id: str, db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(
        select(IntelligenceSource).where(IntelligenceSource.company_id == company_id)
    )).scalars().all()
    return [
        {
            "id": s.id,
            "category": s.category,
            "source_name": s.source_name,
            "url": s.url,
            "justification": s.justification,
            "is_active": s.is_active,
            "last_crawled_at": s.last_crawled_at.isoformat() if s.last_crawled_at else None,
            "health_status": s.health_status,
        }
        for s in rows
    ]

@app.post("/companies/{company_id}/sources")
async def add_source(company_id: str, payload: SourceCreateIn, db: AsyncSession = Depends(get_db)):
    src = IntelligenceSource(
        company_id=company_id,
        category=payload.category,
        source_name=payload.source_name,
        url=payload.url,
        justification=payload.justification,
        is_active=payload.is_active,
    )
    db.add(src)
    await db.commit()
    await db.refresh(src)
    return {"id": src.id, "source_name": src.source_name, "category": src.category}

@app.delete("/companies/{company_id}/sources/{source_id}")
async def delete_source(company_id: str, source_id: str, db: AsyncSession = Depends(get_db)):
    src = (await db.execute(
        select(IntelligenceSource).where(IntelligenceSource.id == source_id, IntelligenceSource.company_id == company_id)
    )).scalar_one_or_none()
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    await db.delete(src)
    await db.commit()
    return {"deleted": source_id}

@app.post("/companies/{company_id}/internal-upload")
async def upload_internal_file(company_id: str, file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    comp = (await db.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    internal_src = (await db.execute(
        select(IntelligenceSource).where(IntelligenceSource.company_id == company_id, IntelligenceSource.category == "Internal")
    )).scalars().first()
    if not internal_src:
        internal_src = IntelligenceSource(
            company_id=company_id,
            category="Internal",
            source_name="Internal Uploads",
            url=None,
            justification="Uploaded internal files for objection, churn, and request analysis.",
        )
        db.add(internal_src)
        await db.flush()

    raw_bytes = await file.read()
    chunks = parse_internal_file(file.filename or "upload.txt", raw_bytes)
    inserted = 0
    for c in chunks:
        h = hashlib.sha256(f"{company_id}|{file.filename}|{c['title']}|{c['evidence_snippet']}".encode("utf-8")).hexdigest()
        exists = (await db.execute(select(IntelligenceSignal).where(IntelligenceSignal.content_hash == h))).scalar_one_or_none()
        if not exists:
            scores = score_signal(c["title"], c["evidence_snippet"], "Internal", None, credibility_score=0.85, is_new_record=True)
            db.add(IntelligenceSignal(
                company_id=company_id,
                source_id=internal_src.id,
                title=c["title"],
                content_hash=h,
                evidence_snippet=c["evidence_snippet"],
                source_url=c["source_url"],
                category="Internal",
                relevance_score=scores["relevance_score"],
                impact_score=scores["impact_score"],
                urgency_score=scores["urgency_score"],
                credibility_score=scores["credibility_score"],
                strategic_interpretation="Internal first-party record; cross-check against customer and competitor signals.",
                is_verified=c["is_verified"],
            ))
            inserted += 1

    await db.commit()
    return {"filename": file.filename, "signals_added": inserted}

@app.get("/companies/{company_id}/signals")
async def list_signals(company_id: str, category: str | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(IntelligenceSignal).where(IntelligenceSignal.company_id == company_id)
    if category:
        stmt = stmt.where(IntelligenceSignal.category == category)
    rows = (await db.execute(stmt)).scalars().all()
    items = []
    for s in rows:
        composite = round(
            (s.relevance_score * 0.25)
            + (s.impact_score * 0.25)
            + (s.urgency_score * 0.15)
            + (s.credibility_score * 0.15)
            + 0.15,
            3,
        )
        items.append({
            "id": s.id,
            "title": s.title,
            "category": s.category,
            "evidence_snippet": s.evidence_snippet,
            "source_url": s.source_url,
            "is_verified": s.is_verified,
            "strategic_interpretation": s.strategic_interpretation,
            "relevance_score": s.relevance_score,
            "impact_score": s.impact_score,
            "urgency_score": s.urgency_score,
            "credibility_score": s.credibility_score,
            "composite_rank": composite,
            "created_at": s.created_at.isoformat(),
        })
    items.sort(key=lambda x: x["composite_rank"], reverse=True)
    return items

@app.post("/companies/{company_id}/run-brief")
async def trigger_brief(company_id: str):
    return await run_weekly_brief_job(company_id=company_id)

@app.get("/companies/{company_id}/briefs")
async def list_briefs(company_id: str, db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(
        select(MondayBrief).where(MondayBrief.company_id == company_id).order_by(MondayBrief.generated_at.desc())
    )).scalars().all()
    return [{"id": b.id, "generated_at": b.generated_at.isoformat(), "brief_data": b.brief_data} for b in rows]

@app.post("/jobs/monthly-audit")
async def trigger_audit(company_id: str | None = None):
    return await run_monthly_audit_job(company_id=company_id)

@app.get("/jobs/runs")
async def list_job_runs(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(SchedulerRun).order_by(SchedulerRun.executed_at.desc()))).scalars().all()
    return [
        {"id": r.id, "job_type": r.job_type, "status": r.status, "log_details": r.log_details, "executed_at": r.executed_at.isoformat()}
        for r in rows
    ]
