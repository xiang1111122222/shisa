from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class TagCreate(BaseModel):
    name: str
    color: str = "#3B82F6"
    description: str = ""


class TagUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    description: Optional[str] = None


class TagResponse(BaseModel):
    id: str
    name: str
    color: str
    description: str
    paper_count: int = 0
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class PaperTagAssign(BaseModel):
    paper_id: str
    tag_ids: list[str]


class SearchRequest(BaseModel):
    q: str = ""
    type: str = "all"  # all, title, content, annotations


class SearchResult(BaseModel):
    paper_id: str
    paper_title: str
    content: str
    field: str  # title, content, annotation
    page: Optional[int] = None
    score: float = 0.0


class SearchResponse(BaseModel):
    results: list[SearchResult]
    total: int
    query: str


class ReadingStateResponse(BaseModel):
    paper_id: str
    current_page: int
    total_pages: int
    scroll_position: float
    zoom_level: float
    last_read_at: Optional[str] = None
    total_read_seconds: int
    is_completed: bool

    model_config = {"from_attributes": True}


class ReadingStateUpdate(BaseModel):
    current_page: Optional[int] = None
    total_pages: Optional[int] = None
    scroll_position: Optional[float] = None
    zoom_level: Optional[float] = None
    is_completed: Optional[bool] = None


class CitationResponse(BaseModel):
    paper_id: str
    title: str
    gb7714: str = ""
    apa: str = ""
    mla: str = ""
    ieee: str = ""


class MatrixRequest(BaseModel):
    paper_ids: list[str] = []


class MatrixResponse(BaseModel):
    columns: list[str]
    rows: list[dict]
    conclusion: str = ""


class CrossAnalysisRequest(BaseModel):
    paper_ids: list[str] = []


class CrossAnalysisResponse(BaseModel):
    connections: list[dict]
    conflicts: list[dict]
    summary: str


class AssistRequest(BaseModel):
    paper_ids: list[str] = []
    query: str = ""
    session_id: str = "default"
