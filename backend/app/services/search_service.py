"""
Search service: full-text search using SQLite FTS5.
"""
import logging
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

logger = logging.getLogger(__name__)


async def search_papers(db: AsyncSession, query: str, search_type: str = "all", limit: int = 20) -> list[dict]:
    """
    Search papers by title, content, and annotations.
    Uses SQLite FTS5 full-text search.
    """
    if not query or not query.strip():
        return []
    
    query = query.strip()
    # Escape special FTS5 characters and add prefix matching
    safe_query = query.replace('"', '""')
    fts_query = f'"{safe_query}"'
    
    results = []
    
    # Search paper titles
    if search_type in ("all", "title"):
        sql = text("""
            SELECT p.id, p.title, p.authors, p.file_name, 
                   'title' as field, '' as content_snippet,
                   rank as score
            FROM papers_fts
            JOIN papers p ON papers_fts.rowid = p.id
            WHERE papers_fts MATCH :q
            ORDER BY rank
            LIMIT :lim
        """)
        try:
            rows = await db.execute(sql, {"q": fts_query, "lim": limit})
            for row in rows:
                results.append({
                    "paper_id": row.id,
                    "paper_title": row.title,
                    "content": row.title,
                    "field": "title",
                    "score": float(row.score) if row.score else 1.0,
                })
        except Exception as e:
            logger.warning(f"FTS title search error: {e}")
    
    # Search paper chunks (full text)
    if search_type in ("all", "content"):
        sql = text("""
            SELECT c.paper_id, p.title, c.content, c.page_start,
                   'content' as field, rank as score
            FROM chunks_fts
            JOIN paper_chunks c ON chunks_fts.rowid = c.id
            JOIN papers p ON c.paper_id = p.id
            WHERE chunks_fts MATCH :q
            ORDER BY rank
            LIMIT :lim
        """)
        try:
            rows = await db.execute(sql, {"q": fts_query, "lim": limit})
            for row in rows:
                results.append({
                    "paper_id": row.paper_id,
                    "paper_title": row.title,
                    "content": row.content[:300] + ("..." if len(row.content) > 300 else ""),
                    "field": "content",
                    "page": row.page_start,
                    "score": float(row.score) if row.score else 1.0,
                })
        except Exception as e:
            logger.warning(f"FTS content search error: {e}")
    
    # Search annotations
    if search_type in ("all", "annotations"):
        sql = text("""
            SELECT a.id, a.paper_id, p.title, a.content, a.page,
                   'annotation' as field, rank as score
            FROM annotations_fts
            JOIN annotations a ON annotations_fts.rowid = a.id
            JOIN papers p ON a.paper_id = p.id
            WHERE annotations_fts MATCH :q
            ORDER BY rank
            LIMIT :lim
        """)
        try:
            rows = await db.execute(sql, {"q": fts_query, "lim": limit})
            for row in rows:
                results.append({
                    "paper_id": row.paper_id,
                    "paper_title": row.title,
                    "content": row.content[:300] + ("..." if len(row.content) > 300 else ""),
                    "field": "annotation",
                    "page": row.page,
                    "score": float(row.score) if row.score else 1.0,
                })
        except Exception as e:
            logger.warning(f"FTS annotations search error: {e}")
    
    # Sort by score descending
    results.sort(key=lambda r: -r.get("score", 0))
    return results[:limit]
