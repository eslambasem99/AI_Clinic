# AI Clinic

Simple local chat interface for Dr. Mohamed Elsenity Clinic.

## Run locally

Install the dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the FastAPI service on port 8000:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\uvicorn.exe main:app --app-dir src --reload --port 8000
```

In a second terminal, start the Streamlit chat UI:

```powershell
.\.venv\Scripts\streamlit.exe run src\frontend\ui.py
```

The UI calls `http://127.0.0.1:8000/api/v1/send_message`. To use another API
address, set the `AI_CLINIC_API_URL` environment variable before starting
Streamlit.
