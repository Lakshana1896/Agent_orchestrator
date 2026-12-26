import os
from contextlib import contextmanager
from dotenv import load_dotenv
from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver
import redis

load_dotenv()


def _normalize_db_url(url: str) -> str:
    # psycopg accepts postgresql:// directly; strip channel_binding only if needed
    return url.strip()


@contextmanager
def postgres_checkpointer():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        raise RuntimeError("DATABASE_URL is not set in .env")

    pool = ConnectionPool(
        conninfo=_normalize_db_url(db_url),
        max_size=5,
        kwargs={"autocommit": True, "prepare_threshold": 0},
    )
    try:
        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
        yield checkpointer
    finally:
        pool.close()


def get_redis_client():
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        return None
    return redis.Redis.from_url(redis_url.strip(), decode_responses=True)