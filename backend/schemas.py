from typing import Optional, Literal
from pydantic import BaseModel, Field

class SearchPlan(BaseModel):
    queries: list[str] = Field(description="2 concise web search queries")

class BrowserAction(BaseModel):
    action: Literal["click", "fill", "scroll", "extract"]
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
    is_directory_page: bool = Field(description="True ONLY if page is a list/directory of multiple companies like Clutch/GoodFirms")
    companies: list[CompanyInfo] = Field(default_factory=list)

class CategoryStat(BaseModel):
    category: str
    count: int

class ExecutiveReport(BaseModel):
    title: str
    executive_summary: str
    category_breakdown: list[CategoryStat]
    key_findings: list[str]
    recommendations: list[str]