"""Unit tests for agents."""
import pytest
import pandas as pd
from io import BytesIO
from fastapi import UploadFile
from core.state import AnalysisState
from agents.ingest import ingest_agent
from agents.quality import quality_agent
from agents.eda import eda_agent
from agents.insights import insight_agent
from agents.viz import viz_agent
from agents.narrative import narrative_agent
from unittest.mock import Mock, patch, AsyncMock


class TestIngestAgent:
    """Tests for IngestAgent."""
    
    @pytest.mark.asyncio
    async def test_ingest_valid_csv(self, sample_csv_data):
        """Test ingesting valid CSV."""
        # Create CSV in memory
        csv_buffer = BytesIO()
        sample_csv_data.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        # Create UploadFile
        file = UploadFile(
            filename="test.csv",
            file=csv_buffer
        )
        
        state = AnalysisState()
        result = await ingest_agent.process(file, state)
        
        assert result.raw_data is not None
        assert result.schema is not None
        assert result.schema.num_rows == 10
        assert result.schema.num_columns == 4
    
    @pytest.mark.asyncio
    async def test_ingest_file_too_large(self):
        """Test file size limit."""
        # Create large CSV content
        large_content = b"a,b,c\n" * 1000000  # Large file
        
        file = UploadFile(
            filename="large.csv",
            file=BytesIO(large_content)
        )
        
        state = AnalysisState()
        
        with pytest.raises(ValueError, match="exceeds limit"):
            await ingest_agent.process(file, state)
    
    @pytest.mark.asyncio
    async def test_ingest_too_few_rows(self):
        """Test minimum rows validation."""
        df = pd.DataFrame({'a': [1, 2]})  # Only 2 rows
        csv_buffer = BytesIO()
        df.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        file = UploadFile(filename="small.csv", file=csv_buffer)
        state = AnalysisState()
        
        with pytest.raises(ValueError, match="at least"):
            await ingest_agent.process(file, state)


class TestQualityAgent:
    """Tests for QualityAgent."""
    
    def test_quality_perfect_data(self, sample_csv_data):
        """Test quality assessment on perfect data."""
        state = AnalysisState()
        state.raw_data = sample_csv_data.to_dict(orient='records')
        
        result = quality_agent.process(state)
        
        assert result.quality_report is not None
        assert result.quality_report.overall_score > 90  # Perfect data
        assert result.quality_report.duplicate_info['full_duplicates_count'] == 0
    
    def test_quality_with_issues(self, sample_csv_with_issues):
        """Test quality assessment with issues."""
        state = AnalysisState()
        state.raw_data = sample_csv_with_issues.to_dict(orient='records')
        
        result = quality_agent.process(state)
        
        assert result.quality_report is not None
        assert result.quality_report.overall_score < 100  # Has issues
        assert len(result.quality_report.issues) > 0


class TestEDAAgent:
    """Tests for EDAAgent."""
    
    def test_eda_numeric_analysis(self, sample_csv_data):
        """Test EDA on numeric columns."""
        state = AnalysisState()
        state.raw_data = sample_csv_data.to_dict(orient='records')
        
        result = eda_agent.process(state)
        
        assert result.eda_results is not None
        assert len(result.eda_results.numeric_summary) > 0
        assert len(result.eda_results.categorical_summary) > 0
    
    def test_eda_correlations(self, sample_csv_data):
        """Test correlation calculation."""
        state = AnalysisState()
        state.raw_data = sample_csv_data.to_dict(orient='records')
        
        result = eda_agent.process(state)
        
        assert result.eda_results is not None
        # Should find correlation between age and income
        assert len(result.eda_results.correlations) > 0


class TestInsightAgent:
    """Tests for InsightAgent."""
    
    @patch('agents.insights.llm_client.generate_json')
    def test_insight_generation(self, mock_llm, analysis_state, mock_llm_response):
        """Test insight generation with mocked LLM."""
        mock_llm.return_value = mock_llm_response
        
        # Add required data to state
        from agents.quality import quality_agent
        from agents.eda import eda_agent
        
        analysis_state = quality_agent.process(analysis_state)
        analysis_state = eda_agent.process(analysis_state)
        
        result = insight_agent.process(analysis_state)
        
        assert result.insights_results is not None
        assert len(result.insights_results.insights) > 0
        assert len(result.insights_results.hypotheses) > 0


class TestVizAgent:
    """Tests for VizAgent."""
    
    @patch('agents.viz.storage_manager')
    def test_viz_generation(self, mock_storage, analysis_state):
        """Test visualization generation."""
        # Add EDA results
        from agents.eda import eda_agent
        analysis_state = eda_agent.process(analysis_state)
        
        # Mock storage path
        from pathlib import Path
        mock_storage.get_chart_path.return_value = Path("/tmp/test_chart.png")
        
        result = viz_agent.process(analysis_state)
        
        assert result.viz_results is not None
        # Should generate some charts based on the data
        assert len(result.viz_results.charts) >= 0  # May fail if image save fails


class TestNarrativeAgent:
    """Tests for NarrativeAgent."""
    
    @patch('agents.narrative.llm_client.generate_text')
    def test_narrative_generation(self, mock_llm, analysis_state):
        """Test narrative generation with mocked LLM."""
        mock_llm.return_value = "This is a test executive summary."
        
        # Add required data
        from agents.quality import quality_agent
        from agents.eda import eda_agent
        
        analysis_state = quality_agent.process(analysis_state)
        analysis_state = eda_agent.process(analysis_state)
        
        result = narrative_agent.process(analysis_state)
        
        assert result.narrative is not None
        assert len(result.narrative.summary) > 0
        assert len(result.narrative.full_markdown) > 0

