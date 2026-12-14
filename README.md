# Resume Matcher

Resume Matcher is a Python application that compares a resume with a job description and calculates an ATS-style match score. It identifies matched and missing skills, highlights weak evidence, extracts key resume and job details, and provides gap suggestions.

The project includes:

- A Streamlit web interface
- A FastAPI backend
- PDF, DOCX, and UTF-8 TXT resume parsing
- Skill and key-point extraction
- Role presets for common positions
- JSON and text report downloads

## Features

- Upload a resume as PDF, DOCX, or TXT (maximum 5 MB)
- Paste a custom job description or select a role preset
- Choose a fresher or experienced target level
- View the ATS score and score breakdown
- Review exact and partial skill matches
- Identify required and preferred skill gaps
- Detect weak skill evidence
- Download the analysis as JSON or TXT

## Technology

- **Frontend:** Streamlit
- **Backend:** FastAPI
- **Resume parsing:** PyMuPDF, python-docx
- **Text processing:** spaCy
- **Fuzzy matching:** RapidFuzz
- **Skill matching:** pandas, scikit-learn
- **Testing:** pytest

## Project Structure

```text
Resume_Matcher/
├── api/
│   ├── main.py           # FastAPI application and endpoints
│   └── schemas.py        # API request and response models
├── app/
│   ├── streamlit_app.py  # Streamlit interface
│   ├── client.py         # FastAPI HTTP client
│   └── view_helpers.py   # Report formatting helpers
├── src/
│   ├── extractor.py      # Skill and key-point extraction
│   ├── matcher.py        # ATS scoring and gap analysis
│   ├── parser.py         # PDF and DOCX parsing
│   ├── parsers.py        # Upload validation and parsing
│   └── build_vocab.py    # Skills vocabulary generation
├── data/
│   ├── role_profiles.json
│   ├── skills_vocab.json
│   └── sample_jd.txt
├── tests/
├── requirements.txt
└── .gitignore
```

## Requirements

- Python 3.11 recommended
- pip
- Internet access for downloading spaCy dependencies

## Local Setup

Clone the repository:

```powershell
git clone https://github.com/Sekharkatakota/Resume_Matcher.git
cd Resume_Matcher
```

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install Python dependencies:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

## Run the Application

Start the FastAPI backend:

```powershell
uvicorn api.main:app --reload
```

The API is available at `http://localhost:8000`, with interactive documentation at `http://localhost:8000/docs`.

In a second terminal, activate the environment and start Streamlit:

```powershell
.venv\Scripts\Activate.ps1
streamlit run app/streamlit_app.py
```

Open the local Streamlit URL displayed in the terminal. The sidebar API URL should be `http://localhost:8000` when running locally.

## API Endpoints

### `GET /health`

Returns the backend health status.

```json
{
  "status": "ok"
}
```

### `GET /roles`

Returns available role presets and experience levels.

### `POST /analyze`

Accepts a resume upload and either pasted job-description text or a role preset.

**Form fields**

| Field | Required | Description |
|---|---:|---|
| `resume` | Yes | PDF, DOCX, or TXT file |
| `jd_text` | Conditional | Pasted job-description text |
| `role` | Conditional | Role preset name |
| `level` | No | `fresher` or `experienced`; defaults to `fresher` |

Example using cURL:

```powershell
curl.exe -X POST "http://localhost:8000/analyze" ^
  -F "resume=@resume.pdf" ^
  -F "jd_text=Required: Python and SQL. Preferred: Docker." ^
  -F "level=fresher"
```

## Testing

Run the test suite from the project root:

```powershell
python -m pytest -q
```

## Deployment

Deploy the FastAPI backend and Streamlit frontend as separate services.

1. Deploy the repository to a Python-compatible host and expose FastAPI using:

   ```text
   uvicorn api.main:app --host 0.0.0.0 --port $PORT
   ```

2. Install `requirements.txt` and run:

   ```text
   python -m spacy download en_core_web_sm
   ```

3. Deploy `app/streamlit_app.py` as the frontend.
4. Set the Streamlit sidebar API URL to the public backend URL.

Both services must have Python dependencies and the `en_core_web_sm` spaCy model available at startup.

## Privacy

Resume uploads are processed in memory and are not intentionally stored by the application. Data and reports remain in the user's browser session unless the selected hosting platform logs request details.