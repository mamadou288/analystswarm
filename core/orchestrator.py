"""Orchestrator for coordinating agent execution."""
import logging
import time
from fastapi import UploadFile
from core.state import AnalysisState
from core.storage import storage_manager
from agents.ingest import ingest_agent
from agents.quality import quality_agent
from agents.eda import eda_agent
from agents.insights import insight_agent
from agents.viz import viz_agent
from agents.narrative import narrative_agent

logger = logging.getLogger(__name__)


class Orchestrator:
    """Coordinates execution of analysis agents."""
    
    def __init__(self):
        """Initialize orchestrator."""
        self.agents = [
            ("IngestAgent", ingest_agent),
            ("QualityAgent", quality_agent),
            ("EDAAgent", eda_agent),
            ("InsightAgent", insight_agent),
            ("VizAgent", viz_agent),
            ("NarrativeAgent", narrative_agent),
        ]
        logger.info("Initialized Orchestrator with 6 agents")
    
    async def run(self, file: UploadFile) -> AnalysisState:
        """Run full analysis pipeline.
        
        Args:
            file: Uploaded CSV file
            
        Returns:
            Complete analysis state
        """
        overall_start = time.time()
        
        # Initialize state
        state = AnalysisState()
        state.status = "processing"
        state.add_log("Orchestrator", "INFO", f"Starting analysis for: {file.filename}")
        
        # Create run directory
        storage_manager.create_run_directory(state.run_id)
        
        try:
            # Run ingest agent (special case - needs file)
            logger.info("Running IngestAgent")
            state = await ingest_agent.process(file, state)
            storage_manager.save_state(state)
            
            # Run remaining agents sequentially
            for agent_name, agent in self.agents[1:]:
                try:
                    logger.info(f"Running {agent_name}")
                    state = agent.process(state)
                    
                    # Save state after each major agent
                    storage_manager.save_state(state)
                    
                except Exception as e:
                    logger.error(f"{agent_name} failed: {e}", exc_info=True)
                    state.add_log(
                        "Orchestrator",
                        "ERROR",
                        f"{agent_name} failed: {str(e)}"
                    )
                    # Continue with next agent despite error
            
            # Mark as completed
            state.status = "completed"
            
            # Save final markdown report
            if state.narrative and state.narrative.full_markdown:
                storage_manager.save_markdown_report(
                    state.run_id,
                    state.narrative.full_markdown
                )
            
            # Save data sample
            if state.sample_data:
                storage_manager.save_data_sample(
                    state.run_id,
                    state.sample_data,
                    "sample.json"
                )
            
            # Calculate total execution time
            total_ms = (time.time() - overall_start) * 1000
            state.add_log(
                "Orchestrator",
                "INFO",
                f"Analysis complete in {total_ms:.0f}ms",
                execution_time_ms=total_ms
            )
            
            # Final save
            storage_manager.save_state(state)
            
            logger.info(f"Analysis complete. Run ID: {state.run_id}")
            return state
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            state.status = "failed"
            state.error = str(e)
            state.add_log("Orchestrator", "ERROR", f"Pipeline failed: {str(e)}")
            storage_manager.save_state(state)
            raise


# Global orchestrator instance
orchestrator = Orchestrator()

