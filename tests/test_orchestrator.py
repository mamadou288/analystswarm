"""Integration tests for orchestrator."""
import pytest
import pandas as pd
from io import BytesIO
from fastapi import UploadFile
from core.orchestrator import orchestrator
from unittest.mock import patch, Mock


class TestOrchestrator:
    """Tests for Orchestrator."""
    
    @pytest.mark.asyncio
    @patch('agents.insights.llm_client.generate_json')
    @patch('agents.narrative.llm_client.generate_text')
    @patch('agents.viz.storage_manager')
    async def test_full_pipeline(self, mock_storage, mock_narrative_llm, mock_insight_llm, sample_csv_data):
        """Test complete analysis pipeline."""
        # Mock LLM responses
        mock_insight_llm.return_value = {
            "insights": [{
                "observation": "Test observation",
                "implication": "Test implication",
                "confidence": "high",
                "related_columns": []
            }],
            "hypotheses": [],
            "recommended_analyses": []
        }
        mock_narrative_llm.return_value = "Test executive summary"
        
        # Mock storage
        from pathlib import Path
        mock_storage.get_chart_path.return_value = Path("/tmp/chart.png")
        mock_storage.create_run_directory.return_value = Path("/tmp/test_run")
        mock_storage.save_state.return_value = None
        mock_storage.save_markdown_report.return_value = None
        mock_storage.save_data_sample.return_value = None
        
        # Create CSV file
        csv_buffer = BytesIO()
        sample_csv_data.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        file = UploadFile(filename="test.csv", file=csv_buffer)
        
        # Run pipeline
        result = await orchestrator.run(file)
        
        # Verify all stages completed
        assert result.status == "completed"
        assert result.raw_data is not None
        assert result.schema is not None
        assert result.quality_report is not None
        assert result.eda_results is not None
        assert result.insights_results is not None
        assert result.viz_results is not None
        assert result.narrative is not None
    
    @pytest.mark.asyncio
    async def test_pipeline_with_invalid_file(self):
        """Test pipeline with invalid CSV."""
        # Create invalid CSV content
        invalid_content = b"not,a,valid\ncsv"
        
        file = UploadFile(filename="invalid.csv", file=BytesIO(invalid_content))
        
        # Should raise error during ingestion
        with pytest.raises(Exception):
            await orchestrator.run(file)

