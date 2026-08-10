import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, DateTime, ForeignKey, JSON
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String, primary_key=True, default=generate_uuid)
    paper_id = Column(String, ForeignKey("papers.id", ondelete="SET NULL"), nullable=True, index=True)
    session_id = Column(String(100), default="default", index=True)
    role = Column(String(20), default="user")  # user, assistant, system
    content = Column(Text, default="")
    citations = Column(JSON, default=list)  # [{paper_id, text, page}]
    extra_meta = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
