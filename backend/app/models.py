import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, Integer, Float, DateTime, Text, ForeignKey, JSON
from .database import Base

def gen_uuid() -> str:
    return str(uuid.uuid4())

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

class Company(Base):
    __tablename__ = "companies"

    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String, nullable=False)
    url = Column(String, nullable=False)
    research_facts = Column(JSON, default=list)
    research_assumptions = Column(JSON, default=list)
    profile_data = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)

class InterviewResponse(Base):
    __tablename__ = "interview_responses"

    id = Column(String, primary_key=True, default=gen_uuid)
    company_id = Column(String, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    question_number = Column(Integer, nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=True)
    is_skipped = Column(Boolean, default=False)
    follow_up_qa = Column(JSON, default=list)
    created_at = Column(DateTime, default=utcnow)

class IntelligenceSource(Base):
    __tablename__ = "intelligence_sources"

    id = Column(String, primary_key=True, default=gen_uuid)
    company_id = Column(String, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    category = Column(String, nullable=False)
    source_name = Column(String, nullable=False)
    url = Column(String, nullable=True)
    justification = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    last_crawled_at = Column(DateTime, nullable=True)
    health_status = Column(String, default="Healthy")
    created_at = Column(DateTime, default=utcnow)

class IntelligenceSignal(Base):
    __tablename__ = "intelligence_signals"

    id = Column(String, primary_key=True, default=gen_uuid)
    company_id = Column(String, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    source_id = Column(String, ForeignKey("intelligence_sources.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, nullable=False)
    content_hash = Column(String, unique=True, nullable=False)
    evidence_snippet = Column(Text, nullable=False)
    source_url = Column(String, nullable=False)
    published_at = Column(DateTime, nullable=True)
    category = Column(String, nullable=False)
    relevance_score = Column(Float, default=0.0)
    impact_score = Column(Float, default=0.0)
    urgency_score = Column(Float, default=0.0)
    credibility_score = Column(Float, default=0.0)
    strategic_interpretation = Column(Text, nullable=True)
    is_verified = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

class MondayBrief(Base):
    __tablename__ = "monday_briefs"

    id = Column(String, primary_key=True, default=gen_uuid)
    company_id = Column(String, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    brief_data = Column(JSON, nullable=False)
    generated_at = Column(DateTime, default=utcnow)

class SchedulerRun(Base):
    __tablename__ = "scheduler_runs"

    id = Column(String, primary_key=True, default=gen_uuid)
    job_type = Column(String, nullable=False)
    status = Column(String, nullable=False)
    log_details = Column(Text, nullable=True)
    executed_at = Column(DateTime, default=utcnow)
