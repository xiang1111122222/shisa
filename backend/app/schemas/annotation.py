from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class AnnotationCreate(BaseModel):
    paper_id: str
    type: str = "highlight"
    page: int = 0
    rect_json: Optional[str] = None
    content: str = ""
    color: str = "yellow"
    tags: list[str] = []


class AnnotationUpdate(BaseModel):
    type: Optional[str] = None
    page: Optional[int] = None
    rect_json: Optional[str] = None
    content: Optional[str] = None
    color: Optional[str] = None
    tags: Optional[list[str]] = None


class AnnotationResponse(BaseModel):
    id: str
    paper_id: str
    type: str
    page: int
    rect_json: Optional[str] = None
    content: str
    color: str
    tags: list
    created_at: Optional[datetime] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnnotationsListResponse(BaseModel):
    annotations: list[AnnotationResponse]
    total: int
