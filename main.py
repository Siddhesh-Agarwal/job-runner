# ashutosh.kumar@deskera.com

from pydantic import BaseModel, Field
from typing import Callable, Any, Literal
from datetime import datetime, timedelta
import uuid

GLOBAL_RATE_LIMIT = 100
USER_RATE_LIMIT = 10

class Job(BaseModel):
    job_Id: str
    user_id: str
    function: Callable
    args: list[Any]
    submitted_at: datetime = Field(default_factory=datetime.now)
    status: Literal["queued", "running", "completed", "failed"]

jobs: list[Job] = []

def app_is_rate_limited() -> bool:
    jobs_in_last_1min = sum(filter(lambda job: job.submitted_at > datetime.now() - timedelta(minutes=1), jobs))
    return jobs_in_last_1min > GLOBAL_RATE_LIMIT

def user_is_rate_limited(user_id: str) -> bool:
    jobs_in_last_1min = sum(filter(lambda job: job.submitted_at > datetime.now() - timedelta(minutes=1) and job.user_id == user_id, jobs))
    return jobs_in_last_1min > USER_RATE_LIMIT

def add_job(user_id: str, function: Callable, args: list[Any]):
    if app_is_rate_limited():
        raise Exception("App rate limit exceeded")
    if user_is_rate_limited(user_id):
        raise Exception("User rate limit exceeded")
    job_id = str(uuid.uuid4())
    job = Job(job_Id=job_id, user_id=user_id, function=function, args=args, status="queued")
    jobs.append(job)
    return job_id

def try_execute_job(function: Callable, args: list[Any], num_of_attempts: int = 3):
    if num_of_attempts == 0:
        raise Exception("Max attempts reached")
    try:
        res = function(*args)
        return res
    except Exception as e:
        return try_execute_job(function, args, num_of_attempts - 1)

def execute_job(job: Job):
    if job.status != "queued":
        raise Exception("Job is not queued")
    try:
        res = try_execute_job(job.function, job.args)
        job.status = "completed"
        return res
    except Exception as e:
        job.status = "failed"
        raise e

def get_job_status(job_id: str) -> Literal["queued", "running", "completed", "failed"]:
    job: Job | None = next(filter(lambda job: job.job_id == job_id, jobs), None)
    if job is None:
        raise Exception("Job not found")
    return job.status

def listen_to_jobs():
    job: Job | None = next(filter(lambda job: job.status == "queued", jobs), None)
    if job is None:
        return
    execute_job(job)
