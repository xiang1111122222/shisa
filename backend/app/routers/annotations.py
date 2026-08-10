"""
Annotation routes: CRUD for highlights, notes, bookmarks.
"""
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from app.database import get_db
from app.models.annotation import Annotation
from app.schemas.annotation import (
    AnnotationCreate, AnnotationUpdate, AnnotationResponse, AnnotationsListResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/annotations", tags=["Annotations"])


@router.post("", response_model=AnnotationResponse)
async def create_annotation(data: AnnotationCreate, db: AsyncSession = Depends(get_db)):
    annotation = Annotation(**data.model_dump())
    db.add(annotation)
    await db.commit()
    await db.refresh(annotation)
    return annotation


@router.get("", response_model=AnnotationsListResponse)
async def list_annotations(
    paper_id: str = Query(""),
    type: str = Query("", pattern="^(highlight|note|bookmark|)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    query = select(Annotation)
    if paper_id:
        query = query.where(Annotation.paper_id == paper_id)
    if type:
        query = query.where(Annotation.type == type)
    
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0
    
    query = query.order_by(desc(Annotation.created_at))
    query = query.offset((page - 1) * page_size).limit(page_size)
    
    result = await db.execute(query)
    annotations = result.scalars().all()
    
    return AnnotationsListResponse(
        annotations=[AnnotationResponse.model_validate(a) for a in annotations],
        total=total,
    )


@router.get("/{annotation_id}", response_model=AnnotationResponse)
async def get_annotation(annotation_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Annotation).where(Annotation.id == annotation_id))
    annotation = result.scalar_one_or_none()
    if not annotation:
        raise HTTPException(status_code=404, detail="Annotation not found")
    return annotation


@router.patch("/{annotation_id}", response_model=AnnotationResponse)
async def update_annotation(
    annotation_id: str, data: AnnotationUpdate, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Annotation).where(Annotation.id == annotation_id))
    annotation = result.scalar_one_or_none()
    if not annotation:
        raise HTTPException(status_code=404, detail="Annotation not found")
    
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(annotation, key, value)
    annotation.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(annotation)
    return annotation


@router.delete("/{annotation_id}")
async def delete_annotation(annotation_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Annotation).where(Annotation.id == annotation_id))
    annotation = result.scalar_one_or_none()
    if not annotation:
        raise HTTPException(status_code=404, detail="Annotation not found")
    await db.delete(annotation)
    await db.commit()
    return {"message": "Annotation deleted"}
