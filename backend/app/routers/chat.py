"""
Chat (AI Q&A) routes: single-paper QA, summarization, translation, multi-paper chat.
"""
import logging
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.database import get_db
from app.models.chat import ChatMessage
from app.models.paper import Paper
from app.models.chunk import PaperChunk
from app.schemas.chat import (
    ChatRequest, ChatResponse, MultiPaperChatRequest, CitationItem,
    SummaryRequest, SummaryResponse, TranslateRequest, TranslateResponse,
    ChatHistoryResponse,
)
from app.services.ai_service import ai_service, EVIDENCE_FIRST_PROMPT, build_rag_context
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post("/ask", response_model=ChatResponse)
async def ask_question(data: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Ask a question about a paper, page, or selected text."""
    if not data.paper_id and not data.selected_text:
        raise HTTPException(status_code=400, detail="Either paper_id or selected_text is required")
    
    # Detect translation request
    is_translation = any(kw in data.message.lower() for kw in ["translate", "translation", "chinese", "中文", "翻译"])
    
    # Get relevant context
    context = ""
    citations = []
    
    if data.selected_text:
        context = f"The user selected the following text from the paper:\n{data.selected_text}"
        citations.append(CitationItem(
            paper_id=data.paper_id or "",
            text=data.selected_text[:200],
            page=data.page or 0,
        ))
    
    if data.paper_id:
        if is_translation:
            # For translation: get ALL chunks directly from DB
            result = await db.execute(
                select(PaperChunk).where(PaperChunk.paper_id == data.paper_id)
                .order_by(PaperChunk.chunk_index)
            )
            all_chunks = result.scalars().all()
            if all_chunks:
                combined = []
                for c in all_chunks:
                    combined.append(c.content)
                    citations.append(CitationItem(
                        paper_id=data.paper_id,
                        text=c.content[:200],
                        page=c.page_start,
                    ))
                context = "\n\n".join(combined)
                # Truncate if too long (leave room for translation output)
                if len(context) > 60000:
                    context = context[:60000] + "\n\n[...truncated...]"
        else:
            chunks = await rag_service.search(db, data.message, paper_id=data.paper_id, top_k=5)
            if chunks:
                context = build_rag_context(chunks)
                for c in chunks:
                    citations.append(CitationItem(
                        paper_id=c["paper_id"],
                        text=c["content"][:200],
                        page=c.get("page_start", 0),
                    ))
            else:
                result = await db.execute(
                    select(PaperChunk).where(PaperChunk.paper_id == data.paper_id)
                    .order_by(PaperChunk.chunk_index).limit(5)
                )
                chunks = result.scalars().all()
                if chunks:
                    chunk_dicts = [
                        {"content": c.content, "page_start": c.page_start, "page_end": c.page_end}
                        for c in chunks
                    ]
                    context = build_rag_context(chunk_dicts)
    
    if not context:
        context = "(No specific paper content available for this question.)"
    
    if is_translation:
        system_prompt = """You are a professional academic translator. Translate ENTIRE paper to Chinese.

RULES:
1. Translate every sentence. Do NOT skip or summarize.
2. Start directly with the paper. NO greeting or commentary.
3. NO asterisks, dashes, or decorative symbols.
4. Plain text. Section headers as plain text.
5. Chinese with English terms in parentheses only first time.
6. Keep all citations, statistics, variable names.
7. Complete academic Chinese. Translate all sections.
"""
    else:
        system_prompt = """You are a knowledgeable research assistant. Answer naturally based on the paper text.

Guidelines:
Write in natural, conversational academic tone.
If the paper doesn't discuss something, say so honestly.
Instead of citing after every sentence, write coherent paragraphs.
Add ONE brief source note at the end.
When discussing specific data, mention the page naturally.
Avoid decorative symbols like --- and ***. Use **bold** for key terms instead.
Keep it clean and readable.
"""
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"以下是论文内容：\n{context}\n\n问题：{data.message}"},
    ]
    
    try:
        if is_translation:
            answer = await ai_service.chat(messages, max_tokens=8192)
        else:
            answer = await ai_service.chat(messages)
    except Exception as e:
        logger.error(f"AI chat error: {e}")
        answer = f"AI service error: {str(e)}"
    
    # Save messages
    msg_id = str(uuid.uuid4())
    user_msg = ChatMessage(
        id=str(uuid.uuid4()),
        paper_id=data.paper_id,
        session_id=data.session_id,
        role="user",
        content=data.message,
    )
    assist_msg = ChatMessage(
        id=msg_id,
        paper_id=data.paper_id,
        session_id=data.session_id,
        role="assistant",
        content=answer,
        citations=[c.model_dump() for c in citations],
    )
    db.add_all([user_msg, assist_msg])
    await db.commit()
    
    return ChatResponse(
        id=msg_id,
        role="assistant",
        content=answer,
        citations=citations,
        created_at=datetime.utcnow(),
    )


@router.post("/summarize", response_model=SummaryResponse)
async def summarize_text(data: SummaryRequest, db: AsyncSession = Depends(get_db)):
    """Summarize a specific page, section, or selected text."""
    context = ""
    if data.selected_text:
        context = data.selected_text
    elif data.page and data.paper_id:
        result = await db.execute(
            select(PaperChunk).where(
                PaperChunk.paper_id == data.paper_id,
                PaperChunk.page_start <= data.page,
                PaperChunk.page_end >= data.page,
            )
        )
        chunks = result.scalars().all()
        if chunks:
            context = "\n".join(c.content for c in chunks[:3])
    elif data.section and data.paper_id:
        result = await db.execute(
            select(PaperChunk).where(
                PaperChunk.paper_id == data.paper_id,
                PaperChunk.section.ilike(f"%{data.section}%"),
            )
        )
        chunks = result.scalars().all()
        if chunks:
            context = "\n".join(c.content for c in chunks[:3])
    
    if not context:
        return SummaryResponse(summary="No content to summarize.", key_points=[])
    
    prompt = EVIDENCE_FIRST_PROMPT + f"""
Summarize the following academic text. Extract:
1. Core argument/main finding
2. Key points (as a list)

Text: {context}

Provide your response as JSON with "summary" and "key_points" fields.
"""
    
    try:
        result_data = await ai_service.chat_json([
            {"role": "system", "content": prompt},
        ])
        return SummaryResponse(
            summary=result_data.get("summary", ""),
            key_points=result_data.get("key_points", []),
        )
    except Exception as e:
        return SummaryResponse(summary=f"Error: {str(e)}", key_points=[])


@router.post("/translate", response_model=TranslateResponse)
async def translate_text(data: TranslateRequest):
    """Translate academic text while preserving terminology."""
    target = data.target_lang if data.target_lang in ("zh", "en") else "zh"
    
    prompt = f"""You are a professional academic translator specializing in social sciences and humanities. Translate the following academic text to {target}.

Translation guidelines:
1. Maintain strict academic rigor - every technical term, statistical value, citation, and proper noun must be preserved accurately
2. For tables and figures: describe their content in parentheses like (Table 1 shows... / Figure 2 illustrates...)
3. Sentence structure: translate into natural {target} academic writing, not word-for-word
4. Terminology: first occurrence: Chinese (English original), subsequent: Chinese only
5. Fluency: the translation should read like it was originally written in {target} by a scholar
6. Completeness: do not skip any content, even seemingly minor details

Original text:
{data.text}

Respond with JSON:
- "translation": the complete, fluent academic translation
- "terms": list of key terms as [{{"original": "...", "translated": "..."}}]
"""
    
    try:
        result_data = await ai_service.chat_json([
            {"role": "system", "content": prompt},
        ])
        translation = result_data.get("translation", "")
        terms_raw = result_data.get("terms", [])
        terms = [{"original": t[0], "translated": t[1]} if isinstance(t, list) and len(t) >= 2 else t for t in terms_raw]
        if not translation:
            translation = await ai_service.chat([
                {"role": "system", "content": "You are a professional translator. Translate the following academic text to Chinese naturally and accurately."},
                {"role": "user", "content": f"Translate to Chinese:\n{data.text}"},
            ])
        return TranslateResponse(translation=translation, original=data.text, terms=terms)
    except Exception as e:
        try:
            fallback = await ai_service.chat([
                {"role": "system", "content": "You are a professional translator. Translate the following academic text to Chinese naturally and accurately."},
                {"role": "user", "content": f"Translate to Chinese:\n{data.text}"},
            ])
            return TranslateResponse(translation=fallback, original=data.text, terms=[])
        except:
            return TranslateResponse(translation=f"Translation error: {str(e)}", original=data.text)


@router.post("/multi-paper", response_model=ChatResponse)
async def multi_paper_chat(data: MultiPaperChatRequest, db: AsyncSession = Depends(get_db)):
    """Ask a question across multiple papers."""
    if not data.paper_ids:
        raise HTTPException(status_code=400, detail="At least one paper_id is required")
    
    all_context = []
    citations = []
    
    for pid in data.paper_ids:
        chunks = await rag_service.search(db, data.message, paper_id=pid, top_k=3)
        if chunks:
            context = build_rag_context(chunks)
            all_context.append(f"\n[Paper: {pid}]\n{context}")
            for c in chunks:
                citations.append(CitationItem(
                    paper_id=pid,
                    text=c["content"][:200],
                    page=c.get("page_start", 0),
                ))
        else:
            # Get paper title
            paper_result = await db.execute(select(Paper).where(Paper.id == pid))
            paper = paper_result.scalar_one_or_none()
            title = paper.title if paper else pid
            
            result = await db.execute(
                select(PaperChunk).where(PaperChunk.paper_id == pid)
                .order_by(PaperChunk.chunk_index).limit(3)
            )
            chunks = result.scalars().all()
            if chunks:
                txt = "\n".join(c.content for c in chunks)
                all_context.append(f"\n[Paper: {title}]\n{txt}")
    
    context_str = "\n\n".join(all_context) if all_context else "(No content available)"
    
    system_prompt = """Answer across multiple papers naturally. Mention papers conversationally, like "Smith's study" or "the liminal space paper." At the end, add a brief note: (Sources: Paper A title, Paper B title). Highlight any conflicts between papers.
"""
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"以下是多篇论文内容：\n{context_str}\n\n问题：{data.message}"},
    ]
    
    try:
        if is_translation:
            answer = await ai_service.chat(messages, max_tokens=8192)
        else:
            answer = await ai_service.chat(messages)
    except Exception as e:
        answer = f"AI service error: {str(e)}"
    
    msg_id = str(uuid.uuid4())
    assist_msg = ChatMessage(
        id=msg_id,
        session_id=data.session_id,
        role="assistant",
        content=answer,
        citations=[c.model_dump() for c in citations],
    )
    db.add(assist_msg)
    await db.commit()
    
    return ChatResponse(
        id=msg_id,
        role="assistant",
        content=answer,
        citations=citations,
        created_at=datetime.utcnow(),
    )


@router.get("/history", response_model=ChatHistoryResponse)
async def chat_history(
    paper_id: str = "",
    session_id: str = "default",
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    query = select(ChatMessage).where(ChatMessage.session_id == session_id)
    if paper_id:
        query = query.where(ChatMessage.paper_id == paper_id)
    query = query.order_by(desc(ChatMessage.created_at)).limit(limit)
    
    result = await db.execute(query)
    messages = reversed(result.scalars().all())  # Oldest first
    
    items = []
    for m in messages:
        items.append(ChatResponse(
            id=m.id,
            role=m.role,
            content=m.content,
            citations=[CitationItem(**c) for c in (m.citations or [])],
            created_at=m.created_at,
        ))
    
    return ChatHistoryResponse(messages=items, total=len(items))




@router.post("/translate-paper", response_model=ChatResponse)
async def translate_paper(data: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Dedicated endpoint for full paper translation. Gets ALL chunks and translates."""
    if not data.paper_id:
        raise HTTPException(status_code=400, detail="paper_id required")
    
    # Get ALL chunks from DB
    result = await db.execute(
        select(PaperChunk).where(PaperChunk.paper_id == data.paper_id)
        .order_by(PaperChunk.chunk_index)
    )
    all_chunks = result.scalars().all()
    
    if not all_chunks:
        return ChatResponse(id=str(uuid.uuid4()), role="assistant", 
            content="No paper content found for translation.",
            citations=[], created_at=datetime.utcnow())
    
    # Concatenate all chunks into full text
    full_text = "\n\n".join(c.content for c in all_chunks)
    if len(full_text) > 50000:
        full_text = full_text[:50000]
    
    prompt = """You are a professional academic translator. Translate the ENTIRE paper below into FLUENT, WELL-STRUCTURED Chinese.

STRICT FORMAT:
1. Translate every paragraph completely.
2. Structure with Chinese headers like 摘要, 1. 引言, 2. 文献综述, 2.1 Methods etc.
3. Body text: fluent paragraphs, NOT bullet points or lists.
4. Technical terms: Chinese（English）first time, Chinese only after.
5. Keep ALL statistics, p-values, beta, citations intact.
6. Skip page numbers and formatting artifacts.
7. Page markers: Insert 【第x页】 at the start of each page's translation content (where x is the PDF page number).
8. NO asterisks *, dashes ---, or decorative symbols.
9. Tables: （表1显示...）, Figures: （图1说明...）
10. Must read like a well-written Chinese academic paper, not machine translation.
11. Headings: use clear heading formatting with 摘要, 1. 引言, 2. 文献综述, 2.1 Methods etc. DO NOT use # characters.
"""
    
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"TRANSLATE THIS ENTIRE PAPER TO CHINESE. DO NOT SKIP ANYTHING:\n\n{full_text}"},
    ]
    
    try:
        answer = await ai_service.chat(messages, max_tokens=8192, temperature=0.1)
    except Exception as e:
        answer = f"Translation error: {e}"
    
    citations = [{"paper_id": data.paper_id, "text": full_text[:200], "page": 0}]
    return ChatResponse(
        id=str(uuid.uuid4()), role="assistant", content=answer,
        citations=citations, created_at=datetime.utcnow(),
    )


