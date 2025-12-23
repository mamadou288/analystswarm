"""Insights agent for LLM-powered insight generation."""
import logging
import time
import json
from core.state import AnalysisState, InsightsResults, Insight, Hypothesis
from core.llm import llm_client

logger = logging.getLogger(__name__)


class InsightAgent:
    """Agent responsible for generating insights using LLM."""
    
    def __init__(self):
        """Initialize insight agent."""
        logger.info("Initialized InsightAgent")
    
    def _build_context_summary(self, state: AnalysisState) -> str:
        """Build concise context summary for LLM.
        
        Args:
            state: Analysis state
            
        Returns:
            Context summary string
        """
        parts = []
        
        # Dataset overview
        if state.schema:
            parts.append(f"Dataset: {state.schema.num_rows} rows × {state.schema.num_columns} columns")
            parts.append(f"Data types: {state.schema.dtypes_summary}")
        
        # Quality summary
        if state.quality_report:
            qr = state.quality_report
            parts.append(f"\nData Quality Score: {qr.overall_score:.1f}/100")
            
            if qr.missing_summary.get('overall_missing_pct', 0) > 5:
                parts.append(f"Missing data: {qr.missing_summary['overall_missing_pct']:.1f}%")
            
            if qr.duplicate_info.get('full_duplicates_count', 0) > 0:
                parts.append(f"Duplicate rows: {qr.duplicate_info['full_duplicates_count']}")
            
            # Top issues
            critical_issues = [i for i in qr.issues if i.severity == "critical"]
            if critical_issues:
                parts.append(f"\nCritical Issues ({len(critical_issues)}):")
                for issue in critical_issues[:3]:
                    parts.append(f"  - {issue.column}: {issue.description}")
        
        # EDA summary
        if state.eda_results:
            eda = state.eda_results
            
            # Numeric columns
            if eda.numeric_summary:
                parts.append(f"\nNumeric Columns ({len(eda.numeric_summary)}):")
                for ns in eda.numeric_summary[:5]:  # Top 5
                    parts.append(f"  - {ns.column}: mean={ns.mean:.2f}, std={ns.std:.2f}, range=[{ns.min:.2f}, {ns.max:.2f}]")
                    if ns.skewness and abs(ns.skewness) > 1:
                        parts.append(f"    Skewness: {ns.skewness:.2f} ({'right' if ns.skewness > 0 else 'left'} skewed)")
            
            # Categorical columns
            if eda.categorical_summary:
                parts.append(f"\nCategorical Columns ({len(eda.categorical_summary)}):")
                for cs in eda.categorical_summary[:5]:  # Top 5
                    parts.append(f"  - {cs.column}: {cs.unique_count} unique values")
                    if cs.top_values:
                        top_3 = list(cs.top_values.items())[:3]
                        parts.append(f"    Top values: {', '.join([f'{k}({v})' for k, v in top_3])}")
            
            # Correlations
            if eda.correlations:
                parts.append(f"\nSignificant Correlations ({len(eda.correlations)}):")
                for corr in eda.correlations[:5]:  # Top 5
                    parts.append(f"  - {corr.var1} ↔ {corr.var2}: {corr.correlation:.3f}")
            
            # Patterns
            if eda.patterns:
                parts.append(f"\nObserved Patterns:")
                for pattern in eda.patterns[:5]:
                    parts.append(f"  - {pattern}")
        
        return "\n".join(parts)
    
    def _build_prompt(self, context: str) -> str:
        """Build prompt for LLM.
        
        Args:
            context: Context summary
            
        Returns:
            Prompt string
        """
        prompt = f"""You are a data analyst. Based on the following data analysis summary, generate insights and hypotheses.

DATA ANALYSIS SUMMARY:
{context}

Generate a JSON response with the following structure:
{{
  "insights": [
    {{
      "observation": "Clear statement of what you observe in the data",
      "implication": "What this means or why it matters",
      "confidence": "high|medium|low",
      "related_columns": ["column1", "column2"]
    }}
  ],
  "hypotheses": [
    {{
      "statement": "A testable hypothesis about the data",
      "test_approach": "How this could be tested or validated",
      "related_columns": ["column1", "column2"]
    }}
  ],
  "recommended_analyses": [
    "Suggested next steps for deeper analysis"
  ]
}}

Generate 5-8 insights focusing on:
- Unusual patterns or distributions
- Strong relationships between variables
- Data quality concerns and their impact
- Business or domain implications
- Surprising or counterintuitive findings

Generate 3-5 hypotheses that are:
- Testable with the available data
- Relevant to understanding the dataset
- Actionable for further analysis

Include 3-5 recommended analyses for deeper investigation.
"""
        return prompt
    
    def _parse_llm_response(self, response: dict) -> InsightsResults:
        """Parse LLM response into InsightsResults.
        
        Args:
            response: LLM JSON response
            
        Returns:
            InsightsResults object
        """
        insights = []
        for item in response.get('insights', []):
            try:
                insight = Insight(
                    observation=item.get('observation', ''),
                    implication=item.get('implication', ''),
                    confidence=item.get('confidence', 'medium'),
                    related_columns=item.get('related_columns', [])
                )
                insights.append(insight)
            except Exception as e:
                logger.warning(f"Error parsing insight: {e}")
                continue
        
        hypotheses = []
        for item in response.get('hypotheses', []):
            try:
                hypothesis = Hypothesis(
                    statement=item.get('statement', ''),
                    test_approach=item.get('test_approach', ''),
                    related_columns=item.get('related_columns', [])
                )
                hypotheses.append(hypothesis)
            except Exception as e:
                logger.warning(f"Error parsing hypothesis: {e}")
                continue
        
        recommended_analyses = response.get('recommended_analyses', [])
        
        return InsightsResults(
            insights=insights,
            hypotheses=hypotheses,
            recommended_analyses=recommended_analyses
        )
    
    def process(self, state: AnalysisState) -> AnalysisState:
        """Generate insights using LLM.
        
        Args:
            state: Analysis state with quality and EDA results
            
        Returns:
            Updated analysis state
        """
        start_time = time.time()
        logger.info("Starting insight generation")
        
        try:
            # Build context summary
            context = self._build_context_summary(state)
            logger.debug(f"Context summary:\n{context}")
            
            # Build prompt
            prompt = self._build_prompt(context)
            
            # Call LLM
            system_message = "You are an expert data analyst who generates actionable insights from data analysis results. Always respond with valid JSON."
            
            response = llm_client.generate_json(
                prompt=prompt,
                system_message=system_message,
                temperature=0.7,
                max_tokens=2000
            )
            
            logger.debug(f"LLM response: {json.dumps(response, indent=2)}")
            
            # Parse response
            insights_results = self._parse_llm_response(response)
            
            state.insights_results = insights_results
            
            # Log results
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log(
                "InsightAgent",
                "INFO",
                f"Generated {len(insights_results.insights)} insights and {len(insights_results.hypotheses)} hypotheses",
                execution_time_ms=elapsed_ms
            )
            
            # Log top insights
            for i, insight in enumerate(insights_results.insights[:3], 1):
                state.add_log(
                    "InsightAgent",
                    "INFO",
                    f"Insight {i}: {insight.observation[:100]}"
                )
            
            return state
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            state.add_log("InsightAgent", "ERROR", f"Insight generation failed: {str(e)}", execution_time_ms=elapsed_ms)
            logger.error(f"Insight generation error: {e}", exc_info=True)
            
            # Create empty results to allow pipeline to continue
            state.insights_results = InsightsResults(
                insights=[],
                hypotheses=[],
                recommended_analyses=[]
            )
            
            return state


# Global agent instance
insight_agent = InsightAgent()

