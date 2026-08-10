import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, DateTime, ForeignKey, JSON
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class Annotation(Base):
    __tablename__ = "annotations"

    id = Column(String, primary_key=True, default=generate_uuid)
    paper_id = Column(String, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(20), default="highlight")  # highlight, note, bookmark
    page = Column(Integer, default=0)
    rect_json = Column(Text, nullable=True)  # JSON of selection rectangle on page
    content = Column(Text, default="")  # highlighted text or note content
    color = Column(String(20), default="yellow")
    tags = Column(JSON, default=list)  # list of tag names for this annotation
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
