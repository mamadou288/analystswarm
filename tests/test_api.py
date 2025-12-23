"""API endpoint tests."""
import pytest
import pandas as pd
from io import BytesIO
from httpx import AsyncClient
from fastapi.testclient import TestClient
from app.main import app
from unittest.mock import patch, Mock


client = TestClient(app)


class TestHealthEndpoint:
    """Tests for health endpoint."""
    
    def test_health_check(self):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "available_agents" in data


class TestAnalyzeEndpoint:
    """Tests for analyze endpoint."""
    
    @patch('app.routes.orchestrator.run')
    def test_analyze_valid_csv(self, mock_orchestrator, sample_csv_data):
        """Test analyze endpoint with valid CSV."""
        # Mock orchestrator response
        from core.state import AnalysisState
        mock_state = AnalysisState()
        mock_state.status = "completed"
        mock_orchestrator.return_value = mock_state
        
        # Create CSV file
        csv_buffer = BytesIO()
        sample_csv_data.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        files = {"file": ("test.csv", csv_buffer, "text/csv")}
        response = client.post("/analyze", files=files)
        
        assert response.status_code == 200
        data = response.json()
        assert "run_id" in data
        assert data["status"] == "completed"
    
    def test_analyze_non_csv_file(self):
        """Test analyze endpoint with non-CSV file."""
        files = {"file": ("test.txt", b"not a csv", "text/plain")}
        response = client.post("/analyze", files=files)
        
        assert response.status_code == 400
        assert "CSV" in response.json()["detail"]
    
    def test_analyze_missing_file(self):
        """Test analyze endpoint without file."""
        response = client.post("/analyze")
        
        assert response.status_code == 422  # Validation error


class TestRunsEndpoint:
    """Tests for runs endpoints."""
    
    @patch('app.routes.storage_manager.load_state')
    def test_get_run_existing(self, mock_storage):
        """Test getting existing run."""
        from core.state import AnalysisState
        mock_state = AnalysisState()
        mock_state.run_id = "test-run-id"
        mock_storage.return_value = mock_state
        
        response = client.get("/runs/test-run-id")
        
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == "test-run-id"
    
    @patch('app.routes.storage_manager.load_state')
    def test_get_run_not_found(self, mock_storage):
        """Test getting non-existent run."""
        mock_storage.return_value = None
        
        response = client.get("/runs/nonexistent")
        
        assert response.status_code == 404
    
    @patch('app.routes.storage_manager.list_runs')
    def test_list_runs(self, mock_storage):
        """Test listing runs."""
        mock_storage.return_value = ["run1", "run2", "run3"]
        
        response = client.get("/runs")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        assert "run1" in data

