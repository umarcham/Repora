"""
Upstash Redis client wrapper for Repora.
Uses the HTTP REST API (upstash-redis) — no TCP socket needed, works on Cloud Run.
"""
import os
import json
from upstash_redis import Redis

def get_redis() -> Redis:
    """Returns a connected Upstash Redis client from environment variables."""
    url = os.environ.get("UPSTASH_REDIS_REST_URL")
    token = os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    if not url or not token:
        raise RuntimeError(
            "UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN must be set."
        )
    return Redis(url=url, token=token)

# TTL for job state keys: 2 hours (jobs older than this are auto-cleaned)
JOB_TTL = 7200  # seconds

def set_job_state(job_id: str, state: dict):
    """Stores job state in Redis with a 2-hour TTL."""
    r = get_redis()
    r.setex(f"job:{job_id}", JOB_TTL, json.dumps(state))

def get_job_state(job_id: str) -> dict | None:
    """Retrieves job state from Redis. Returns None if not found."""
    r = get_redis()
    raw = r.get(f"job:{job_id}")
    if raw is None:
        return None
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8")
    return json.loads(raw)
