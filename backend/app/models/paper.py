import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, DateTime, JSON
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class Paper(Base):
    __tablename__ = "papers"

    id = Column(String, primary_key=True, default=generate_uuid)
    title = Column(String(500), default="")
    authors = Column(JSON, default=list)  # list of {name, affiliation}
    abstract = Column(Text, default="")
    year = Column(Integer, nullable=True)
    journal = Column(String(300), default="")
    doi = Column(String(200), default="", index=True)
    keywords = Column(JSON, default=list)
    file_path = Column(String(500), default="")
    file_name = Column(String(300), default="")
    file_size = Column(Integer, default=0)
    page_count = Column(Integer, default=0)
    language = Column(String(10), default="en")
    extra_meta = Column(JSON, default=dict)  # extra metadata like volume, issue, pages
    parsed = Column(Integer, default=0)  # 0=not parsed, 1=parsing, 2=parsed, -1=error
    parse_error = Column(String(500), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
