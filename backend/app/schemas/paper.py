from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class PaperCreate(BaseModel):
    pass  # File upload handled via multipart


class PaperUpdate(BaseModel):
    title: Optional[str] = None
    authors: Optional[list[dict]] = None
    abstract: Optional[str] = None
    year: Optional[int] = None
    journal: Optional[str] = None
    doi: Optional[str] = None
    keywords: Optional[list[str]] = None
    language: Optional[str] = None


class PaperResponse(BaseModel):
    id: str
    title: str
    authors: list
    abstract: str
    year: Optional[int] = None
    journal: str
    doi: str
    keywords: list
    file_name: str
    file_size: int
    page_count: int
    language: str
    parsed: int
    created_at: Optional[datetime] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaperListItem(BaseModel):
    id: str
    title: str
    authors: list
    year: Optional[int] = None
    journal: str
    doi: str
    file_name: str
    page_count: int
    parsed: int
    tags: list[dict] = []
    reading_progress: Optional[dict] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class PaperListResponse(BaseModel):
    papers: list[PaperListItem]
    total: int
    page: int
    page_size: int


class UploadResponse(BaseModel):
    id: str
    file_name: str
    message: str
    parsed: int
