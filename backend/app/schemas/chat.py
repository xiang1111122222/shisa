from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class ChatRequest(BaseModel):
    paper_id: Optional[str] = None
    message: str = ""
    page: Optional[int] = None
    selected_text: Optional[str] = None
    session_id: str = "default"


class MultiPaperChatRequest(BaseModel):
    paper_ids: list[str] = []
    message: str = ""
    session_id: str = "default"


class CitationItem(BaseModel):
    paper_id: str = ""
    paper_title: str = ""
    text: str = ""
    page: int = 0


class ChatResponse(BaseModel):
    id: str
    role: str
    content: str
    citations: list[CitationItem] = []
    created_at: Optional[datetime] = None


class SummaryRequest(BaseModel):
    paper_id: str
    page: Optional[int] = None
    section: Optional[str] = None
    selected_text: Optional[str] = None


class TranslateRequest(BaseModel):
    paper_id: str
    text: str
    target_lang: str = "zh"


class SummaryResponse(BaseModel):
    summary: str
    key_points: list[str] = []
    evidence: list[CitationItem] = []


class TranslateResponse(BaseModel):
    translation: str
    original: str
    terms: list[dict] = []  # [{original, translated}]


class ChatHistoryResponse(BaseModel):
    messages: list[ChatResponse]
    total: int
