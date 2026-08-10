"""
AI service: OpenAI-compatible API client for LLM calls.
Handles chat completions and embeddings with configurable models/base URLs.
"""
import json
import logging
from typing import Optional
from openai import AsyncOpenAI
from app.config import settings

logger = logging.getLogger(__name__)


class AIService:
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )
        self.model = settings.openai_model
        self.embedding_model = settings.openai_embedding_model

    async def chat(self, messages: list[dict], temperature: float = 0.3, max_tokens: int = 4096, retry: int = 2) -> str:
        """Send a chat completion request with retry."""
        if not self.client.api_key or self.client.api_key == "sk-placeholder" or "placeholder" in str(self.client.api_key):
            return "AI 服务未配置。请设置有效的 OPENAI_API_KEY 环境变量才能使用 AI 分析功能。"
        last_error = None
        for attempt in range(retry):
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                return response.choices[0].message.content or ""
            except Exception as e:
                last_error = e
                if attempt < retry - 1:
                    import asyncio
                    wait = (attempt + 1) * 2
                    logger.warning(f"AI chat attempt {attempt+1} failed, retrying in {wait}s: {e}")
                    await asyncio.sleep(wait)
        logger.error(f"AI chat failed after {retry} attempts: {last_error}")
        raise last_error

    async def chat_json(self, messages: list[dict], temperature: float = 0.3) -> dict:
        """Request JSON response from the LLM."""
        messages_with_format = [
            *messages,
            {
                "role": "system",
                "content": "You must respond with valid JSON only. No markdown, no code fences, no explanation. "
                           "Output pure JSON that conforms to the requested schema."
            }
        ]
        content = await self.chat(messages_with_format, temperature=temperature)
        # Strip potential markdown fences
        content = content.strip()
        if content.startswith("```"):
            # Find the actual JSON content
            lines = content.split("\n")
            cleaned = []
            in_code = False
            for line in lines:
                if line.startswith("```"):
                    in_code = not in_code
                    continue
                if in_code:
                    cleaned.append(line)
            content = "\n".join(cleaned).strip()
        return json.loads(content)

    async def embed(self, text: str) -> list[float]:
        """Get embedding vector for text."""
        if not self.client.api_key or self.client.api_key == "sk-placeholder" or "placeholder" in str(self.client.api_key):
            raise ValueError("AI 服务未配置。请设置有效的 OPENAI_API_KEY。")
        response = await self.client.embeddings.create(
            model=self.embedding_model,
            input=text,
        )
        return response.data[0].embedding

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Get embedding vectors for multiple texts."""
        response = await self.client.embeddings.create(
            model=self.embedding_model,
            input=texts,
        )
        # Ensure results are in the same order as input
        indexed = {i: e.embedding for i, e in enumerate(response.data)}
        return [indexed[i] for i in range(len(texts))]

    async def is_available(self) -> bool:
        """Check if the AI service is reachable."""
        try:
            await self.client.models.list()
            return True
        except Exception:
            return False


# Singleton
ai_service = AIService()


def get_ai_service() -> AIService:
    return ai_service


# ---- System Prompts ----

EVIDENCE_FIRST_PROMPT = """
您是一位严谨的学术分析助手。请严格遵循以下原则：

重要规则：必须使用中文回答。即使论文内容是英文，也必须用中文进行分析和表述。英文术语首次出现时在括号中标注原文。

1. 所有分析必须基于论文原文，每项结论都要引用原文证据（含页码/章节）
2. 如果论文中没有明确说明，请如实标注 "论文未明确提及"——切勿自行推测或编造
3. 用学术语言表述，但表达要清晰直接，避免含糊其辞
4. 结构化输出，关键概念需提供定义和出处
5. 严格使用中文回答。对于英文论文，先用中文翻译/解释，然后在括号中标注英文原文。例如："互动仪式链（Interaction Ritual Chains，Collins，2004）"。所有分析内容必须中文为主，英文术语标注原文。
"""

ONE_SENTENCE_PROMPT = EVIDENCE_FIRST_PROMPT + """
任务：用一句话精炼概括整篇论文。这句话应当包含：
1. 研究问题/目的
2. 理论视角或研究方法
3. 核心发现或结论

要求：语言精炼、信息密度高，避免泛泛而谈。
必须提供 2-3 条关键原文证据支撑。

输出JSON格式：
{
  "summary": "一句话概括",
  "evidence": [{"text": "原文引用", "page": 页码, "chunk_index": 索引}]
}
"""

BACKGROUND_PROMPT = EVIDENCE_FIRST_PROMPT + """
任务：深入分析论文的研究背景与研究问题。

