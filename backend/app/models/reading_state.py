import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Boolean, ForeignKey, Date
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class ReadingState(Base):
    __tablename__ = "reading_states"

    id = Column(String, primary_key=True, default=generate_uuid)
    paper_id = Column(String, ForeignKey("papers.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    current_page = Column(Integer, default=1)
    total_pages = Column(Integer, default=0)
    scroll_position = Column(Float, default=0.0)
    zoom_level = Column(Float, default=1.0)
    last_read_at = Column(DateTime, default=datetime.utcnow)
    total_read_seconds = Column(Integer, default=0)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReadingRecord(Base):
    __tablename__ = "reading_records"

    id = Column(String, primary_key=True, default=generate_uuid)
    paper_id = Column(String, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    date = Column(Date, default=datetime.utcnow().date)
    duration_seconds = Column(Integer, default=0)
    pages_read = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
