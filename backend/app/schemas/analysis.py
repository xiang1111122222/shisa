from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class EvidenceItem(BaseModel):
    text: str
    page: int
    chunk_index: int


class OneSentenceSummary(BaseModel):
    summary: str
    evidence: list[EvidenceItem] = []


class BackgroundAnalysis(BaseModel):
    research_field: str = ""
    existing_research: str = ""
    research_gap: str = ""
    research_question: str = ""
    evidence: list[EvidenceItem] = []


class TheoryAnalysis(BaseModel):
    theories: list[dict] = []  # [{name, source, definition, application}]
    evidence: list[EvidenceItem] = []
    inferred: bool = False


class MethodAnalysis(BaseModel):
    design: str = ""
    data_source: str = ""
    sample_size: str = ""
    variables: list[dict] = []  # [{name, type, role}]
    statistical_model: str = ""
    evidence: list[EvidenceItem] = []


class FindingsAnalysis(BaseModel):
    key_findings: list[str] = []
    theoretical_contributions: list[str] = []
    practical_value: list[str] = []
    limitations: list[str] = []
    evidence: list[EvidenceItem] = []


from typing import Optional


class AnalysisResponse(BaseModel):
    id: str
    paper_id: str
    type: str
    content: dict
    evidence: list
    model: str
    insufficient: bool = False
    error: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
