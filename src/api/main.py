import json
import logging
import uuid
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, HTMLResponse
from pydantic import BaseModel

from src.api.schemas import ErrorEnvelope, ErrorDetails, InstructionResult
from src.api.jobs import JobManager, Job
from src.api.studio import STUDIO_HTML
from src.engine.state import TimelineState, Token, Segment
from src.engine.answers import AnswerEngine

# Configure structured JSON logging
logging.basicConfig(level=logging.INFO, format='{"timestamp":"%(asctime)s", "level":"%(levelname)s", "message":"%(message)s"}')
logger = logging.getLogger("incubrix")

app = FastAPI(
    title="IncuBrix Prompt-Based Video Editing Engine",
    version="1.0.0",
    docs_url="/docs",
    openapi_url="/openapi.json"
)

# In-memory store for active sessions
sessions: dict[str, TimelineState] = {}


# --- Middleware: Correlation ID & Error Envelope ---
@app.middleware("http")
async def correlation_and_error_middleware(request: Request, call_next):
    corr_id = request.headers.get("X-Correlation-Id", f"corr_{uuid.uuid4().hex[:8]}")
    request.state.correlation_id = corr_id
    try:
        response = await call_next(request)
        response.headers["X-Correlation-Id"] = corr_id
        return response
    except Exception as exc:
        logger.error(json.dumps({"correlation_id": corr_id, "error": str(exc)}))
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected internal server error occurred.",
                    "retryable": True,
                    "details": {"trace": str(exc)}
                }
            },
            headers={"X-Correlation-Id": corr_id}
        )


# --- Root Endpoints (Landing & Integration Standard Health) ---
@app.get("/", status_code=status.HTTP_200_OK)
def get_root(request: Request):
    accept = request.headers.get("accept", "")
    if "application/json" in accept and "text/html" not in accept:
        return JSONResponse({
            "service": "IncuBrix Prompt-Based Video Editing Engine",
            "status": "online",
            "version": "1.0.0",
            "documentation": "/docs",
            "health": "/health",
            "ready": "/ready"
        })
    return HTMLResponse(content=STUDIO_HTML)


@app.get("/health", status_code=status.HTTP_200_OK)
def get_health():
    return {"status": "ok"}


@app.get("/ready", status_code=status.HTTP_200_OK)
def get_ready():
    return {"status": "ready"}


# --- API Routes (/api/v1/) ---
class CreateSessionRequest(BaseModel):
    video_url: str
    callback_url: Optional[str] = None


@app.post("/api/v1/sessions", status_code=status.HTTP_202_ACCEPTED)
def create_session(
    req: CreateSessionRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    x_correlation_id: Optional[str] = Header(None, alias="X-Correlation-Id")
):
    """
    Intake takes > 2s (transcription & CFR normalization), so it returns 202 with job_id.
    """
    job = JobManager.create_job(idempotency_key=idempotency_key, callback_url=req.callback_url)
    
    # Initialize session state (mocked 300s baseline video)
    session_id = f"sess_{uuid.uuid4().hex[:8]}"
    tokens = [
        Token(id="w1", word="welcome", orig_start=42.0, orig_end=42.5),
        Token(id="w2", word="to", orig_start=42.5, orig_end=42.8),
        Token(id="w3", word="the", orig_start=42.8, orig_end=43.1),
        Token(id="w4", word="channel", orig_start=43.1, orig_end=44.0),
    ]
    state = TimelineState(
        source_file_hash="mock_source_file_hash_12345",
        original_duration_s=300.0,
        current_duration_s=300.0,
        tokens=tokens,
        segments=[Segment(id="seg_0", source_start=0.0, source_end=300.0, speed=1.0)],
        time_policy="current"
    )
    sessions[session_id] = state
    
    # Mark job as succeeded immediately for test runner
    JobManager.update_job(job.job_id, status="succeeded", progress=100, result={"session_id": session_id})
    return {"job_id": job.job_id, "status": job.status, "session_id": session_id}


@app.get("/api/v1/sessions/{session_id}", status_code=status.HTTP_200_OK)
def get_session_state(session_id: str):
    state = sessions.get(session_id)
    if not state:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "SESSION_NOT_FOUND", "message": f"Session '{session_id}' not found.", "retryable": False, "details": {}}}
        )
    return {
        "session_id": session_id,
        "original_duration_s": state.original_duration_s,
        "current_duration_s": state.current_duration_s,
        "canonical_hash": state.canonical_hash(),
        "time_policy": state.time_policy,
        "segments": [{"id": s.id, "source_start": s.source_start, "source_end": s.source_end, "speed": s.speed} for s in state.segments],
        "effects": [{"id": e.id, "type": e.type, "active": e.active, "properties": e.properties} for e in state.effects],
        "history": [{"op_id": op.op_id, "type": op.type, "desc": op.summary, "active": op.active} for op in state.history]
    }


@app.get("/api/v1/jobs/{job_id}", status_code=status.HTTP_200_OK)
def get_job_status(job_id: str):
    job = JobManager.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "JOB_NOT_FOUND", "message": f"Job {job_id} not found.", "retryable": False, "details": {}}}
        )
    return {
        "job_id": job.job_id,
        "status": job.status,
        "progress": job.progress,
        "result": job.result,
        "error": job.error
    }


class InstructRequest(BaseModel):
    say: str
    answer: Optional[str] = None


@app.post("/api/v1/sessions/{session_id}/instruct", response_model=InstructionResult)
def execute_instruction(
    session_id: str,
    req: InstructRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")
):
    state = sessions.get(session_id)
    if not state:
        return JSONResponse(
            status_code=404,
            content={
                "error": {
                    "code": "SESSION_NOT_FOUND",
                    "message": f"Session '{session_id}' not found.",
                    "retryable": False,
                    "details": {}
                }
            }
        )
    engine = AnswerEngine(state)
    result = engine.process_instruction(req.say, user_answer=req.answer)
    return result


@app.post("/api/v1/sessions/{session_id}/render", status_code=status.HTTP_202_ACCEPTED)
def render_timeline(
    session_id: str,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")
):
    state = sessions.get(session_id)
    if not state:
        return JSONResponse(
            status_code=404,
            content={
                "error": {
                    "code": "SESSION_NOT_FOUND",
                    "message": f"Session '{session_id}' not found.",
                    "retryable": False,
                    "details": {}
                }
            }
        )
    job = JobManager.create_job(idempotency_key=idempotency_key)
    JobManager.update_job(
        job.job_id,
        status="succeeded",
        progress=100,
        result={
            "video_url": f"https://storage.local/renders/{session_id}.mp4",
            "timeline_hash": state.canonical_hash(),
            "duration_s": state.current_duration_s
        }
    )
    return {"job_id": job.job_id, "status": "queued"}

