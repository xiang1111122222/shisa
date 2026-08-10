import json
import logging
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.paper import Paper
from app.models.chunk import PaperChunk
from app.models.analysis import AIAnalysis
from app.schemas.tag import MatrixRequest, MatrixResponse
from app.services.ai_service import ai_service
from app.services.analysis_service import ANALYSIS_TYPES

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/matrix", tags=["Matrix"])

COLUMNS = ["paper_name", "research_topic", "theories", "methods",
           "variables", "key_findings", "limitations"]

MATRIX_PROMPT = """你是一位严谨的学术文献比较分析专家。请对以下多篇论文进行深入的矩阵对比分析。

对每篇论文，逐项填写：
- paper_name: 论文标题
- research_topic: 研究主题（用一两句中文准确概括，包含研究对象、问题或现象）
- theories: 理论基础（列出论文明确使用的理论框架，中文表述并括号标注英文原词）
- methods: 研究方法（研究设计、数据来源、样本、分析方式等，中文表述）
- variables: 研究变量（若论文明确涉及，列出核心变量；若为质性研究则概括关键分析维度）
- key_findings: 核心发现（提炼1-3条最重要的结论，中文表述）
- limitations: 研究局限（总结论文承认的局限或方法上的不足，中文表述）

最后填写 conclusion：用一段话（约150-250字）综合这几篇论文之间的共同主题、方法差异、理论脉络和整体研究启示。

严格要求：
1. 全部内容使用中文，英文术语第一次出现时在括号中标注原文。
2. 每项内容都必须来自论文原文，不得编造；论文确实未明确涉及时写"论文未明确涉及"。
3. 每个单元格都要有实质性内容，禁止留空、使用短横线或"n/a"。
4. 只输出一个 JSON 对象，格式为：{"rows": [每篇论文一个对象, 字段名与上面一致], "conclusion": "一段话"}
"""


def _extract_json(text: str) -> dict:
    """Robustly extract a JSON object from model output."""
    if not text:
        return {}
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        cleaned = []
        in_code = False
        for line in lines:
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                cleaned.append(line)
        text = "\n".join(cleaned).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass
    return {}


async def _paper_blocks(paper_ids: list[str], db: AsyncSession) -> list[dict]:
    """Load compact paper context blocks for the matrix prompt."""
    blocks = []
    for pid in paper_ids:
        result = await db.execute(select(Paper).where(Paper.id == pid))
        paper = result.scalar_one_or_none()
        if not paper:
            continue
        chunk_result = await db.execute(
            select(PaperChunk)
            .where(PaperChunk.paper_id == pid)
            .order_by(PaperChunk.chunk_index)
        )
        chunks = chunk_result.scalars().all()
        texts = [c.content for c in chunks if c.content]
        full_text = "\n\n".join(texts)
        # Include the most informative portions: beginning + middle + end
        if len(full_text) > 12000:
            third = len(full_text) // 3
            full_text = full_text[:5000] + "\n\n[中段]\n\n" + full_text[third:third + 4000] + "\n\n[结尾]\n\n" + full_text[-3000:]
        authors = ", ".join(a.get("name", "") for a in (paper.authors or []) if a.get("name"))
        blocks.append({
            "paper_id": pid,
            "title": paper.title or paper.file_name or "",
            "authors": authors,
            "year": paper.year or "",
            "journal": paper.journal or "",
            "content": full_text,
        })
    return blocks


async def _cached_analysis(db: AsyncSession, paper_id: str, atype: str) -> dict:
    result = await db.execute(
        select(AIAnalysis)
        .where(AIAnalysis.paper_id == paper_id, AIAnalysis.type == atype)
        .order_by(AIAnalysis.created_at.desc()).limit(1)
    )
    a = result.scalar_one_or_none()
    if a and a.content:
        return a.content
    return {}


