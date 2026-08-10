import logging
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.paper import Paper
from app.models.chat import ChatMessage
from app.models.chunk import PaperChunk
from app.schemas.tag import CrossAnalysisRequest, CrossAnalysisResponse, AssistRequest
from app.schemas.chat import ChatResponse, CitationItem
from app.services.ai_service import ai_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/research", tags=["Research"])


@router.post("/cross-analysis", response_model=CrossAnalysisResponse)
async def cross_paper_analysis(data: CrossAnalysisRequest, db: AsyncSession = Depends(get_db)):
    if not data.paper_ids or len(data.paper_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 papers required")
    papers_context = []
    for pid in data.paper_ids:
        result = await db.execute(select(Paper).where(Paper.id == pid))
        paper = result.scalar_one_or_none()
        if not paper:
            continue
        result = await db.execute(
            select(PaperChunk).where(PaperChunk.paper_id == pid)
            .order_by(PaperChunk.chunk_index).limit(5)
        )
        chunks = result.scalars().all()
        if chunks:
            text = "\n".join(c.content[:500] for c in chunks)
            papers_context.append(f"[Paper: {paper.title}]\n{text}")
    if not papers_context:
        return CrossAnalysisResponse(connections=[], conflicts=[], summary="No paper content available.")
    context = "\n\n".join(papers_context)
    prompt = "Analyze connections between academic papers. Focus on shared topics, theories, methods, conflicts. Response as JSON."
    try:
        result = await ai_service.chat_json([
            {"role": "system", "content": prompt},
            {"role": "user", "content": context},
        ])
        return CrossAnalysisResponse(
            connections=result.get("connections", []),
            conflicts=result.get("conflicts", []),
            summary=result.get("summary", ""),
        )
    except Exception as e:
        return CrossAnalysisResponse(connections=[], conflicts=[], summary=f"Error: {e}")


@router.post("/conflict-analysis", response_model=CrossAnalysisResponse)
async def conflict_analysis(data: CrossAnalysisRequest, db: AsyncSession = Depends(get_db)):
    if not data.paper_ids or len(data.paper_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 papers required")
    papers_context = []
    for pid in data.paper_ids:
        result = await db.execute(select(Paper).where(Paper.id == pid))
        paper = result.scalar_one_or_none()
        if not paper:
            continue
        result = await db.execute(
            select(PaperChunk).where(PaperChunk.paper_id == pid)
            .order_by(PaperChunk.chunk_index).limit(5)
        )
        chunks = result.scalars().all()
        if chunks:
            text = "\n".join(c.content[:500] for c in chunks)
            papers_context.append(f"[Paper: {paper.title}]\n{text}")
    if not papers_context:
        return CrossAnalysisResponse(connections=[], conflicts=[], summary="No content available.")
    context = "\n\n".join(papers_context)
    prompt = "Analyze CONFLICTS and DISAGREEMENTS between papers. Focus on contradictory findings. Response as JSON."
    try:
        result = await ai_service.chat_json([
            {"role": "system", "content": prompt},
            {"role": "user", "content": context},
        ])
        return CrossAnalysisResponse(
            connections=[],
            conflicts=result.get("conflicts", []),
            summary=result.get("summary", ""),
        )
    except Exception as e:
        return CrossAnalysisResponse(connections=[], conflicts=[], summary=f"Error: {e}")


@router.post("/assist", response_model=ChatResponse)
async def research_assist(data: AssistRequest, db: AsyncSession = Depends(get_db)):
    context_parts = []
    citations = []
    if data.paper_ids:
        for pid in data.paper_ids:
            result = await db.execute(select(Paper).where(Paper.id == pid))
            paper = result.scalar_one_or_none()
            if not paper:
                continue
            result = await db.execute(
                select(PaperChunk).where(PaperChunk.paper_id == pid)
                .order_by(PaperChunk.chunk_index).limit(3)
            )
            chunks = result.scalars().all()
            if chunks:
                text = "\n".join(c.content[:500] for c in chunks)
                context_parts.append(f"[Paper: {paper.title}]\n{text}")
                citations.append(CitationItem(paper_id=pid, paper_title=paper.title, text=text[:200]))
    else:
        result = await db.execute(select(Paper).order_by(Paper.created_at.desc()).limit(10))
        papers = result.scalars().all()
        for p in papers:
            result = await db.execute(
                select(PaperChunk).where(PaperChunk.paper_id == p.id)
                .order_by(PaperChunk.chunk_index).limit(3)
            )
            chunks = result.scalars().all()
            if chunks:
                text = "\n".join(c.content[:300] for c in chunks)
                context_parts.append(f"[Paper: {p.title}]\n{text}")
                citations.append(CitationItem(paper_id=p.id, paper_title=p.title, text=text[:200]))
    context_str = "\n\n".join(context_parts) if context_parts else "(No content)"
    prompt = "You are a Chinese research assistant. Answer in two sections. Part1: based on papers, Chinese, no symbols like * or -. Part2: extended analysis, Chinese, no symbols. Use bold for key terms instead."
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"以下是论文内容：\n{context_str}\n\n问题：{data.query}"},
    ]
    try:
        answer = await ai_service.chat(messages)
    except Exception as e:
        answer = f"AI error: {e}"
    msg_id = str(uuid.uuid4())
    assist_msg = ChatMessage(
        id=msg_id, session_id=data.session_id, role="assistant",
        content=answer, citations=[c.model_dump() for c in citations],
    )
    db.add(assist_msg)
    await db.commit()
    return ChatResponse(
        id=msg_id, role="assistant", content=answer,
        citations=citations, created_at=datetime.utcnow(),
    )
