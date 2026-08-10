"""
Paper management routes: upload, list, detail, delete, update.
"""
import os
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from app.database import get_db
from app.models.paper import Paper
from app.models.tag import Tag, paper_tags
from app.models.reading_state import ReadingState, ReadingRecord
from app.models.chunk import PaperChunk
from app.schemas.paper import (
    PaperResponse, PaperListItem, PaperListResponse, PaperUpdate, UploadResponse,
)
from app.schemas.tag import ReadingStateResponse, ReadingStateUpdate
import re
from app.config import settings
from app.services.pdf_parser import parse_pdf, chunk_text, extract_abstract, extract_keywords, parse_citation_line
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/papers", tags=["Papers"])


@router.post("/upload", response_model=UploadResponse)
async def upload_paper(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload a PDF paper, save to disk, parse metadata."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    
    # Ensure upload directory exists
    upload_dir = Path(settings.upload_path)
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    # Save file
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    safe_name = f"{timestamp}_{file.filename}"
    file_path = upload_dir / safe_name
    
    content = await file.read()
    file_size = len(content)
    # Fix filename encoding for Chinese characters
    raw_name = file.filename
    try:
        raw_bytes = raw_name.encode("latin-1")
        fixed_name = raw_bytes.decode("utf-8")
    except:
        try:
            raw_bytes = raw_name.encode("latin-1")
            fixed_name = raw_bytes.decode("gbk")
        except:
            fixed_name = raw_name
    file.filename = fixed_name
    with open(file_path, "wb") as f:
        f.write(content)
    
    # Extract title from filename
    title_source = fixed_name.replace(".pdf", "").replace(".PDF", "")
    # Remove timestamp prefix (14 digits + underscore)
    title_source = re.sub(r"^\d{14}_", "", title_source)
    # Remove trailing author info after last underscore  
    parts = title_source.rsplit("_", 1)
    title_from_name = parts[0] if len(parts) >= 2 else title_source
    # Cleanup: remove leading numbering like "2.", "3."
    title_from_name = re.sub(r"^\d+\.\s*", "", title_from_name)
    # Replace double underscores
    title_from_name = title_from_name.replace("__", "")
    
    # Extract author from filename
    author_name = ""
    clean_name = title_source.replace(".pdf", "").replace(".PDF", "").strip()
    name_parts = clean_name.rsplit("_", 1)
    if len(name_parts) >= 2 and len(name_parts[1]) <= 10 and name_parts[1] and not name_parts[1].isdigit():
        author_name = name_parts[1]
    else:
        # Try to extract English author name from end of Chinese title
        match = re.search(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)$", clean_name)
        if match:
            author_name = match.group(1).strip()
            title_from_name = clean_name[:match.start()].strip()
    if author_name and author_name.isdigit():
        author_name = ""
    
    # Create paper record
    paper = Paper(
        file_name=file.filename,
        file_path=str(file_path),
        file_size=file_size,
        parsed=1,  # parsing
        title=title_from_name,
    )
    db.add(paper)
    await db.commit()
    await db.refresh(paper)
    
    # Parse PDF in background (synchronously for now)
    try:
        result = parse_pdf(file_path)
        
        # ---- Metadata extraction priority: citation line > AI > DOI > parser/filename ----
        # Common Chinese journal DOI prefixes -> journal name (used when PDF text omits the journal).
        DOI_JOURNAL_MAP = {
            "10.16129/j.cnki.mysdx": "美与时代(上)",
            "10.16034/j.cnki.10-1318/c": "中国青年社会科学",
            "10.20050/j.cnki.xwdx": "新闻大学",
            "10.20068/j.cnki.jxitsh": "徐州工程学院学报（社会科学版）",
            "10.13786/j.cnki.cn14-1066/g2": "编辑之友",
            "10.13660/j.cnki.42-1112/c": "湖北社会科学",
            "10.1093/socrel": "Sociology of Religion",
            "10.1386/jfs": "Journal of Fandom Studies",
            "10.1177/13678779": "International Journal of Cultural Studies",
            "10.1177/14614448": "new media & society",
            "10.1016/j.jhtm": "Journal of Hospitality and Tourism Management",
            "10.1016/j.tourman": "Tourism Management",
            "10.1016/j.jdmm": "Journal of Destination Marketing & Management",
            "10.1525/si": "Symbolic Interaction",
        }

        # ---- Metadata extraction priority: citation line > AI > parser/filename ----
        first_page_text = result["pages"][0]["text"] if result["pages"] else ""
        cited_meta = parse_citation_line(first_page_text) if first_page_text else {}
        cited_ok = bool(cited_meta.get("title"))

        # 1. Authoritative citation line (standard GB/T 7714 line in the PDF)
        if cited_ok:
            if cited_meta.get("title"):
                paper.title = cited_meta["title"]
            if cited_meta.get("authors"):
                paper.authors = [{"name": a, "affiliation": ""} for a in cited_meta["authors"]]
            if cited_meta.get("journal"):
                paper.journal = cited_meta["journal"]
            if cited_meta.get("year"):
                paper.year = cited_meta["year"]

        # 2. AI extraction only fills missing fields; never overrides citation-line data
        try:
            ai_window = first_page_text[:2200] if first_page_text else ""
            if ai_window:
                from app.services.ai_service import ai_service
                doi_hint = ("\nDOI: " + paper.doi) if paper.doi else ""
                meta_prompt = f"""Extract ONLY the paper metadata from the first page.

Return ONLY this JSON:
{{"title":"short exact title (NOT the abstract)","authors":["Author1 Name","Author2 Name"],"journal":"journal name or ''","year":2024,"type":"journal" or "thesis","institution":"school name for thesis or ''"}}

First page text:
{ai_window[:1700]}{doi_hint}

CRITICAL RULES:
1. The title is the paper title (1 line), NOT the abstract, author list, journal name, or a section heading. If the first page starts directly with an abstract and the title is not visible, infer the title from the filename-like heading, the DOI, or the running head; never return a sentence fragment.
2. Authors are actual people names (2-6 characters for Chinese, or normal Western names). NEVER return metadata labels or sentence fragments such as 题目, 题目：, 论文题目, 作者, 摘要, 关键词, 学位论文, 指导教师, 分类号, 学号, 密级, 2023届, 研究生, 世界观, or any text ending in 。 ， ：.
3. If the page is a journal article but the journal name is not printed, infer the journal from the DOI prefix (for example 10.16129/j.cnki.mysdx means 美与时代(上)); otherwise return ''.
4. For a thesis cover, use the text after 论文题目： / 题 目 / Title as the title and the person after 学位申请人 / 作者 / Candidate / By as the author; put the school in institution.
5. For a journal paper, put the journal name in journal and type as "journal".
6. Never include the words 题目, 标题, 作者, 摘要, 关键词 in the title or authors."""
                meta_result = await ai_service.chat_json([
                    {"role": "system", "content": "You extract paper metadata from text. Return valid JSON only."},
                    {"role": "user", "content": meta_prompt},
                ])
                ai_title = str(meta_result.get("title") or "").strip()
                ai_authors = meta_result.get("authors", []) or []
                ai_journal = str(meta_result.get("journal") or "").strip()
                ai_year = meta_result.get("year")
                ai_type = str(meta_result.get("type") or "").lower()
                ai_institution = str(meta_result.get("institution") or "").strip()

                import re as _re
                label_pat = _re.compile(r"题目|标题|作者|摘要|关键词|学位|单位代码|学号|密级|分类|届|指导", _re.IGNORECASE)
                ai_authors = []
                for a in ai_authors:
                    a = str(a or "").strip()
                    if not a:
                        continue
                    if label_pat.search(a):
                        continue
                    if a.endswith(("。", "．", "，", "：", ":", "；")):
                        continue
                    if len(a) < 2 or len(a) > 12:
                        continue
                    ai_authors.append(a)
                ai_title = _re.sub(r"^(题目|标题|论文题目|论文标题)\s*[：:]\s*", "", ai_title).strip()
                if ai_title and len(ai_title) > 80:
                    ai_title = ai_title[:80]
                # Journal from DOI prefix when the model returned nothing useful
                if (not ai_journal or len(ai_journal) <= 3) and paper.doi:
                    for prefix, jname in DOI_JOURNAL_MAP.items():
                        if paper.doi.lower().startswith(prefix.lower()):
                            ai_journal = jname
                            break

                if not cited_ok:
                    if ai_title and len(ai_title) >= 6:
                        paper.title = ai_title
                    if ai_authors:
                        paper.authors = [{"name": a, "affiliation": ""} for a in ai_authors]
                    if ai_journal and len(ai_journal) > 3:
                        paper.journal = ai_journal
                    if ai_year and 1900 < ai_year < 2100:
                        paper.year = ai_year
                    if ai_institution and len(ai_institution) > 3:
                        result["metadata"]["institution"] = ai_institution
                    if ai_type == "thesis":
                        result["metadata"]["type"] = "master_thesis"
        except Exception as e:
            logger.warning(f"AI metadata extraction failed: {e}")
            if not paper.title or len(paper.title) < 5:
                paper.title = result["metadata"].get("title") or paper.file_name

        paper.page_count = result["page_count"]
        paper.doi = result["doi"] or paper.doi or ""

        # Parser-based title/author only as last resort
        if not paper.title or len(paper.title) < 5:
            paper.title = result["metadata"].get("title") or paper.file_name
        if not paper.authors and result["authors"]:
            paper.authors = result["authors"]
        if not paper.year and result["metadata"].get("year"):
            paper.year = result["metadata"].get("year")

        # Citation line is authoritative; thesis detection from parser is only a fallback.
        meta_type = ""
        meta_institution = ""
        if cited_ok:
            type_code = (cited_meta.get("type_code") or "").upper()
            if type_code == "D":
                meta_type = "master_thesis"
            elif type_code in ("M", "C"):
                meta_type = "thesis"
            meta_institution = cited_meta.get("institution", "") or ""
        if not meta_type:
            meta_type = result["metadata"].get("type", "")
        if not meta_institution:
            meta_institution = result["metadata"].get("institution", "")
        paper.extra_meta = {
            "toc": result["toc"],
            "sections": result["sections_detected"],
            "subject": result["metadata"].get("subject", ""),
            "type": meta_type,
            "institution": meta_institution,
            "volume": cited_meta.get("volume", ""),
            "issue": cited_meta.get("issue", ""),
            "pages": cited_meta.get("pages", ""),
            "doi": paper.doi or "",
        }
        
        # Create text chunks
        chunks = chunk_text(result["pages"])
        for i, chunk in enumerate(chunks):
            chunk_record = PaperChunk(
                paper_id=paper.id,
                chunk_index=i,
                page_start=chunk["page_start"],
                page_end=chunk["page_end"],
                section=chunk.get("section", ""),
                content=chunk["content"],
            )
            db.add(chunk_record)
        
        paper.parsed = 2  # success
        await db.commit()
        
        # Index in vector store (async, non-blocking)
        try:
            await rag_service.index_chunks(db, paper.id, chunks)
        except Exception as e:
            logger.warning(f"Vector indexing failed (non-critical): {e}")
        

        
        return UploadResponse(
            id=paper.id,
            file_name=file.filename,
            message="Paper uploaded and parsed successfully",
            parsed=2,
        )
    except Exception as e:
        paper.parsed = -1  # error
        paper.parse_error = str(e)
        await db.commit()
        logger.error(f"PDF parse failed: {e}")
        return UploadResponse(
            id=paper.id,
            file_name=file.filename,
            message=f"Paper uploaded but parsing failed: {str(e)}",
            parsed=-1,
        )


@router.get("", response_model=PaperListResponse)
async def list_papers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at", pattern="^(created_at|title|year|updated_at)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    tag_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List papers with pagination, sorting, and filtering."""
    query = select(Paper)
    
    if tag_id:
        query = query.join(paper_tags).where(paper_tags.c.tag_id == tag_id)
    if search:
        query = query.where(Paper.title.ilike(f"%{search}%"))
    
    # Count total
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0
    
    # Sort
    sort_col = getattr(Paper, sort_by, Paper.created_at)
    order_fn = desc if sort_order == "desc" else lambda c: c.asc()
    query = query.order_by(order_fn(sort_col))
    
    # Paginate
    query = query.offset((page - 1) * page_size).limit(page_size)
    
    result = await db.execute(query)
    papers = result.scalars().all()
    
    items = []
    for p in papers:
        # Get tags
        tag_result = await db.execute(
            select(Tag).join(paper_tags).where(paper_tags.c.paper_id == p.id)
        )
        tags = [{"id": t.id, "name": t.name, "color": t.color} for t in tag_result.scalars().all()]
        
        # Get reading progress
        rs_result = await db.execute(
            select(ReadingState).where(ReadingState.paper_id == p.id)
        )
        rs = rs_result.scalar_one_or_none()
        reading_progress = None
        if rs:
            reading_progress = {
                "current_page": rs.current_page,
                "total_pages": rs.total_pages,
                "is_completed": rs.is_completed,
            }
        
        items.append(PaperListItem(
            id=p.id,
            title=p.title or "",
            authors=p.authors or [],
            year=p.year,
            journal=p.journal or "",
            doi=p.doi or "",
            file_name=p.file_name,
            page_count=p.page_count,
            parsed=p.parsed,
            tags=tags,
            reading_progress=reading_progress,
            created_at=p.created_at,
        ))
    
    return PaperListResponse(papers=items, total=total, page=page, page_size=page_size)


@router.get("/{paper_id}", response_model=PaperResponse)
async def get_paper(paper_id: str, db: AsyncSession = Depends(get_db)):
    """Get paper details."""
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper


@router.patch("/{paper_id}", response_model=PaperResponse)
async def update_paper(paper_id: str, data: PaperUpdate, db: AsyncSession = Depends(get_db)):
    """Update paper metadata (manual correction)."""
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(paper, key, value)
    paper.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(paper)
    return paper


@router.delete("/{paper_id}")
async def delete_paper(paper_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a paper and all associated data."""
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    # Delete from vector store
    try:
        rag_service.delete_paper_chunks(paper_id)
    except Exception:
        pass
    
    # Delete file
    if paper.file_path and os.path.exists(paper.file_path):
        try:
            os.remove(paper.file_path)
        except Exception:
            pass
    
    await db.delete(paper)
    await db.commit()
    return {"message": "Paper deleted successfully"}


@router.get("/{paper_id}/pdf")
async def get_pdf_file(paper_id: str, db: AsyncSession = Depends(get_db)):
    """Return the PDF file for reading/rendering."""
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    if not paper.file_path or not os.path.exists(paper.file_path):
        raise HTTPException(status_code=404, detail="PDF file not found")
    
    from fastapi.responses import FileResponse
    return FileResponse(paper.file_path, media_type="application/pdf")


# ---- Reading State Routes ----

@router.get("/{paper_id}/reading", response_model=ReadingStateResponse)
async def get_reading_state(paper_id: str, db: AsyncSession = Depends(get_db)):
    """Get reading progress for a paper."""
    result = await db.execute(
        select(ReadingState).where(ReadingState.paper_id == paper_id)
    )
    rs = result.scalar_one_or_none()
    if not rs:
        # Return default state
        return ReadingStateResponse(
            paper_id=paper_id,
            current_page=1,
            total_pages=0,
            scroll_position=0.0,
            zoom_level=1.0,
            last_read_at=None,
            total_read_seconds=0,
            is_completed=False,
        )
    return ReadingStateResponse(
        paper_id=rs.paper_id,
        current_page=rs.current_page,
        total_pages=rs.total_pages,
        scroll_position=rs.scroll_position,
        zoom_level=rs.zoom_level,
        last_read_at=rs.last_read_at,
        total_read_seconds=rs.total_read_seconds,
        is_completed=rs.is_completed,
    )


@router.put("/{paper_id}/reading", response_model=ReadingStateResponse)
async def update_reading_state(
    paper_id: str,
    data: ReadingStateUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update reading progress."""
    result = await db.execute(
        select(ReadingState).where(ReadingState.paper_id == paper_id)
    )
    rs = result.scalar_one_or_none()
    if not rs:
        rs = ReadingState(paper_id=paper_id, total_pages=data.total_pages or 0)
        db.add(rs)
    
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(rs, key, value)
    rs.last_read_at = datetime.utcnow()
    await db.commit()
    await db.refresh(rs)
    
    return ReadingStateResponse(
        paper_id=rs.paper_id,
        current_page=rs.current_page,
        total_pages=rs.total_pages,
        scroll_position=rs.scroll_position,
        zoom_level=rs.zoom_level,
        last_read_at=rs.last_read_at,
        total_read_seconds=rs.total_read_seconds,
        is_completed=rs.is_completed,
    )

async def _generate_all_analyses(paper_id: str):
    """Background task to generate AI analyses after upload."""
    import asyncio
    from app.database import async_session_local
    from app.services.analysis_service import ANALYSIS_TYPES, get_analysis
    
    # Wait a moment for DB transactions to settle
    await asyncio.sleep(1)
    
    async with async_session_local() as db:
        for atype in ANALYSIS_TYPES:
            try:
                await get_analysis(db, paper_id, atype)
                logger.info(f"Auto-generated {atype} for paper {paper_id[:8]}...")
            except Exception as e:
                logger.error(f"Auto-generation of {atype} failed: {e}")
            await asyncio.sleep(0.5)  # Small delay between analyses
