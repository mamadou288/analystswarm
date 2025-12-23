# Analyst Swarm - Multi-Agent Data Analysis System

A production-ready multi-agent system that automatically analyzes CSV files through specialized agents, providing comprehensive data quality reports, exploratory analysis, AI-powered insights, visualizations, and executive narratives.

## Features

- **Automated Analysis Pipeline**: 6 specialized agents working in sequence
- **Data Quality Assessment**: Missing values, duplicates, type issues, outliers
- **Exploratory Data Analysis**: Statistical summaries, correlations, patterns
- **AI-Powered Insights**: GPT-4-powered insight and hypothesis generation
- **Auto-Generated Visualizations**: Multiple chart types using matplotlib, seaborn, and plotly
- **Executive Narratives**: Business-friendly summaries and recommendations
- **RESTful API**: FastAPI-based endpoints for easy integration
- **Artifact Storage**: Complete analysis results saved locally

## Architecture

```
analystswarm/
├── app/
│   ├── main.py              # FastAPI application
│   ├── routes.py            # API endpoints
│   └── schemas.py           # Request/response models
├── core/
│   ├── orchestrator.py      # Agent coordination
│   ├── state.py             # Shared state schema
│   ├── storage.py           # Artifact management
│   └── llm.py               # OpenAI wrapper
├── agents/
│   ├── ingest.py            # CSV loading & validation
│   ├── quality.py           # Data quality assessment
│   ├── eda.py               # Exploratory analysis
│   ├── insights.py          # AI-powered insights
│   ├── viz.py               # Visualization generation
│   └── narrative.py         # Executive summaries
├── artifacts/               # Saved analysis results
├── tests/                   # Comprehensive test suite
├── config.py                # Configuration management
└── requirements.txt         # Dependencies

```

## Quick Start

### 1. Installation

```bash
# Clone the repository
git clone <repository-url>
cd analystswarm

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Edit `.env` and add your OpenAI API key:

```
OPENAI_API_KEY=your_openai_api_key_here
```

### 3. Run the Server

```bash
# Development mode with auto-reload
uvicorn app.main:app --reload

# Production mode
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

### 4. Analyze a CSV File

```bash
# Using curl
curl -X POST -F "file=@your_data.csv" http://localhost:8000/analyze

# Using Python requests
import requests

with open('your_data.csv', 'rb') as f:
    response = requests.post('http://localhost:8000/analyze', files={'file': f})
    result = response.json()
    print(f"Analysis complete! Run ID: {result['run_id']}")
```

## API Endpoints

### POST /analyze

Upload and analyze a CSV file.

**Request:**
- `file`: CSV file (multipart/form-data)

**Response:**
```json
{
  "run_id": "uuid",
  "status": "completed",
  "summary": "Executive summary of findings...",
  "quality": {
    "score": 85.5,
    "missing_summary": {...},
    "duplicate_info": {...}
  },
  "eda": {
    "numeric_summary": [...],
    "categorical_summary": [...],
    "correlations": [...]
  },
  "insights": [
    {
      "observation": "...",
      "implication": "...",
      "confidence": "high"
    }
  ],
  "charts": [
    {
      "title": "...",
      "chart_type": "histogram",
      "code": "...",
      "image_path": "..."
    }
  ],
  "report_markdown": "# Full Report...",
  "logs": [...]
}
```

### GET /runs/{run_id}

Retrieve results of a previous analysis.

**Response:** Same as POST /analyze

### GET /runs

List all available run IDs.

**Response:** `["run-id-1", "run-id-2", ...]`

### GET /health

Health check endpoint.

**Response:** `{"status": "healthy", "version": "1.0.0"}`

## Agent Pipeline

The system executes 6 agents sequentially:

1. **IngestAgent**: Loads CSV, validates format, detects encoding, extracts schema
2. **QualityAgent**: Assesses data quality, finds missing values, duplicates, outliers
3. **EDAAgent**: Computes statistics, correlations, identifies patterns
4. **InsightAgent**: Uses GPT-4 to generate insights and hypotheses
5. **VizAgent**: Creates 5-8 visualizations based on data characteristics
6. **NarrativeAgent**: Generates executive summary and recommendations

## Configuration Options

Edit `config.py` or set environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | Required | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model for insights |
| `MAX_FILE_SIZE_MB` | `20` | Max upload size |
| `MAX_ROWS` | `100000` | Max rows to process |
| `MAX_COLUMNS` | `200` | Max columns allowed |
| `MIN_ROWS` | `3` | Min rows required |
| `ARTIFACTS_PATH` | `artifacts` | Storage directory |

## Testing

Run the test suite:

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=app --cov=core --cov=agents

# Run specific test file
pytest tests/test_agents.py -v
```

## Example Use Cases

### Data Science Workflow
```python
import requests

# Quick data quality check
response = requests.post('http://localhost:8000/analyze', 
                        files={'file': open('survey_data.csv', 'rb')})
result = response.json()

if result['quality']['score'] < 80:
    print("Data quality issues detected:")
    for issue in result['quality']['issues']:
        print(f"  - {issue['description']}")
```

### Automated Reporting
```python
# Generate weekly reports
files = ['sales_week1.csv', 'sales_week2.csv', 'sales_week3.csv']

for file in files:
    response = requests.post('http://localhost:8000/analyze',
                           files={'file': open(file, 'rb')})
    
    # Extract markdown report
    report = response.json()['report_markdown']
    
    # Save or email report
    with open(f'report_{file}.md', 'w') as f:
        f.write(report)
```

## Limitations & Considerations

- **File Size**: Limited to 20MB and 100k rows for MVP
- **Processing Time**: 30-60 seconds for typical datasets
- **LLM Costs**: Uses OpenAI API (approximately $0.01-0.05 per analysis)
- **Storage**: Local file-based storage (suitable for MVP, not for production scale)
- **Concurrent Requests**: Not optimized for high concurrency

## Development

### Project Structure

- `app/`: FastAPI application and routing
- `core/`: Core functionality (orchestration, state, storage, LLM)
- `agents/`: Independent agent modules
- `tests/`: Unit and integration tests
- `artifacts/`: Analysis results (gitignored)

### Adding New Agents

1. Create agent file in `agents/`
2. Implement `process(state: AnalysisState) -> AnalysisState`
3. Add to orchestrator in `core/orchestrator.py`
4. Write tests in `tests/test_agents.py`

### Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## License

MIT License

## Support

For issues and questions:
- GitHub Issues: <repository-url>/issues
- Documentation: See `/docs` endpoint when server is running

## Roadmap

Future enhancements:
- [ ] CriticAgent for quality control
- [ ] Async agent execution
- [ ] Database storage (PostgreSQL)
- [ ] Streaming responses
- [ ] Multi-file analysis
- [ ] Advanced ML anomaly detection
- [ ] Interactive web dashboard
- [ ] Docker containerization
- [ ] Kubernetes deployment