请提取以下内容（每项必须引用原文证据）：
- research_field: 论文所属的具体研究领域/学科方向
- existing_research: 已有研究的主要脉络、理论传统和关键发现
- research_gap: 作者指出的现有研究不足或空白——这是论文的核心创新点
- research_question: 论文试图回答的核心研究问题（一个或多个）

要求：不要简单复述摘要，要基于论文的Introduction/Literature Review内容进行归纳。
如果论文没有明确提出某方面，请如实标注"论文未明确提及"。

输出JSON格式，包含evidence数组。
"""

THEORY_PROMPT = EVIDENCE_FIRST_PROMPT + """
任务：系统分析论文所依赖的理论框架。

用中文回答，英文术语在括号中标注原文。

对于每一个理论，请提取：
- name: 理论名称（中英双语）
- source: 理论提出者及出处
- definition: 该理论的核心定义和关键概念，用学术语言准确表述
- application: 论文如何具体应用该理论？用于分析什么现象？在哪些章节使用？
- page_evidence: 该理论在论文中的具体页码/章节位置

要求：
1. 准确识别论文明确引用的理论，而不是猜测
2. 区分"明确引用"和"可推断的理论倾向"，后者需标注"（推断）"
3. 解释论文为何选择这些理论而非其他
4. 如果论文没有明确使用任何理论，请标注"论文未使用明确理论框架"并回答"inferred: true"

输出JSON格式，包含theories数组和evidence数组。
"""

METHODS_PROMPT = EVIDENCE_FIRST_PROMPT + """
任务：详细分析论文的研究方法。

用中文回答，英文术语在括号中标注原文。

请提取以下内容：
- research_design: 研究设计类型（如质性研究/量化研究/混合方法/实验研究/案例研究等）
- data_source: 数据来源（如访谈/问卷/实验/二手数据/文本分析等），描述具体过程
- sample: 样本信息（样本量、特征、抽样方式）
- data_analysis: 数据分析方法（如主题分析/回归分析/内容分析/统计检验等）
- research_stages: 研究实施的阶段或步骤

要求：
1. 如果论文是质性研究（如访谈、田野调查），重点描述访谈对象、访谈过程、数据分析方法
2. 如果论文是量化研究（如问卷、实验），重点描述样本量、变量操作化、统计模型
3. 必须引用原文证据，说明来源于哪一章/哪一节
4. 如果论文未明确说明某方面，请如实标注 "n/a" 并注明原因

输出JSON格式，包含evidence数组。
"""

FINDINGS_PROMPT = EVIDENCE_FIRST_PROMPT + """
任务：归纳论文的核心发现、学术贡献与局限。

用中文回答，英文术语在括号中标注原文。

请提取以下内容：

key_findings: 最重要的研究发现（3-5条），按重要性排序
- 每条结论必须直接引用原文证据
- 区分"描述性发现"和"解释性发现"
- 如果涉及变量关系，明确说明方向（正/负/无相关）

theoretical_contributions: 理论贡献
- 对现有理论的补充、修正或挑战
- 新概念、新框架的提出
- 经验证据对理论的检验

practical_value: 实践价值
- 对政策、实践、行业的具体启示
- 可操作的建议或应用方向

limitations: 研究局限
- 作者明确承认的局限
- 方法论局限（样本、方法、测量等）
- 如果论文未明确讨论局限，请标注"论文未系统讨论研究局限"

要求：
1. 务必区分"论文作者的观点"和"你推断的内容"
2. 对每项发现标注其在论文中的位置（章节/页码）

输出JSON格式，包含evidence数组。
"""



def get_analysis_prompt(analysis_type: str) -> str:
    prompts = {
        "one_summary": ONE_SENTENCE_PROMPT,
        "background": BACKGROUND_PROMPT,
        "theory": THEORY_PROMPT,
        "methods": METHODS_PROMPT,
        "findings": FINDINGS_PROMPT,
    }
    return prompts.get(analysis_type, ONE_SENTENCE_PROMPT)


def build_rag_context(chunks: list[dict]) -> str:
    """Build context string from retrieved chunks for the prompt."""
    parts = []
    for i, chunk in enumerate(chunks):
        parts.append(f"[Source {i} | Page {chunk.get('page_start', '?')}-{chunk.get('page_end', '?')}]:\n{chunk['content']}")
    return "\n\n".join(parts)
