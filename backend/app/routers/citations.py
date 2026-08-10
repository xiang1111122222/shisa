import logging
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.paper import Paper
from app.schemas.tag import CitationResponse
from app.services.citation_service import generate_all_styles

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/citations", tags=["Citations"])


def _looks_like_noise_authors(authors) -> bool:
    """True if the author list is empty or only contains obvious page/noise values."""
    if not authors:
        return True
    valid = 0
    for a in authors:
        name = a.get("name", "") if isinstance(a, dict) else str(a)
        name = (name or "").strip()
        if name and not re.fullmatch(r"\d[\d\s\-.,:;()]*", name):
            valid += 1
    return valid == 0


async def _enriched_paper_dict(paper: Paper, db: AsyncSession) -> dict:
    """Build a citation-ready dict, filling missing volume/issue/pages and bad authors from Crossref."""
    extra = dict(paper.extra_meta or {})
    has_volume_info = bool(extra.get("volume") or extra.get("issue") or extra.get("pages"))
    needs_lookup = bool(paper.doi) and (
        not has_volume_info or _looks_like_noise_authors(paper.authors or []) or not paper.journal
    )
    if needs_lookup:
        from app.services.metadata_service import lookup_doi_metadata
        try:
            doi_data = await lookup_doi_metadata(paper.doi)
        except Exception as e:
            logger.warning(f"Crossref enrichment failed for {paper.id}: {e}")
            doi_data = {}
        if doi_data:
            changed = False
            if doi_data.get("journal") and not paper.journal:
                paper.journal = doi_data["journal"]
                changed = True
            if doi_data.get("year") and not paper.year:
                paper.year = doi_data["year"]
                changed = True
            if doi_data.get("authors") and _looks_like_noise_authors(paper.authors or []):
                paper.authors = doi_data["authors"]
                changed = True
            for key in ("volume", "issue", "pages"):
                if doi_data.get(key) and not extra.get(key):
                    extra[key] = doi_data[key]
                    changed = True
            if changed:
                paper.extra_meta = extra
                await db.commit()
                await db.refresh(paper)
    return {
        "title": paper.title or "",
        "authors": paper.authors or [],
        "year": paper.year,
        "journal": paper.journal or "",
        "doi": paper.doi or "",
        "type": extra.get("type", ""),
        "institution": extra.get("institution", ""),
        "metadata": extra,
    }


@router.get("/{paper_id}", response_model=CitationResponse)
async def get_citation(
    paper_id: str,
    style: str = Query("apa", pattern="^(gb7714|apa|mla|ieee)$"),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    paper_dict = await _enriched_paper_dict(paper, db)
    all_styles = generate_all_styles(paper_dict)
    if style == "debug":
        from app.services import citation_service
        return {
            "paper_dict_title": paper_dict.get("title"),
            "clean_title": citation_service._clean_title(paper_dict.get("title") or ""),
            "version": getattr(citation_service, "CITATION_SERVICE_VERSION", "unknown"),
            "gb": all_styles["gb7714"],
        }
    return CitationResponse(
        paper_id=paper_id,
        title=paper.title,
        gb7714=all_styles["gb7714"],
        apa=all_styles["apa"],
        mla=all_styles["mla"],
        ieee=all_styles["ieee"],
    )


@router.get("/{paper_id}/validate")
async def validate_metadata(paper_id: str, db: AsyncSession = Depends(get_db)):
    """Cross-validate paper metadata from multiple sources."""
    from app.services.metadata_service import validate_metadata as validate_fn
    result = await validate_fn(paper_id, db)
    return result


@router.patch("/{paper_id}/metadata")
async def update_metadata(paper_id: str, data: dict, db: AsyncSession = Depends(get_db)):
    """Manually correct paper metadata."""
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    allowed = ["title", "authors", "journal", "year", "doi", "volume", "issue", "pages"]
    for key in allowed:
        if key in data:
            if key in ("volume", "issue", "pages"):
                extra = dict(paper.extra_meta or {})
                extra[key] = data[key]
                paper.extra_meta = extra
            else:
                setattr(paper, key, data[key])
    await db.commit()
    await db.refresh(paper)
    from app.schemas.paper import PaperResponse
    return PaperResponse.model_validate(paper)


@router.post("/batch", response_model=list[CitationResponse])
async def batch_citations(paper_ids: list[str], db: AsyncSession = Depends(get_db)):
    results = []
    for pid in paper_ids:
        try:
            result = await db.execute(select(Paper).where(Paper.id == pid))
            paper = result.scalar_one_or_none()
            if not paper:
                continue
            paper_dict = await _enriched_paper_dict(paper, db)
            all_styles = generate_all_styles(paper_dict)
            results.append(CitationResponse(
                paper_id=pid,
                title=paper.title,
                gb7714=all_styles["gb7714"],
                apa=all_styles["apa"],
                mla=all_styles["mla"],
                ieee=all_styles["ieee"],
            ))
        except Exception as e:
            logger.warning(f"Citation failed for {pid}: {e}")
    return results
