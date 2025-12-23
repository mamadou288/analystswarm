"""API routes for analyst swarm."""
import logging
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from app.schemas import AnalysisResponse, HealthResponse, ErrorResponse
from core.orchestrator import orchestrator
from core.storage import storage_manager
from config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(status="healthy")


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_csv(file: UploadFile = File(...)):
    """Analyze uploaded CSV file.
    
    Args:
        file: CSV file to analyze
        
    Returns:
        Analysis results
    """
    logger.info(f"Received analysis request for file: {file.filename}")
    
    # Validate file type
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only CSV files are supported."
        )
    
    # Validate file size
    file_content = await file.read()
    file_size_mb = len(file_content) / (1024 * 1024)
    
    if file_size_mb > settings.max_file_size_mb:
        raise HTTPException(
            status_code=413,
            detail=f"File size ({file_size_mb:.2f} MB) exceeds maximum allowed size of {settings.max_file_size_mb} MB."
        )
    
    # Reset file position
    await file.seek(0)
    
    try:
        # Run analysis pipeline
        state = await orchestrator.run(file)
        
        # Convert to response format
        response = _state_to_response(state)
        
        logger.info(f"Analysis complete. Run ID: {state.run_id}")
        return response
        
    except ValueError as e:
        # Validation errors (400)
        logger.warning(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    
    except Exception as e:
        # Internal errors (500)
        logger.error(f"Analysis failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="An error occurred during analysis. Please try again."
        )


@router.get("/runs/{run_id}", response_model=AnalysisResponse)
async def get_run(run_id: str):
    """Get analysis results by run ID.
    
    Args:
        run_id: Unique run identifier
        
    Returns:
        Analysis results
    """
    logger.info(f"Fetching results for run: {run_id}")
    
    # Load state from storage
    state = storage_manager.load_state(run_id)
    
    if state is None:
        raise HTTPException(
            status_code=404,
            detail=f"Run ID '{run_id}' not found."
        )
    
    # Convert to response format
    response = _state_to_response(state)
    
    return response


@router.get("/runs", response_model=list[str])
async def list_runs():
    """List all available run IDs.
    
    Returns:
        List of run IDs
    """
    runs = storage_manager.list_runs()
    return runs


def _state_to_response(state) -> AnalysisResponse:
    """Convert AnalysisState to AnalysisResponse.
    
    Args:
        state: Analysis state
        
    Returns:
        API response
    """
    from app.schemas import (
        QualityResponseData,
        EDAResponseData,
        InsightResponseData,
        ChartResponseData
    )
    
    # Quality data
    quality_data = None
    if state.quality_report:
        qr = state.quality_report
        quality_data = QualityResponseData(
            score=qr.overall_score,
            missing_summary=qr.missing_summary,
            duplicate_info=qr.duplicate_info,
            issues=[issue.model_dump() for issue in qr.issues]
        )
    
    # EDA data
    eda_data = None
    if state.eda_results:
        eda = state.eda_results
        eda_data = EDAResponseData(
            numeric_summary=[ns.model_dump() for ns in eda.numeric_summary],
            categorical_summary=[cs.model_dump() for cs in eda.categorical_summary],
            correlations=[c.model_dump() for c in eda.correlations],
            patterns=eda.patterns
        )
    
    # Insights
    insights = []
    if state.insights_results and state.insights_results.insights:
        insights = [
            InsightResponseData(
                observation=i.observation,
                implication=i.implication,
                confidence=i.confidence,
                related_columns=i.related_columns
            )
            for i in state.insights_results.insights
        ]
    
    # Charts
    charts = []
    if state.viz_results and state.viz_results.charts:
        charts = [
            ChartResponseData(
                chart_id=c.chart_id,
                title=c.title,
                chart_type=c.chart_type,
                library=c.library,
                rationale=c.rationale,
                code=c.code,
                image_path=c.image_path,
                columns_used=c.columns_used
            )
            for c in state.viz_results.charts
        ]
    
    # Summary
    summary = ""
    if state.narrative:
        summary = state.narrative.summary
    
    # Markdown report
    report_markdown = None
    if state.narrative:
        report_markdown = state.narrative.full_markdown
    
    # Logs
    logs = [log.model_dump() for log in state.logs]
    
    return AnalysisResponse(
        run_id=state.run_id,
        status=state.status,
        created_at=state.created_at,
        summary=summary,
        quality=quality_data,
        eda=eda_data,
        insights=insights,
        charts=charts,
        report_markdown=report_markdown,
        logs=logs,
        error=state.error
    )

