"""Shared state schema for analysis pipeline."""
from pydantic import BaseModel, Field
from typing import Any, Optional
from datetime import datetime
from uuid import uuid4


class ColumnSchema(BaseModel):
    """Schema for a single column."""
    name: str
    dtype: str
    non_null_count: int
    null_count: int
    sample_values: list[Any] = Field(default_factory=list)


class DataSchema(BaseModel):
    """Schema information for the dataset."""
    num_rows: int
    num_columns: int
    columns: list[ColumnSchema]
    memory_usage_mb: float
    dtypes_summary: dict[str, int] = Field(default_factory=dict)


class QualityIssue(BaseModel):
    """A single data quality issue."""
    severity: str  # "critical", "warning", "info"
    column: Optional[str] = None
    issue_type: str
    description: str
    affected_rows: Optional[int] = None


class QualityReport(BaseModel):
    """Data quality assessment results."""
    overall_score: float  # 0-100
    missing_summary: dict[str, Any] = Field(default_factory=dict)
    duplicate_info: dict[str, Any] = Field(default_factory=dict)
    type_issues: list[dict[str, Any]] = Field(default_factory=list)
    outliers: dict[str, list[float]] = Field(default_factory=dict)
    issues: list[QualityIssue] = Field(default_factory=list)


class NumericSummary(BaseModel):
    """Summary statistics for numeric columns."""
    column: str
    count: int
    mean: float
    std: float
    min: float
    q25: float
    median: float
    q75: float
    max: float
    skewness: Optional[float] = None
    kurtosis: Optional[float] = None


class CategoricalSummary(BaseModel):
    """Summary for categorical columns."""
    column: str
    unique_count: int
    top_values: dict[str, int] = Field(default_factory=dict)
    mode: Optional[str] = None
    cardinality_ratio: float  # unique/total


class CorrelationPair(BaseModel):
    """Correlation between two variables."""
    var1: str
    var2: str
    correlation: float
    method: str = "pearson"


class EDAResults(BaseModel):
    """Exploratory data analysis results."""
    numeric_summary: list[NumericSummary] = Field(default_factory=list)
    categorical_summary: list[CategoricalSummary] = Field(default_factory=list)
    correlations: list[CorrelationPair] = Field(default_factory=list)
    high_cardinality_columns: list[str] = Field(default_factory=list)
    constant_columns: list[str] = Field(default_factory=list)
    date_columns: list[str] = Field(default_factory=list)
    patterns: list[str] = Field(default_factory=list)


class Insight(BaseModel):
    """A single insight from the data."""
    observation: str
    implication: str
    confidence: str = "medium"  # "low", "medium", "high"
    related_columns: list[str] = Field(default_factory=list)


class Hypothesis(BaseModel):
    """A testable hypothesis."""
    statement: str
    test_approach: str
    related_columns: list[str] = Field(default_factory=list)


class InsightsResults(BaseModel):
    """Insights and hypotheses generated from analysis."""
    insights: list[Insight] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    recommended_analyses: list[str] = Field(default_factory=list)


class ChartSpec(BaseModel):
    """Specification for a visualization."""
    chart_id: str
    title: str
    chart_type: str
    library: str  # "matplotlib", "seaborn", "plotly"
    rationale: str
    code: str
    image_path: Optional[str] = None
    columns_used: list[str] = Field(default_factory=list)


class VizResults(BaseModel):
    """Visualization results."""
    charts: list[ChartSpec] = Field(default_factory=list)
    failed_charts: list[dict[str, str]] = Field(default_factory=list)


class NarrativeReport(BaseModel):
    """Executive narrative report."""
    summary: str
    key_findings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    full_markdown: str = ""


class LogEntry(BaseModel):
    """A single log entry."""
    timestamp: datetime = Field(default_factory=datetime.now)
    agent: str
    level: str  # "INFO", "WARNING", "ERROR"
    message: str
    execution_time_ms: Optional[float] = None


class AnalysisState(BaseModel):
    """Complete state for an analysis run."""
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=datetime.now)
    
    # Raw data (stored as JSON-serializable format)
    raw_data: Optional[list[dict[str, Any]]] = None
    sample_data: Optional[list[dict[str, Any]]] = None
    
    # Schema
    schema: Optional[DataSchema] = None
    
    # Agent results
    quality_report: Optional[QualityReport] = None
    eda_results: Optional[EDAResults] = None
    insights_results: Optional[InsightsResults] = None
    viz_results: Optional[VizResults] = None
    narrative: Optional[NarrativeReport] = None
    
    # Logs
    logs: list[LogEntry] = Field(default_factory=list)
    
    # Status
    status: str = "initialized"  # "initialized", "processing", "completed", "failed"
    error: Optional[str] = None
    
    def add_log(self, agent: str, level: str, message: str, execution_time_ms: Optional[float] = None):
        """Add a log entry."""
        self.logs.append(LogEntry(
            agent=agent,
            level=level,
            message=message,
            execution_time_ms=execution_time_ms
        ))
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

