from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str = "default"
    kenya_legal_mode: bool = True
    strict_mode: bool = True


class Source(BaseModel):
    id: str
    title: str
    url: str
    snippet: str = ""
    text: str = ""
    score: float = 0.0
    quality_score: float = 0.0
    quality_label: str = ""
    source_type: str = ""
    authority_level: str = ""
    trust_reasons: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    selected: bool = False
    rejection_reason: str = ""


class EvidenceCard(BaseModel):
    source_id: str
    title: str
    url: str
    excerpt: str
    domain: str
    quality_score: float = 0.0
    quality_label: str = ""
    source_type: str = ""
    authority_level: str = ""
    trust_reasons: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    # Extended fields for resilient architecture
    basis_role: str = "weak_or_unverified"
    can_support_legal_claim: bool = False
    can_support_context: bool = True
    fallback_only: bool = True
    readability_status: str = "unreadable"
    relevance_score: float = 0.0
    supports_gaps: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    extraction_method: str = ""
