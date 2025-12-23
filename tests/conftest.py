"""Shared fixtures for tests."""
import pytest
import pandas as pd
from pathlib import Path
from core.state import AnalysisState
from unittest.mock import Mock, AsyncMock


@pytest.fixture
def sample_csv_data():
    """Sample CSV data for testing."""
    return pd.DataFrame({
        'age': [25, 30, 35, 40, 45, 50, 55, 60, 65, 70],
        'income': [50000, 60000, 70000, 80000, 90000, 100000, 110000, 120000, 130000, 140000],
        'category': ['A', 'B', 'A', 'B', 'A', 'B', 'A', 'B', 'A', 'B'],
        'score': [85.5, 90.2, 88.7, 92.1, 87.3, 91.5, 89.8, 93.2, 86.5, 94.0]
    })


@pytest.fixture
def sample_csv_with_issues():
    """Sample CSV with quality issues."""
    return pd.DataFrame({
        'id': [1, 2, 3, 4, 5, 5, 7, 8, 9, 10],  # Duplicate ID
        'value': [10, None, 30, None, 50, 60, 70, None, 90, 100],  # Missing values
        'text': ['a', 'b', 'c', 'c', 'e', 'e', 'g', 'h', 'i', 'j']
    })


@pytest.fixture
def analysis_state(sample_csv_data):
    """Analysis state with sample data."""
    state = AnalysisState()
    state.raw_data = sample_csv_data.to_dict(orient='records')
    state.sample_data = sample_csv_data.head(5).to_dict(orient='records')
    return state


@pytest.fixture
def mock_llm_response():
    """Mock LLM response for insights."""
    return {
        "insights": [
            {
                "observation": "Strong positive correlation between age and income",
                "implication": "Older individuals tend to have higher incomes",
                "confidence": "high",
                "related_columns": ["age", "income"]
            }
        ],
        "hypotheses": [
            {
                "statement": "Income increases linearly with age",
                "test_approach": "Linear regression analysis",
                "related_columns": ["age", "income"]
            }
        ],
        "recommended_analyses": [
            "Segment analysis by category",
            "Time series analysis if temporal data available"
        ]
    }


@pytest.fixture
def temp_artifacts_dir(tmp_path):
    """Temporary artifacts directory for testing."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    return artifacts_dir

