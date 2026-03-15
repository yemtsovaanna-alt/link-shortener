import json
from typing import Any

import redis.asyncio as aioredis

from src.config import settings

_redis_pool: aioredis.Redis | None = None


async def get_redis_pool() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis_pool


async def close_redis_pool() -> None:
    global _redis_pool
    if _redis_pool is not None:
        await _redis_pool.aclose()
        _redis_pool = None


async def get_redis() -> aioredis.Redis:
    return await get_redis_pool()


async def cache_get(redis: aioredis.Redis, key: str) -> Any | None:
    value = await redis.get(key)
    if value is None:
        return None
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return value


async def cache_set(redis: aioredis.Redis, key: str, value: Any, ttl: int) -> None:
    if isinstance(value, (dict, list)):
        await redis.setex(key, ttl, json.dumps(value))
    else:
        await redis.setex(key, ttl, value)


async def cache_delete(redis: aioredis.Redis, *keys: str) -> None:
    if keys:
        await redis.delete(*keys)
