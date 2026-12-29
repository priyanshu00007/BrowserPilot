from typing import Optional, Literal
from pydantic import BaseModel, Field

class SearchPlan(BaseModel):
    queries: list[str] = Field(description="2 concise search queries")

class BrowserAction(BaseModel):
    action: Literal["click", "fill", "extract"]
    element_id: Optional[int] = Field(default=None)
    value: Optional[str] = Field(default=None)
    reason: str

class CompanyInfo(BaseModel):
    name: str
    website: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    category: Literal["SaaS", "AI/ML", "Mobile/Web Agency", "Enterprise IT", "Product", "Other"]

class ExtractionBatch(BaseModel):
    companies: list[CompanyInfo] = Field(
        default_factory=list,
        description="Up to 5 matching companies found on this page. Empty list if page is irrelevant.",
    )

class VerificationResult(BaseModel):
    is_valid: bool
    reason: str