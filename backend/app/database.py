from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.config import settings

engine = create_async_engine(settings.database_url, echo=False)
async_session_local = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with async_session_local() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    async with engine.begin() as conn:
        from app.models.paper import Paper
        from app.models.annotation import Annotation
        from app.models.tag import Tag, paper_tags
        from app.models.reading_state import ReadingState, ReadingRecord
        from app.models.analysis import AIAnalysis
        from app.models.chat import ChatMessage
        from app.models.chunk import PaperChunk
        await conn.run_sync(Base.metadata.create_all)
    # Create FTS5 virtual table for full-text search
    async with engine.begin() as conn:
        await conn.exec_driver_sql(
            """CREATE VIRTUAL TABLE IF NOT EXISTS papers_fts USING fts5(
                title, authors, abstract, keywords, content='papers', content_rowid='id'
            )"""
        )
        await conn.exec_driver_sql(
            """CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                content, content='paper_chunks', content_rowid='id'
            )"""
        )
        await conn.exec_driver_sql(
            """CREATE VIRTUAL TABLE IF NOT EXISTS annotations_fts USING fts5(
                content, content='annotations', content_rowid='id'
            )"""
        )
