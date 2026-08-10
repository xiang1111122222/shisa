import logging
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.tag import SearchResult, SearchResponse
from app.services.search_service import search_papers

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/search", tags=["Search"])


@router.get("", response_model=SearchResponse)
async def search(
    q: str = Query(""),
    type: str = Query("all", pattern="^(all|title|content|annotations)$"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    if not q.strip():
        return SearchResponse(results=[], total=0, query=q)
    results = await search_papers(db, q, type, limit)
    return SearchResponse(
        results=[SearchResult(**r) for r in results],
        total=len(results),
        query=q,
    )
