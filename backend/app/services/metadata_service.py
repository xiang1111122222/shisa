"""Metadata service: validates paper metadata from multiple sources."""
import json, re, logging
from typing import Optional

logger = logging.getLogger(__name__)

DOI_URL_PATTERN = re.compile(r"10\.\d{4,}/[-._;()/:A-Za-z0-9]+", re.IGNORECASE)


def extract_doi_from_text(text: str) -> Optional[str]:
    match = DOI_URL_PATTERN.search(text)
    if match:
        return match.group(0).rstrip(".,;)")
    return None


async def lookup_doi_metadata(doi: str) -> dict:
    """Look up metadata from Crossref API via DOI."""
    import httpx
    url = f"https://api.crossref.org/works/{doi}"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers={"User-Agent": "ShisaApp/1.0"})
            if resp.status_code == 200:
                data = resp.json()
                msg = data.get("message", {})
                title = ""
                if msg.get("title"):
                    title = msg["title"][0] if isinstance(msg["title"], list) else msg["title"]
                
                authors = []
                for a in msg.get("author", []):
                    given = a.get("given", "")
                    family = a.get("family", "")
                    name = f"{given} {family}".strip() or a.get("name", "")
                    if name:
                        authors.append({"name": name, "affiliation": (a.get("affiliation", []) or [{}])[0].get("name", "")})
                
                journal = msg.get("container-title", [""])[0] if msg.get("container-title") else ""
                year = None
                if msg.get("published-print"):
                    parts = msg["published-print"].get("date-parts", [[]])[0]
                    year = parts[0] if parts else None
                elif msg.get("published-online"):
                    parts = msg["published-online"].get("date-parts", [[]])[0]
                    year = parts[0] if parts else None
                elif msg.get("created"):
                    year = msg["created"].get("date-parts", [[None]])[0][0]
                
                volume = msg.get("volume", "")
                issue = msg.get("issue", "")
                pages = msg.get("page", "")
                
                return {
                    "title": title,
                    "authors": authors,
                    "journal": journal,
                    "year": year,
                    "volume": volume,
                    "issue": issue,
                    "pages": pages,
                    "doi": doi,
                    "source": "crossref",
                }
    except Exception as e:
        logger.warning(f"Crossref lookup failed for {doi}: {e}")
    return {}


async def validate_metadata(paper_id: str, db_session) -> dict:
    """Cross-validate paper metadata from PDF, DOI, and AI extraction."""
    from app.models.paper import Paper
    from sqlalchemy import select
    
    result = await db_session.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        return {"error": "Paper not found"}
    
    metadata = {
        "paper_id": paper.id,
        "title": paper.title or "",
        "authors": paper.authors or [],
        "journal": paper.journal or "",
        "year": paper.year,
        "doi": paper.doi or "",
        "volume": "",
        "issue": "",
        "pages": "",
        "verified": False,
        "sources": {},
    }
    
    # If DOI exists, look up Crossref
    if paper.doi:
        doi_data = await lookup_doi_metadata(paper.doi)
        if doi_data:
            metadata["sources"]["crossref"] = doi_data
            # Cross-validate: prefer Crossref data for verified fields
            if doi_data.get("title") and len(doi_data["title"]) > 5:
                if doi_data["title"] != paper.title:
                    logger.info(f"Title conflict for {paper_id[:8]}: PDF='{paper.title[:30]}' vs Crossref='{doi_data['title'][:30]}'")
            if doi_data.get("volume"): metadata["volume"] = doi_data["volume"]
            if doi_data.get("issue"): metadata["issue"] = doi_data["issue"]
            if doi_data.get("pages"): metadata["pages"] = doi_data["pages"]
    
    metadata["verified"] = bool(paper.doi and metadata["sources"].get("crossref"))
    return metadata
