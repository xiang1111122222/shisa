import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Table
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


# Junction table for many-to-many
paper_tags = Table(
    "paper_tags",
    Base.metadata,
    Column("paper_id", String, ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", String, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Tag(Base):
    __tablename__ = "tags"

    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String(100), unique=True, nullable=False, index=True)
    color = Column(String(20), default="#3B82F6")
    description = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
