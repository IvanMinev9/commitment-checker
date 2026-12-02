"""The web screen: one JSON endpoint and the static page.

    uvicorn app.server:app --reload      -> http://127.0.0.1:8000
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

from app import check as pipeline
from app.extract import ExtractionError, backend_name, model_name
from app.models import CheckResult

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
SAMPLES = ROOT / "samples"
MAX_CHARS = 200_000  # a long meeting is ~50k characters; this stops accidental huge pastes

app = FastAPI(title="Commitment Checker")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class CheckRequest(BaseModel):
    transcript: str

    @field_validator("transcript")
    @classmethod
    def not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Paste a transcript first.")
        if len(value) > MAX_CHARS:
            raise ValueError(f"The transcript is too long (over {MAX_CHARS:,} characters).")
        return value


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info() -> dict:
    samples = sorted(p.stem.removeprefix("transcript_") for p in SAMPLES.glob("transcript_*.txt"))
    return {"backend": backend_name(), "model": model_name(), "samples": samples}


@app.get("/api/samples/{name}", response_class=PlainTextResponse)
def sample(name: str) -> str:
    path = SAMPLES / f"transcript_{name}.txt"
    if not name.isalnum() or not path.is_file():
        raise HTTPException(404, "No such sample.")
    return path.read_text(encoding="utf-8")


@app.post("/api/check")
def run(request: CheckRequest) -> CheckResult:
    # sync def: FastAPI runs it in a thread, so the slow model call does not block the server
    try:
        return pipeline.run_check(request.transcript, pipeline.extract)
    except ExtractionError as e:
        raise HTTPException(502, str(e)) from e
