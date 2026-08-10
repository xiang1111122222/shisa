"""
Tag routes: CRUD for tags + paper-tag associations.
"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.models.tag import Tag, paper_tags
from app.models.paper import Paper
from app.schemas.tag import TagCreate, TagUpdate, TagResponse, PaperTagAssign

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tags", tags=["Tags"])


@router.post("", response_model=TagResponse)
async def create_tag(data: TagCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Tag).where(Tag.name == data.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Tag with this name already exists")
    tag = Tag(**data.model_dump())
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    return TagResponse(id=tag.id, name=tag.name, color=tag.color,
                        description=tag.description, paper_count=0,
                        created_at=tag.created_at)


@router.get("", response_model=list[TagResponse])
async def list_tags(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tag).order_by(Tag.name))
    tags = result.scalars().all()
    response = []
    for tag in tags:
        count_q = select(func.count()).select_from(paper_tags).where(paper_tags.c.tag_id == tag.id)
        count = (await db.execute(count_q)).scalar() or 0
        response.append(TagResponse(
            id=tag.id, name=tag.name, color=tag.color,
            description=tag.description, paper_count=count,
            created_at=tag.created_at,
        ))
    return response


@router.put("/assign", response_model=dict)
async def assign_tags(data: PaperTagAssign, db: AsyncSession = Depends(get_db)):
    # Clear existing
    await db.execute(paper_tags.delete().where(paper_tags.c.paper_id == data.paper_id))
    # Add new
    for tag_id in data.tag_ids:
        await db.execute(paper_tags.insert().values(paper_id=data.paper_id, tag_id=tag_id))
    await db.commit()
    return {"message": "Tags assigned"}


@router.get("/{tag_id}/papers")
async def get_tag_papers(tag_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Paper).join(paper_tags).where(paper_tags.c.tag_id == tag_id)
    )
    papers = result.scalars().all()
    return {"tag_id": tag_id, "papers": [{"id": p.id, "title": p.title} for p in papers]}


@router.patch("/{tag_id}", response_model=TagResponse)
async def update_tag(tag_id: str, data: TagUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tag).where(Tag.id == tag_id))
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(tag, key, value)
    await db.commit()
    await db.refresh(tag)
    count = (await db.execute(
        select(func.count()).select_from(paper_tags).where(paper_tags.c.tag_id == tag.id)
    )).scalar() or 0
    return TagResponse(id=tag.id, name=tag.name, color=tag.color,
                        description=tag.description, paper_count=count,
                        created_at=tag.created_at)


@router.delete("/{tag_id}")
async def delete_tag(tag_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tag).where(Tag.id == tag_id))
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    await db.delete(tag)
    await db.commit()
    return {"message": "Tag deleted"}


@router.get("/{tag_id}")
async def get_tag(tag_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tag).where(Tag.id == tag_id))
    tag = result.scalar_one_or_none()
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    count = (await db.execute(
        select(func.count()).select_from(paper_tags).where(paper_tags.c.tag_id == tag.id)
    )).scalar() or 0
    return TagResponse(id=tag.id, name=tag.name, color=tag.color,
                        description=tag.description, paper_count=count,
                        created_at=tag.created_at)
