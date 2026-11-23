import hmac
import hashlib
import time
import uuid
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field


class Job(BaseModel):
    job_id: str
    status: str = "queued"  # queued, running, succeeded, failed
    progress: int = 0       # 0 - 100
    callback_url: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    created_at: float = Field(default_factory=time.time)


class JobManager:
    """
    In-memory / Redis-compatible background job manager.
    Supports status queries, progress updates, idempotency caching, and HMAC signed callbacks.
    """
    _jobs: Dict[str, Job] = {}
    _idempotency_cache: Dict[str, str] = {}
    webhook_secret: str = "incubrix_secret"

    @classmethod
    def create_job(cls, idempotency_key: Optional[str] = None, callback_url: Optional[str] = None) -> Job:
        if idempotency_key and idempotency_key in cls._idempotency_cache:
            cached_id = cls._idempotency_cache[idempotency_key]
            return cls._jobs[cached_id]

        job_id = f"job_{uuid.uuid4().hex[:12]}"
        job = Job(job_id=job_id, callback_url=callback_url)
        cls._jobs[job_id] = job
        if idempotency_key:
            cls._idempotency_cache[idempotency_key] = job_id
        return job

    @classmethod
    def get_job(cls, job_id: str) -> Optional[Job]:
        return cls._jobs.get(job_id)

    @classmethod
    def update_job(cls, job_id: str, status: str, progress: int, result: Optional[Dict[str, Any]] = None, error: Optional[Dict[str, Any]] = None):
        job = cls._jobs.get(job_id)
        if job:
            job.status = status
            job.progress = progress
            if result:
                job.result = result
            if error:
                job.error = error

    @classmethod
    def sign_payload(cls, payload: str) -> str:
        return hmac.new(cls.webhook_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()

