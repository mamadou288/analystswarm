"""Narrative agent for executive summary generation."""
import logging
import time
from core.state import AnalysisState, NarrativeReport
from core.llm import llm_client

logger = logging.getLogger(__name__)


class NarrativeAgent:
    """Agent responsible for generating executive narrative."""
    
    def __init__(self):
        """Initialize narrative agent."""
        logger.info("Initialized NarrativeAgent")
    
    def _build_context(self, state: AnalysisState) -> str:
        """Build context for narrative generation."""
        parts = []
        
        if state.schema:
            parts.append(f"Dataset: {state.schema.num_rows} rows × {state.schema.num_columns} columns")
        
        if state.quality_report:
            parts.append(f"Quality Score: {state.quality_report.overall_score}/100")
        
        if state.insights_results and state.insights_results.insights:
            parts.append("\nKey Insights:")
            for i, insight in enumerate(state.insights_results.insights[:5], 1):
                parts.append(f"{i}. {insight.observation}")
        
        if state.viz_results and state.viz_results.charts:
            parts.append(f"\nGenerated {len(state.viz_results.charts)} visualizations")
        
        return "\n".join(parts)
    
    def _generate_summary(self, state: AnalysisState) -> str:
        """Generate executive summary using LLM."""
        context = self._build_context(state)
        
        prompt = f"""Based on this data analysis, write a 2-3 paragraph executive summary.

{context}

The summary should:
- Overview the dataset and its characteristics
- Highlight key findings and insights
- Note any quality issues
- Be clear and actionable for business stakeholders
"""
        
        return llm_client.generate_text(
            prompt=prompt,
            system_message="You are an expert data analyst writing executive summaries.",
            temperature=0.7,
            max_tokens=800
        )
    
    def _extract_key_findings(self, state: AnalysisState) -> list[str]:
        """Extract key findings from insights."""
        findings = []
        
        if state.insights_results:
            for insight in state.insights_results.insights[:5]:
                findings.append(f"{insight.observation} - {insight.implication}")
        
        return findings
    
    def _identify_limitations(self, state: AnalysisState) -> list[str]:
        """Identify analysis limitations."""
        limitations = []
        
        if state.quality_report:
            qr = state.quality_report
            if qr.overall_score < 80:
                limitations.append(f"Data quality score is {qr.overall_score}/100")
            
            if qr.missing_summary.get('overall_missing_pct', 0) > 10:
                limitations.append(f"Dataset has {qr.missing_summary['overall_missing_pct']:.1f}% missing values")
            
            if qr.duplicate_info.get('full_duplicates_count', 0) > 0:
                limitations.append("Dataset contains duplicate rows")
        
        if state.schema and state.schema.num_rows < 1000:
            limitations.append("Small sample size may limit statistical significance")
        
        return limitations
    
    def _suggest_next_steps(self, state: AnalysisState) -> list[str]:
        """Suggest next analytical steps."""
        steps = []
        
        if state.insights_results and state.insights_results.hypotheses:
            steps.append("Test generated hypotheses with statistical methods")
        
        if state.insights_results and state.insights_results.recommended_analyses:
            steps.extend(state.insights_results.recommended_analyses[:3])
        
        if state.quality_report and state.quality_report.overall_score < 80:
            steps.append("Address data quality issues before deeper analysis")
        
        if not steps:
            steps = [
                "Validate findings with domain experts",
                "Collect additional data for identified gaps",
                "Build predictive models based on insights"
            ]
        
        return steps
    
    def _build_markdown_report(self, summary: str, findings: list[str], 
                               limitations: list[str], next_steps: list[str],
                               state: AnalysisState) -> str:
        """Build full markdown report."""
        lines = ["# Data Analysis Report\n"]
        
        lines.append("## Executive Summary\n")
        lines.append(summary + "\n")
        
        if findings:
            lines.append("## Key Findings\n")
            for finding in findings:
                lines.append(f"- {finding}")
            lines.append("")
        
        if state.quality_report:
            lines.append("## Data Quality\n")
            lines.append(f"**Overall Score:** {state.quality_report.overall_score}/100\n")
        
        if state.eda_results:
            lines.append("## Dataset Overview\n")
            if state.eda_results.numeric_summary:
                lines.append(f"- Numeric columns: {len(state.eda_results.numeric_summary)}")
            if state.eda_results.categorical_summary:
                lines.append(f"- Categorical columns: {len(state.eda_results.categorical_summary)}")
            if state.eda_results.correlations:
                lines.append(f"- Significant correlations: {len(state.eda_results.correlations)}")
            lines.append("")
        
        if limitations:
            lines.append("## Limitations\n")
            for limitation in limitations:
                lines.append(f"- {limitation}")
            lines.append("")
        
        if next_steps:
            lines.append("## Recommended Next Steps\n")
            for i, step in enumerate(next_steps, 1):
                lines.append(f"{i}. {step}")
            lines.append("")
        
        return "\n".join(lines)
    
    def process(self, state: AnalysisState) -> AnalysisState:
        """Generate executive narrative."""
        start_time = time.time()
        logger.info("Starting narrative generation")
        
        try:
            summary = self._generate_summary(state)
            findings = self._extract_key_findings(state)
            limitations = self._identify_limitations(state)
            next_steps = self._suggest_next_steps(state)
            
            markdown = self._build_markdown_report(
                summary, findings, limitations, next_steps, state
            )
            
            narrative = NarrativeReport(
                summary=summary,
                key_findings=findings,
                limitations=limitations,
                next_steps=next_steps,
                full_markdown=markdown
            )
            
            state.narrative = narrative
            
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log(
                "NarrativeAgent",
                "INFO",
                "Narrative generation complete",
                execution_time_ms=elapsed_ms
            )
            
            return state
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log("NarrativeAgent", "ERROR", f"Narrative generation failed: {str(e)}", execution_time_ms=elapsed_ms)
            logger.error(f"Narrative error: {e}", exc_info=True)
            
            state.narrative = NarrativeReport(
                summary="Analysis completed but narrative generation failed.",
                key_findings=[],
                limitations=[],
                next_steps=[]
            )
            
            return state


# Global agent instance
narrative_agent = NarrativeAgent()

