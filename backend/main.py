import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.routers import papers, annotations, tags, analysis, chat, search, citations, matrix, research

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info('Starting up - initializing database...')
    await init_db()
    logger.info('Database initialized')
    yield
    logger.info('Shutting down...')


app = FastAPI(
    title='狮萨 AI 文献阅读与科研助手',
    description='AI-powered literature reading and research assistant platform',
    version='1.0.0',
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

import os
upload_dir = settings.upload_path
os.makedirs(upload_dir, exist_ok=True)
app.mount('/uploads', StaticFiles(directory=str(upload_dir)), name='uploads')

app.include_router(papers.router)
app.include_router(annotations.router)
app.include_router(tags.router)
app.include_router(analysis.router)
app.include_router(chat.router)
app.include_router(search.router)
app.include_router(citations.router)
app.include_router(matrix.router)
app.include_router(research.router)


@app.get('/api/health')
async def health_check():
    return {'status': 'ok', 'version': '1.0.0'}


if __name__ == '__main__':
    import uvicorn
    uvicorn.run('main:app', host='0.0.0.0', port=8000, reload=True)
