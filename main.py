import time
import random
from src import (
    add_job,
    get_job_status,
    start_job_runner,
    cleanup_old_jobs,
    jobs
)

# Sample functions to run as jobs
def slow_calculation(x: int, y: int) -> int:
    """Simulates a slow computation"""
    time.sleep(random.uniform(0.5, 2.0))
    return x + y

def sometimes_fails(value: int) -> int:
    """Randomly fails to test retry logic"""
    if random.random() < 0.3:
        raise Exception("Random failure")
    time.sleep(0.5)
    return value * 2

def quick_task(msg: str) -> str:
    """Fast task"""
    time.sleep(0.1)
    return f"Processed: {msg}"

def definitely_fails() -> None:
    """Always fails to test failure handling"""
    raise Exception("This always fails")

def demo():
    print("=" * 60)
    print("JOB RUNNER DEMO")
    print("=" * 60)

    # Start the job runner
    print("\n[1] Starting job runner...")
    stop_event = start_job_runner()
    print("✓ Job runner started\n")

    # Submit some jobs
    print("[2] Submitting jobs...")
    job_ids = []

    try:
        job_ids.append(add_job("user_1", slow_calculation, [10, 20]))
        print("Submitted slow_calculation(10, 20)")

        job_ids.append(add_job("user_1", sometimes_fails, [42]))
        print("Submitted sometimes_fails(42)")

        job_ids.append(add_job("user_2", quick_task, ["Hello World"]))
        print("Submitted quick_task('Hello World')")

        job_ids.append(add_job("user_2", definitely_fails, []))
        print("Submitted definitely_fails()")

        # Submit multiple jobs to test rate limiting
        for i in range(3):
            job_ids.append(add_job("user_3", quick_task, [f"Task {i}"]))
        print(f"Submitted 3 quick tasks for user_3")

    except Exception as e:
        print(f"Failed to submit job: {e}")

    print(f"\nTotal jobs submitted: {len(job_ids)}")

    # Monitor job statuses
    print("\nMonitoring job execution...")
    print("-" * 60)

    max_wait = 15
    start_time = time.time()

    while time.time() - start_time < max_wait:
        statuses = {}
        for job_id in job_ids:
            try:
                status = get_job_status(job_id)
                statuses[status] = statuses.get(status, 0) + 1
            except Exception:
                pass

        queued = statuses.get("queued", 0)
        running = statuses.get("running", 0)
        completed = statuses.get("completed", 0)
        failed = statuses.get("failed", 0)

        print(f"\rQueued: {queued} | Running: {running} | Completed: {completed} | Failed: {failed}", end="", flush=True)

        # Check if all jobs are done
        if queued == 0 and running == 0:
            print("\nAll jobs processed!")
            break

        time.sleep(0.5)

    # Show final results
    print("\n" + "-" * 60)
    print("\nFinal job statuses:")
    for i, job_id in enumerate(job_ids, 1):
        try:
            status = get_job_status(job_id)
            job = next(j for j in jobs if j.job_id == job_id)
            func_name = job.function.__name__
            print(f"Job {i} ({func_name}): {status}")
        except Exception as e:
            print(f"Job {i}: Error - {e}")

    # Test rate limiting
    print("\nTesting rate limiting...")
    try:
        # Try to spam jobs from one user
        for i in range(15):
            add_job("user_spam", quick_task, [f"Spam {i}"])
        print("Rate limiting failed - should have been blocked!")
    except Exception as e:
        print(f"Rate limiting working: {e}")

    # Cleanup
    print("\nCleaning up old jobs...")
    initial_count = len(jobs)
    cleanup_old_jobs(max_age_minutes=0)  # Remove all completed jobs
    final_count = len(jobs)
    print(f"Removed {initial_count - final_count} completed/failed jobs")
    print(f"Jobs remaining: {final_count}")

    # Stop the runner
    print("\nStopping job runner...")
    stop_event.set()
    time.sleep(0.5)
    print("Job runner stopped")

    print("\n" + "=" * 60)
    print("DEMO COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    demo()
