"""Request and response schemas for API."""
from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str = "1.0.0"
    available_agents: list[str] = Field(default_factory=lambda: [
        "IngestAgent",
        "QualityAgent",
        "EDAAgent",
        "InsightAgent",
        "VizAgent",
        "NarrativeAgent"
    ])


class QualityResponseData(BaseModel):
    """Quality assessment data in response."""
    score: float
    missing_summary: dict[str, Any]
    duplicate_info: dict[str, Any]
    issues: list[dict[str, Any]]


class EDAResponseData(BaseModel):
    """EDA data in response."""
    numeric_summary: list[dict[str, Any]]
    categorical_summary: list[dict[str, Any]]
    correlations: list[dict[str, Any]]
    patterns: list[str]


class InsightResponseData(BaseModel):
    """Insight data in response."""
    observation: str
    implication: str
    confidence: str
    related_columns: list[str]


class ChartResponseData(BaseModel):
    """Chart data in response."""
    chart_id: str
    title: str
    chart_type: str
    library: str
    rationale: str
    code: str
    image_path: Optional[str] = None
    columns_used: list[str]


class AnalysisResponse(BaseModel):
    """Complete analysis response."""
    run_id: str
    status: str
    created_at: datetime
    summary: str
    quality: Optional[QualityResponseData] = None
    eda: Optional[EDAResponseData] = None
    insights: list[InsightResponseData] = Field(default_factory=list)
    charts: list[ChartResponseData] = Field(default_factory=list)
    report_markdown: Optional[str] = None
    logs: list[dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None


class ErrorResponse(BaseModel):
    """Error response."""
    error: str
    message: str
    details: Optional[Any] = None

