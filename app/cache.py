import hashlib
import json
import os
from typing import Optional

try:
    from upstash_redis import Redis
except Exception:  # pragma: no cover
    Redis = None


def _get_redis() -> Optional["Redis"]:
    if Redis is None:
        return None
    url = os.environ.get("UPSTASH_REDIS_REST_URL", "").strip()
    token = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
    if not url or not token:
        return None
    return Redis(url=url, token=token)


def make_draft_key(task: str, route: str, preferences: str) -> str:
    payload = json.dumps(
        {"task": task.strip(), "route": route, "preferences": preferences.strip()},
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return f"draft:{route}:{digest}"


def get_cached_draft(key: str) -> Optional[str]:
    client = _get_redis()
    if client is None:
        return None
    try:
        val = client.get(key)
        return val if isinstance(val, str) else None
    except Exception:
        return None


def set_cached_draft(key: str, draft: str, ttl_seconds: int = 3600) -> None:
    client = _get_redis()
    if client is None:
        return
    try:
        client.setex(key, ttl_seconds, draft)
    except Exception:
        pass