@router.post("/page-reading", response_model=ChatResponse)
async def page_reading(data: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Generate reading assistant content for a specific page."""
    if not data.paper_id:
        raise HTTPException(status_code=400, detail="paper_id required")
    page = data.page or 1
    
    # Get chunk for this page
    result = await db.execute(
        select(PaperChunk).where(PaperChunk.paper_id == data.paper_id, PaperChunk.page_start <= page, PaperChunk.page_end >= page)
        .order_by(PaperChunk.chunk_index).limit(3)
    )
    chunks = result.scalars().all()
    
    if not chunks:
        return ChatResponse(id=str(uuid.uuid4()), role="assistant",
            content=f"【第{page}页】暂无内容", citations=[], created_at=datetime.utcnow())
    
    page_text = "\n\n".join(c.content for c in chunks)
    
    prompt = f"""You are an AI reading assistant. Analyze page {page} of this paper.

Provide in Chinese:
【中文翻译】Full Chinese translation of this page only
【重点内容】Key content and main points on this page
【研究方法】Research methods mentioned (if any)
【主要结论】Main conclusions (if any)  
【专业术语】Technical terms with English in parentheses
【阅读建议】Reading tips for this page

Rules: Chinese only, English terms in parentheses. If a section has no content, write "（本页未涉及）"
"""
    
    try:
        answer = await ai_service.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Page {page} content:\n{page_text}"},
        ], max_tokens=4096, temperature=0.3)
    except Exception as e:
        answer = f"Error: {e}"
    
    msg_id = str(uuid.uuid4())
    return ChatResponse(id=msg_id, role="assistant", content=answer,
        citations=[], created_at=datetime.utcnow())

@router.post("/reading-assist", response_model=ChatResponse)
async def reading_assist(data: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Generate AI reading assistance for a paper."""
    if not data.paper_id:
        raise HTTPException(status_code=400, detail="paper_id is required")
    
    prompt = """You are an AI reading assistant for academic papers. Your task is to read the paper thoroughly, understand it, and produce a structured analysis with DIRECT QUOTES from the paper.

Output format - use ONLY these sections, no extra text:

【研究目的】2-3句话说明研究目的和核心问题。在关键陈述后标注【原文: "直接引用论文原文"】

【核心方法】说明研究方法、数据来源、样本等。在关键陈述后标注【原文: "直接引用论文原文"】

【关键发现】列出最重要的发现（每条一行）。每条发现必须附带【原文: "直接引用证明该发现的论文原文"】

【重要结论】主要结论和贡献。附带【原文: "直接引用论文原文"】

【图表说明】表格/图表的内容和意义

【专业术语】关键术语的中英对照解释

Rules:
- For English papers: output in Chinese with English terms in parentheses
- Each section MUST include direct quotes from the paper marked as 【原文: "quote"】
- Quotes must be verbatim from the paper text
- Use 【】 for section headers and 【原文:】 for quotes
"""
    
    context = ""
    citations = []
    try:
        from app.services.rag_service import rag_service
        chunks = await rag_service.search(db, "research purpose methods findings conclusion", paper_id=data.paper_id, top_k=8)
        if chunks:
            from app.services.ai_service import build_rag_context
            context = build_rag_context(chunks)
            for c in chunks:
                citations.append({"text": c["content"][:200], "page": c.get("page_start", 0)})
    except:
        pass
    
    if not context:
        from app.models.chunk import PaperChunk
        from sqlalchemy import select
        result = await db.execute(select(PaperChunk).where(PaperChunk.paper_id == data.paper_id).order_by(PaperChunk.chunk_index).limit(8))
        chunks_list = result.scalars().all()
        if chunks_list:
            chunk_dicts = [{"content": c.content, "page_start": c.page_start} for c in chunks_list]
            from app.services.ai_service import build_rag_context
            context = build_rag_context(chunk_dicts)
    
    if not context:
        context = "(Paper content not available)"
    
    prompt_content = f"Paper content:\n{context}\n\nProvide structured reading guide in Chinese."
    
    try:
        from app.services.ai_service import ai_service
        answer = await ai_service.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": prompt_content},
        ], temperature=0.3)
    except Exception as e:
        answer = f"Error: {e}"
    
    import uuid
    msg_id = str(uuid.uuid4())
    from datetime import datetime
    return ChatResponse(
        id=msg_id, role="assistant", content=answer,
        citations=[{"paper_id": data.paper_id, "text": c.get("text",""), "page": c.get("page",0)} for c in citations],
        created_at=datetime.utcnow(),
    )

@router.delete("/history")
async def clear_history(session_id: str = "default", db: AsyncSession = Depends(get_db)):
    from sqlalchemy import delete
    await db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
    await db.commit()
    return {"message": "Chat history cleared"}