def _fallback_rows(paper_ids: list[str], db: AsyncSession) -> list[dict]:
    """Build rows from cached per-paper analyses with correct field mapping."""
    import asyncio

    async def build():
        rows = []
        for pid in paper_ids:
            result = await db.execute(select(Paper).where(Paper.id == pid))
            paper = result.scalar_one_or_none()
            if not paper:
                continue
            analyses = {}
            for atype in ANALYSIS_TYPES:
                analyses[atype] = await _cached_analysis(db, pid, atype)

            theories_list = []
            for t in analyses.get("theory", {}).get("theories", []) or []:
                if isinstance(t, dict) and t.get("name"):
                    theories_list.append(t["name"])

            m = analyses.get("methods", {}) or {}
            methods_parts = []
            for key in ("research_design", "design", "data_source", "sample", "data_analysis", "statistical_model", "research_stages"):
                val = m.get(key) or ""
                if isinstance(val, str) and val.strip():
                    methods_parts.append(str(val).strip())
            methods_text = "; ".join(methods_parts)

            variables_list = []
            for v in m.get("variables", []) or []:
                if isinstance(v, dict) and v.get("name"):
                    variables_list.append(v["name"])
                elif isinstance(v, str) and v.strip():
                    variables_list.append(v.strip())
            variables_text = "; ".join(variables_list)

            f_analysis = analyses.get("findings", {}) or {}
            findings_list = []
            for f in f_analysis.get("key_findings", []) or []:
                if isinstance(f, dict):
                    val = f.get("finding") or f.get("text") or ""
                else:
                    val = str(f)
                if val:
                    findings_list.append(str(val).strip())
            limitations_list = []
            for l in f_analysis.get("limitations", []) or []:
                if isinstance(l, dict):
                    val = l.get("text") or l.get("limitation") or ""
                else:
                    val = str(l)
                if val:
                    limitations_list.append(str(val).strip())

            b = analyses.get("background", {}) or {}
            topic = (b.get("research_field") or "").strip()
            if not topic:
                topic = (b.get("research_question") or "").strip()
            summary = (analyses.get("one_summary", {}) or {}).get("summary", "") or ""
            if not topic and summary:
                topic = summary[:200]

            rows.append({
                "paper_id": pid,
                "paper_name": paper.title or paper.file_name or "",
                "authors": ", ".join(a.get("name", "") for a in (paper.authors or [])),
                "year": paper.year,
                "research_topic": topic,
                "theories": "; ".join(theories_list),
                "methods": methods_text,
                "variables": variables_text,
                "key_findings": "; ".join(findings_list[:3]),
                "limitations": "; ".join(limitations_list[:3]),
            })
        return rows

    return asyncio.run(build())


@router.post("/generate", response_model=MatrixResponse)
async def generate_matrix(data: MatrixRequest, db: AsyncSession = Depends(get_db)):
    if not data.paper_ids or len(data.paper_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 papers required")

    blocks = await _paper_blocks(data.paper_ids, db)
    if len(blocks) < 2:
        return MatrixResponse(columns=COLUMNS, rows=[], conclusion="所选论文不足，无法生成矩阵。")

    context_parts = []
    for b in blocks:
        context_parts.append(
            f"论文{blocks.index(b) + 1}：{b['title']}\n作者：{b['authors']}\n年份：{b['year']}\n期刊：{b['journal']}\n内容片段：\n{b['content'][:11000]}\n"
        )
    context = "\n\n".join(context_parts)

    conclusion = ""
    rows = []
    ai_success = False
    try:
        response = await ai_service.chat(
            [
                {"role": "system", "content": MATRIX_PROMPT},
                {"role": "user", "content": f"以下是需要分析的论文：\n\n{context}\n\n请输出完整的对比矩阵 JSON。"},
            ],
            max_tokens=8000,
            temperature=0.3,
        )
        parsed = _extract_json(response)
        if parsed and isinstance(parsed.get("rows"), list) and parsed["rows"]:
            ai_success = True
            conclusion = str(parsed.get("conclusion") or "").strip()
            seen_ids = {b["paper_id"] for b in blocks}
            for item in parsed["rows"]:
                if not isinstance(item, dict):
                    continue
                row = {
                    "paper_name": str(item.get("paper_name") or "").strip() or blocks[0]["title"],
                    "research_topic": str(item.get("research_topic") or "").strip(),
                    "theories": str(item.get("theories") or "").strip(),
                    "methods": str(item.get("methods") or "").strip(),
                    "variables": str(item.get("variables") or "").strip(),
                    "key_findings": str(item.get("key_findings") or "").strip(),
                    "limitations": str(item.get("limitations") or "").strip(),
                }
                # Find matching paper for author/year fallback
                for b in blocks:
                    if item.get("paper_name") and (item["paper_name"] in b["title"] or b["title"] in item["paper_name"]):
                        row["paper_id"] = b["paper_id"]
                        row["authors"] = b["authors"]
                        row["year"] = b["year"]
                        break
                else:
                    row["paper_id"] = ""
                    row["authors"] = ""
                    row["year"] = ""
                rows.append(row)
    except Exception as e:
        logger.error(f"Matrix AI generation failed: {e}")

    if not ai_success:
        rows = _fallback_rows(data.paper_ids, db)
        if not conclusion:
            conclusion = "所选论文的详细 AI 分析尚未生成，矩阵基于已有分析结果汇总。请稍后重试以获取更完整的对比结论。"

    return MatrixResponse(columns=COLUMNS, rows=rows, conclusion=conclusion)