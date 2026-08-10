import json
import logging
import math
from typing import Optional
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.chunk import PaperChunk
from app.services.ai_service import ai_service

logger = logging.getLogger(__name__)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    arr_a = np.array(a, dtype=np.float64)
    arr_b = np.array(b, dtype=np.float64)
    norm_a = np.linalg.norm(arr_a)
    norm_b = np.linalg.norm(arr_b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(arr_a, arr_b) / (norm_a * norm_b))


class RAGService:
    def __init__(self):
        self._cache: dict[str, list[dict]] = {}

    async def index_chunks(self, db: AsyncSession, paper_id: str, chunks: list[dict]) -> int:
        if not chunks:
            return 0
        texts = [c['content'] for c in chunks]
        try:
            embeddings = await ai_service.embed_batch(texts)
        except Exception as e:
            logger.warning(f'Embedding failed, storing without vectors: {e}')
            embeddings = None
        
        for i, chunk in enumerate(chunks):
            result = await db.execute(
                select(PaperChunk).where(
                    PaperChunk.paper_id == paper_id,
                    PaperChunk.chunk_index == i,
                )
            )
            record = result.scalar_one_or_none()
            if record and embeddings:
                record.embedding = json.dumps(embeddings[i])
            elif record:
                record.embedding = None
        
        await db.commit()
        # Invalidate cache
        self._cache.pop(paper_id, None)
        return len(chunks)

    def _load_chunks_from_db_sync(self, paper_id: str, all_chunks: list) -> list[dict]:
        cached = self._cache.get(paper_id)
        if cached:
            return cached
        
        results = []
        for c in all_chunks:
            emb = None
            if c.embedding:
                try:
                    emb = json.loads(c.embedding)
                except (json.JSONDecodeError, TypeError):
                    emb = None
            results.append({
                'content': c.content,
                'page_start': c.page_start,
                'page_end': c.page_end,
                'chunk_index': c.chunk_index,
                'embedding': emb,
                'paper_id': paper_id,
            })
        
        self._cache[paper_id] = results
        return results

    async def search(self, db: AsyncSession, query: str, paper_id: Optional[str] = None, top_k: int = 5) -> list[dict]:
        # Get query embedding
        # Try embedding search first
        query_emb = None
        try:
            query_emb = await ai_service.embed(query)
        except Exception as e:
            logger.warning(f'Embedding search unavailable, using keyword fallback: {e}')
        
        if query_emb is None:
            # Fallback: keyword-based search
            stmt = select(PaperChunk)
            if paper_id:
                stmt = stmt.where(PaperChunk.paper_id == paper_id)
            stmt = stmt.order_by(PaperChunk.chunk_index)
            result = await db.execute(stmt)
            all_chunks = list(result.scalars().all())
            
            query_lower = query.lower()
            query_keywords = [w for w in query_lower.split() if len(w) > 1]
            if not query_keywords:
                query_keywords = [query_lower[:10]]
            
            scored = []
            for c in all_chunks:
                text_lower = c.content.lower()
                score = sum(1 for kw in query_keywords if kw in text_lower)
                if score > 0:
                    scored.append((score, c))
            
            scored.sort(key=lambda x: -x[0])
            top_results = []
            for score, c in scored[:top_k]:
                top_results.append({
                    'content': c.content,
                    'page_start': c.page_start,
                    'page_end': c.page_end,
                    'chunk_index': c.chunk_index,
                    'paper_id': c.paper_id,
                    'score': score / len(query_keywords) if query_keywords else 0,
                })
            return top_results
        
        # Load chunks
        stmt = select(PaperChunk)
        if paper_id:
            stmt = stmt.where(PaperChunk.paper_id == paper_id)
        stmt = stmt.order_by(PaperChunk.chunk_index)
        
        result = await db.execute(stmt)
        all_chunks = list(result.scalars().all())
        
        if not all_chunks:
            return []
        
        chunks = self._load_chunks_from_db_sync(paper_id or '__all__', all_chunks)
        
        # Score by cosine similarity
        scored = []
        for c in chunks:
            if c['embedding']:
                score = cosine_similarity(query_emb, c['embedding'])
                scored.append((score, c))
        
        # Sort by score desc
        scored.sort(key=lambda x: -x[0])
        
        results = []
        for score, c in scored[:top_k]:
            results.append({
                'content': c['content'],
                'page_start': c['page_start'],
                'page_end': c['page_end'],
                'chunk_index': c['chunk_index'],
                'paper_id': c['paper_id'],
                'score': score,
            })
        
        return results

    def delete_paper_chunks(self, paper_id: str):
        self._cache.pop(paper_id, None)


rag_service = RAGService()


def get_rag_service() -> RAGService:
    return rag_service
