import threading
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Callable, Literal
from pydantic import BaseModel, Field

GLOBAL_RATE_LIMIT = 100
USER_RATE_LIMIT = 10

class Job(BaseModel):
    job_id: str
    user_id: str
    function: Callable
    args: list[Any]
    submitted_at: datetime = Field(default_factory=datetime.now)
    completed_at: datetime | None = None
    status: Literal["queued", "running", "completed", "failed"]

    class Config:
        arbitrary_types_allowed = True

jobs: list[Job] = []
jobs_lock = threading.Lock()

def app_is_rate_limited() -> bool:
    cutoff = datetime.now() - timedelta(minutes=1)
    with jobs_lock:
        jobs_in_last_1min = len([j for j in jobs if j.submitted_at > cutoff])
    return jobs_in_last_1min > GLOBAL_RATE_LIMIT

def user_is_rate_limited(user_id: str) -> bool:
    cutoff = datetime.now() - timedelta(minutes=1)
    with jobs_lock:
        jobs_in_last_1min = len([j for j in jobs if j.submitted_at > cutoff and j.user_id == user_id])
    return jobs_in_last_1min > USER_RATE_LIMIT

def add_job(user_id: str, function: Callable, args: list[Any]) -> str:
    if app_is_rate_limited():
        raise Exception("App rate limit exceeded")
    if user_is_rate_limited(user_id):
        raise Exception("User rate limit exceeded")
    job_id = str(uuid.uuid4())
    job = Job(job_id=job_id, user_id=user_id, function=function, args=args, status="queued")
    with jobs_lock:
        jobs.append(job)
    return job_id

def try_execute_job(function: Callable, args: list[Any], num_of_attempts: int = 3) -> Any:
    if num_of_attempts == 0:
        raise Exception("Max attempts reached")
    try:
        return function(*args)
    except Exception:
        return try_execute_job(function, args, num_of_attempts - 1)

def execute_job(job: Job) -> Any:
    if job.status != "queued":
        raise Exception("Job is not queued")

    job.status = "running"

    try:
        result = try_execute_job(job.function, job.args)
        job.status = "completed"
        return result
    except Exception as e:
        job.status = "failed"
        raise e
    finally:
        job.completed_at = datetime.now()

def get_job_status(job_id: str) -> Literal["queued", "running", "completed", "failed"]:
    with jobs_lock:
        job: Job | None = next((j for j in jobs if j.job_id == job_id), None)

    if job is None:
        raise Exception("Job not found")

    return job.status

def job_runner_worker(stop_event: threading.Event) -> None:
    while not stop_event.is_set():
        with jobs_lock:
            job = next((j for j in jobs if j.status == "queued"), None)
        if job:
            try:
                execute_job(job)
            except Exception:
                pass

def start_job_runner() -> threading.Event:
    stop_event = threading.Event()
    worker_thread = threading.Thread(target=job_runner_worker, args=(stop_event,), daemon=True)
    worker_thread.start()
    return stop_event

def cleanup_old_jobs(max_age_minutes: int = 60):
    cutoff = datetime.now() - timedelta(minutes=max_age_minutes)
    with jobs_lock:
        jobs[:] = [j for j in jobs if j.completed_at is None or j.completed_at > cutoff]
