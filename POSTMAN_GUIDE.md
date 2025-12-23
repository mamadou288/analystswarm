# Postman Setup Guide for Analyst Swarm API

## Quick Import

**Option 1: Import Collection File**
1. Open Postman
2. Click "Import" (top left)
3. Select `postman_collection.json`
4. Done! All endpoints ready to use

**Option 2: Manual Setup**

Base URL: `http://localhost:8000`

---

## Endpoints

### 1. Health Check ✅
**GET** `http://localhost:8000/health`

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "available_agents": [
    "IngestAgent",
    "QualityAgent",
    "EDAAgent",
    "InsightAgent",
    "VizAgent",
    "NarrativeAgent"
  ]
}
```

---

### 2. Analyze CSV File 📊
**POST** `http://localhost:8000/analyze`

**Setup in Postman:**
1. Method: `POST`
2. URL: `http://localhost:8000/analyze`
3. Go to **Body** tab
4. Select **form-data**
5. Add key: `file` (change type to **File**)
6. Click "Select Files" and choose a CSV file

**Test Files Available:**
- `tests/fixtures/clean_data.csv` (perfect data)
- `tests/fixtures/missing_values.csv` (has missing data)
- `tests/fixtures/duplicates.csv` (has duplicates)

**Response (200 OK):**
```json
{
  "run_id": "abc-123-def-456",
  "status": "completed",
  "created_at": "2024-12-23T18:00:00",
  "summary": "Executive summary of findings...",
  "quality": {
    "score": 92.5,
    "missing_summary": {
      "total_missing_cells": 5,
      "overall_missing_pct": 2.5,
      "columns_with_missing": {}
    },
    "duplicate_info": {
      "full_duplicates_count": 0,
      "duplicate_percentage": 0
    },
    "issues": []
  },
  "eda": {
    "numeric_summary": [
      {
        "column": "age",
        "count": 10,
        "mean": 47.5,
        "std": 15.8,
        "min": 25,
        "median": 47.5,
        "max": 70
      }
    ],
    "categorical_summary": [],
    "correlations": [
      {
        "var1": "age",
        "var2": "income",
        "correlation": 0.98,
        "method": "pearson"
      }
    ],
    "patterns": []
  },
  "insights": [
    {
      "observation": "Strong positive correlation between age and income",
      "implication": "Older individuals tend to have higher incomes",
      "confidence": "high",
      "related_columns": ["age", "income"]
    }
  ],
  "charts": [
    {
      "chart_id": "chart_1",
      "title": "Distribution of age",
      "chart_type": "histogram",
      "library": "seaborn",
      "rationale": "Shows the distribution of age values",
      "code": "import seaborn as sns...",
      "image_path": "artifacts/abc-123/charts/chart_1.png",
      "columns_used": ["age"]
    }
  ],
  "report_markdown": "# Full Report...",
  "logs": [],
  "error": null
}
```

**Error Responses:**

**400 Bad Request** (Invalid file):
```json
{
  "detail": "Invalid file type. Only CSV files are supported."
}
```

**413 Payload Too Large** (File too big):
```json
{
  "detail": "File size (25.5 MB) exceeds maximum allowed size of 20 MB."
}
```

**422 Unprocessable Entity** (Validation error):
```json
{
  "error": "Validation Error",
  "details": []
}
```

---

### 3. Get Analysis by Run ID 🔍
**GET** `http://localhost:8000/runs/{run_id}`

**Setup in Postman:**
1. Method: `GET`
2. URL: `http://localhost:8000/runs/abc-123-def-456`
3. Replace `abc-123-def-456` with actual run_id from analyze response

**Response:** Same as Analyze CSV endpoint

**Error Response (404):**
```json
{
  "detail": "Run ID 'xyz' not found."
}
```

---

### 4. List All Runs 📋
**GET** `http://localhost:8000/runs`

**Response:**
```json
[
  "abc-123-def-456",
  "xyz-789-ghi-012",
  "def-456-jkl-345"
]
```

---

## Testing Workflow in Postman

### Step 1: Health Check
1. Send **GET** to `/health`
2. Verify you get `"status": "healthy"`

### Step 2: Analyze a CSV
1. Send **POST** to `/analyze` with a CSV file
2. Copy the `run_id` from response
3. Check the `status` is `"completed"`
4. Explore `quality`, `insights`, `charts`

### Step 3: Retrieve Analysis
1. Send **GET** to `/runs/{run_id}` using the copied run_id
2. Verify you get the same data

### Step 4: List All
1. Send **GET** to `/runs`
2. See all your previous analysis run IDs

---

## Using Postman Variables

After analyzing a file, save the run_id:

1. Go to **Tests** tab in the Analyze request
2. Add this script:
```javascript
pm.test("Status is completed", function () {
    var jsonData = pm.response.json();
    pm.expect(jsonData.status).to.eql("completed");
    pm.collectionVariables.set("run_id", jsonData.run_id);
});
```

3. Now you can use `{{run_id}}` in other requests!

---

## cURL Commands (Alternative)

### Health Check
```bash
curl http://localhost:8000/health
```

### Analyze CSV
```bash
curl -X POST -F "file=@tests/fixtures/clean_data.csv" http://localhost:8000/analyze
```

### Get Run
```bash
curl http://localhost:8000/runs/YOUR_RUN_ID_HERE
```

### List Runs
```bash
curl http://localhost:8000/runs
```

---

## PowerShell Commands

### Health Check
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
```

### Analyze CSV
```powershell
$file = Get-Item "tests\fixtures\clean_data.csv"
$response = Invoke-RestMethod -Uri "http://localhost:8000/analyze" -Method Post -Form @{file=$file}
$response | ConvertTo-Json -Depth 10
```

### Get Run
```powershell
$runId = "your-run-id-here"
Invoke-RestMethod -Uri "http://localhost:8000/runs/$runId" -Method Get
```

---

## Troubleshooting

**Connection Refused:**
- Make sure server is running: `python run_server.py`
- Check server is on port 8000

**File Upload Issues:**
- Ensure file is CSV format
- Check file size < 20MB
- Verify file has at least 3 rows

**OpenAI Errors:**
- Check `.env` has valid `OPENAI_API_KEY`
- Ensure you have API credits

---

## Interactive API Documentation

FastAPI provides automatic interactive docs:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

These allow you to test endpoints directly in your browser!

