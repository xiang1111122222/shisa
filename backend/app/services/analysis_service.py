"""
Analysis service: coordinates AI analysis of papers.
Each method retrieves relevant chunks, calls AI, caches results.
"""
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.analysis import AIAnalysis
from app.models.chunk import PaperChunk
from app.services.ai_service import (
    ai_service, get_analysis_prompt, build_rag_context
)

logger = logging.getLogger(__name__)

ANALYSIS_TYPES = ["one_summary", "background", "theory", "methods", "findings"]


async def get_analysis(db: AsyncSession, paper_id: str, analysis_type: str) -> dict:
    """Get cached analysis or generate new one."""
    # Check cache - use latest record
    cached = await get_latest_analysis_by_type(db, paper_id, analysis_type)
    if cached:
        return {
            "id": cached.id,
            "paper_id": cached.paper_id,
            "type": cached.type,
            "content": cached.content,
            "evidence": cached.evidence,
            "model": cached.model,
            "insufficient": bool(cached.insufficient),
            "error": cached.error,
            "created_at": cached.created_at,
            "updated_at": cached.updated_at,
        }

    # Generate new analysis
    try:
        result_data = await _generate_analysis(db, paper_id, analysis_type)
        # Cache result - delete old then insert new
        old = await get_latest_analysis_by_type(db, paper_id, analysis_type)
        if old:
            await db.delete(old)
            await db.flush()
        record = AIAnalysis(
            paper_id=paper_id,
            type=analysis_type,
            content=result_data.get("content", {}),
            evidence=result_data.get("evidence", []),
            model=ai_service.model,
            insufficient=1 if result_data.get("insufficient") else 0,
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return {
            "id": record.id,
            "paper_id": record.paper_id,
            "type": record.type,
            "content": record.content,
            "evidence": record.evidence,
            "model": record.model,
            "insufficient": bool(record.insufficient),
            "error": record.error,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "updated_at": record.updated_at.isoformat() if record.updated_at else None,
        }
    except Exception as e:
        logger.error(f"Analysis failed for {paper_id}/{analysis_type}: {e}")
        return {
            "paper_id": paper_id,
            "type": analysis_type,
            "content": {},
            "evidence": [],
            "model": ai_service.model,
            "insufficient": False,
            "error": str(e),
            "created_at": None,
            "updated_at": None,
        }


async def _generate_analysis(db: AsyncSession, paper_id: str, analysis_type: str) -> dict:
    """Generate AI analysis for a paper."""
    # Retrieve relevant chunks
    result = await db.execute(
        select(PaperChunk)
        .where(PaperChunk.paper_id == paper_id)
        .order_by(PaperChunk.chunk_index)
    )
    chunks = result.scalars().all()
    
    chunk_data = [
        {"content": c.content, "page_start": c.page_start, "page_end": c.page_end, "chunk_index": c.chunk_index}
        for c in chunks
    ]
    
    if not chunk_data:
        return {"content": {"sufficient": False, "message": "No text content available."}, "evidence": [], "insufficient": True}
    
    # Filter chunks based on analysis type - use more chunks for depth
    total = len(chunk_data)
    if total == 0:
        return {"content": {"sufficient": False, "message": "No text content available."}, "evidence": [], "insufficient": True}
    
    if analysis_type == "one_summary":
        # Use first (abstract/intro) and last (conclusion) + some from middle
        relevant = chunk_data[:4] + chunk_data[total//3:total//3+2] + chunk_data[-4:]
    elif analysis_type == "background":
        # Early sections (introduction, literature review)
        relevant = chunk_data[:8] + (chunk_data[total//4:total//4+3] if total > 12 else [])
    elif analysis_type == "theory":
        # Use broader selection - theory could appear anywhere
        relevant = chunk_data[:6] + chunk_data[total//5:total//5+4] + chunk_data[2*total//5:2*total//5+4]
    elif analysis_type == "methods":
        # Middle sections - methodology is typically after introduction
        start = total // 4 if total > 8 else 1
        end = min(start + 10, total)
        relevant = chunk_data[start:end]
        # Also include nearby chunks for context
        if start > 2:
            relevant = chunk_data[start-2:end]
    elif analysis_type == "findings":
        # Later sections - results, discussion, conclusion
        start = max(0, 2 * total // 5)
        relevant = chunk_data[start:]
    else:
        relevant = chunk_data[:10]
    
    context = build_rag_context(relevant)
    prompt = get_analysis_prompt(analysis_type)
    
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"以下是论文内容：\n\n{context}\n\n请用中文分析这篇论文。"},
    ]
    
    response = await ai_service.chat_json(messages)
    
    return {
        "content": response,
        "evidence": response.get("evidence", []),
        "insufficient": response.get("insufficient", False),
    }


async def refresh_all_analyses(db: AsyncSession, paper_id: str) -> list[dict]:
    """Regenerate all analyses for a paper."""
    # Delete old analyses
    result = await db.execute(
        select(AIAnalysis).where(AIAnalysis.paper_id == paper_id)
    )
    for old in result.scalars().all():
        await db.delete(old)
    await db.commit()
    
    results = []
    for atype in ANALYSIS_TYPES:
        res = await get_analysis(db, paper_id, atype)
        results.append(res)
    return results


async def get_all_analyses(db: AsyncSession, paper_id: str) -> dict:
    """Get all analysis types for a paper."""
    result = {}
    for atype in ANALYSIS_TYPES:
        res = await get_analysis(db, paper_id, atype)
        result[atype] = res
    return result


async def get_latest_analysis_by_type(db: AsyncSession, paper_id: str, analysis_type: str):
    result = await db.execute(
        select(AIAnalysis)
        .where(
            AIAnalysis.paper_id == paper_id,
            AIAnalysis.type == analysis_type,
        )
        .order_by(AIAnalysis.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()
