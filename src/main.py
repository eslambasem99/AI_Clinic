from pathlib import Path

from fastapi import FastAPI
from dotenv import load_dotenv
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv(override=True)

from router import message_router

app = FastAPI()
app.include_router(message_router)


FRONTEND_DIRECTORY = Path(__file__).resolve().parent / "frontend" / "nanovate"
app.mount(
    "/ui",
    StaticFiles(directory=FRONTEND_DIRECTORY, check_dir=False),
    name="nanovate-ui",
)


@app.get("/", include_in_schema=False)
def serve_clinic_webchat():
    """Serve the Nanovate-styled clinic interface from the same API origin."""
    return FileResponse(FRONTEND_DIRECTORY / "index.html")


@app.get("/dashboard", include_in_schema=False)
def serve_clinic_dashboard():
    """Serve the staff dashboard using the same Nanovate design system."""
    return FileResponse(FRONTEND_DIRECTORY / "dashboard.html")

