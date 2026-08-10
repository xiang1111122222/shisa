import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, DateTime, ForeignKey
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class PaperChunk(Base):
    __tablename__ = "paper_chunks"

    id = Column(String, primary_key=True, default=generate_uuid)
    paper_id = Column(String, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, default=0)
    page_start = Column(Integer, default=0)
    page_end = Column(Integer, default=0)
    section = Column(String(200), default="")
    content = Column(Text, default="")
    embedding = Column(Text, nullable=True)  # JSON string of embedding vector, nullable
    created_at = Column(DateTime, default=datetime.utcnow)
