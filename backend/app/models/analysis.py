import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, DateTime, ForeignKey, JSON, UniqueConstraint
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class AIAnalysis(Base):
    __tablename__ = "ai_analyses"

    id = Column(String, primary_key=True, default=generate_uuid)
    paper_id = Column(String, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(30), nullable=False)  # one_summary, background, theory, methods, findings
    content = Column(JSON, default=dict)  # structured analysis content
    evidence = Column(JSON, default=list)  # [{text, page, chunk_index}]
    model = Column(String(100), default="")
    insufficient = Column(Integer, default=0)  # 1 if paper lacks info
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("paper_id", "type", name="uq_analysis_type"),
    )
