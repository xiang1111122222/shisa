"""
AI Analysis routes: per-paper analysis endpoints.
"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.paper import Paper
from app.schemas.analysis import AnalysisResponse
from app.services.analysis_service import get_analysis, refresh_all_analyses, ANALYSIS_TYPES

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


async def _paper_exists(paper_id: str, db: AsyncSession) -> bool:
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    return result.scalar_one_or_none() is not None


@router.get("/{paper_id}/one_summary", response_model=AnalysisResponse)
async def one_sentence_summary(paper_id: str, db: AsyncSession = Depends(get_db)):
    if not await _paper_exists(paper_id, db):
        raise HTTPException(status_code=404, detail="Paper not found")
    result = await get_analysis(db, paper_id, "one_summary")
    return AnalysisResponse(**result)


@router.get("/{paper_id}/background", response_model=AnalysisResponse)
async def background_analysis(paper_id: str, db: AsyncSession = Depends(get_db)):
    if not await _paper_exists(paper_id, db):
        raise HTTPException(status_code=404, detail="Paper not found")
    result = await get_analysis(db, paper_id, "background")
    return AnalysisResponse(**result)


@router.get("/{paper_id}/theory", response_model=AnalysisResponse)
async def theory_analysis(paper_id: str, db: AsyncSession = Depends(get_db)):
    if not await _paper_exists(paper_id, db):
        raise HTTPException(status_code=404, detail="Paper not found")
    result = await get_analysis(db, paper_id, "theory")
    return AnalysisResponse(**result)


@router.get("/{paper_id}/methods", response_model=AnalysisResponse)
async def methods_analysis(paper_id: str, db: AsyncSession = Depends(get_db)):
    if not await _paper_exists(paper_id, db):
        raise HTTPException(status_code=404, detail="Paper not found")
    result = await get_analysis(db, paper_id, "methods")
    return AnalysisResponse(**result)


@router.get("/{paper_id}/findings", response_model=AnalysisResponse)
async def findings_analysis(paper_id: str, db: AsyncSession = Depends(get_db)):
    if not await _paper_exists(paper_id, db):
        raise HTTPException(status_code=404, detail="Paper not found")
    result = await get_analysis(db, paper_id, "findings")
    return AnalysisResponse(**result)


@router.get("/{paper_id}/all", response_model=list[AnalysisResponse])
async def all_analysis(paper_id: str, db: AsyncSession = Depends(get_db)):
    """Get all analysis types for a paper."""
    if not await _paper_exists(paper_id, db):
        raise HTTPException(status_code=404, detail="Paper not found")
    results = []
    for atype in ANALYSIS_TYPES:
        results.append(await get_analysis(db, paper_id, atype))
    return [AnalysisResponse(**r) for r in results]


@router.post("/{paper_id}/refresh")
async def refresh_analysis(paper_id: str, db: AsyncSession = Depends(get_db)):
    """Regenerate all analysis for a paper."""
    if not await _paper_exists(paper_id, db):
        raise HTTPException(status_code=404, detail="Paper not found")
    results = await refresh_all_analyses(db, paper_id)
    return {"message": "Analysis refreshed", "results": [AnalysisResponse(**r) for r in results]}
