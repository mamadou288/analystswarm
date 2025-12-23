"""Storage management for analysis artifacts."""
import json
from pathlib import Path
from typing import Optional
import logging
from core.state import AnalysisState
from config import settings

logger = logging.getLogger(__name__)


class StorageManager:
    """Manages saving and loading of analysis artifacts."""
    
    def __init__(self, base_path: Optional[Path] = None):
        """Initialize storage manager.
        
        Args:
            base_path: Base path for artifacts. Defaults to settings.artifacts_path.
        """
        self.base_path = base_path or settings.artifacts_path
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def get_run_path(self, run_id: str) -> Path:
        """Get the directory path for a specific run.
        
        Args:
            run_id: Unique run identifier
            
        Returns:
            Path to run directory
        """
        return self.base_path / run_id
    
    def create_run_directory(self, run_id: str) -> Path:
        """Create directory structure for a run.
        
        Args:
            run_id: Unique run identifier
            
        Returns:
            Path to run directory
        """
        run_path = self.get_run_path(run_id)
        run_path.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        (run_path / "charts").mkdir(exist_ok=True)
        (run_path / "data").mkdir(exist_ok=True)
        
        logger.info(f"Created run directory: {run_path}")
        return run_path
    
    def save_state(self, state: AnalysisState) -> Path:
        """Save complete analysis state to disk.
        
        Args:
            state: Analysis state to save
            
        Returns:
            Path to saved state file
        """
        run_path = self.create_run_directory(state.run_id)
        state_file = run_path / "state.json"
        
        # Convert to dict and save
        state_dict = state.model_dump(mode='json')
        
        with open(state_file, 'w', encoding='utf-8') as f:
            json.dump(state_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved state to: {state_file}")
        return state_file
    
    def load_state(self, run_id: str) -> Optional[AnalysisState]:
        """Load analysis state from disk.
        
        Args:
            run_id: Unique run identifier
            
        Returns:
            Analysis state or None if not found
        """
        run_path = self.get_run_path(run_id)
        state_file = run_path / "state.json"
        
        if not state_file.exists():
            logger.warning(f"State file not found: {state_file}")
            return None
        
        try:
            with open(state_file, 'r', encoding='utf-8') as f:
                state_dict = json.load(f)
            
            state = AnalysisState(**state_dict)
            logger.info(f"Loaded state from: {state_file}")
            return state
        except Exception as e:
            logger.error(f"Error loading state: {e}")
            return None
    
    def save_markdown_report(self, run_id: str, markdown_content: str) -> Path:
        """Save markdown report to disk.
        
        Args:
            run_id: Unique run identifier
            markdown_content: Markdown content to save
            
        Returns:
            Path to saved report file
        """
        run_path = self.get_run_path(run_id)
        report_file = run_path / "report.md"
        
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        logger.info(f"Saved markdown report to: {report_file}")
        return report_file
    
    def save_data_sample(self, run_id: str, data: list[dict], filename: str = "sample.json") -> Path:
        """Save data sample to disk.
        
        Args:
            run_id: Unique run identifier
            data: Data to save
            filename: Name of the file
            
        Returns:
            Path to saved data file
        """
        run_path = self.get_run_path(run_id)
        data_file = run_path / "data" / filename
        
        with open(data_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Saved data sample to: {data_file}")
        return data_file
    
    def get_chart_path(self, run_id: str, chart_id: str) -> Path:
        """Get path for a chart image.
        
        Args:
            run_id: Unique run identifier
            chart_id: Chart identifier
            
        Returns:
            Path where chart should be saved
        """
        run_path = self.get_run_path(run_id)
        return run_path / "charts" / f"{chart_id}.png"
    
    def run_exists(self, run_id: str) -> bool:
        """Check if a run exists.
        
        Args:
            run_id: Unique run identifier
            
        Returns:
            True if run exists, False otherwise
        """
        return (self.get_run_path(run_id) / "state.json").exists()
    
    def list_runs(self) -> list[str]:
        """List all available run IDs.
        
        Returns:
            List of run IDs
        """
        if not self.base_path.exists():
            return []
        
        runs = []
        for item in self.base_path.iterdir():
            if item.is_dir() and (item / "state.json").exists():
                runs.append(item.name)
        
        return sorted(runs, reverse=True)  # Most recent first


# Global storage manager instance
storage_manager = StorageManager()

