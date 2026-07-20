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

Then open the Nanovate clinic interface in your browser:

- Patient chat: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- Staff dashboard: [http://127.0.0.1:8000/dashboard](http://127.0.0.1:8000/dashboard)

The Nanovate UI is served by the same FastAPI process, so chat session
interaction IDs and appointment actions remain on the same origin. The older
`src/frontend/ui.py` Streamlit screen is retained only as a legacy local UI.
