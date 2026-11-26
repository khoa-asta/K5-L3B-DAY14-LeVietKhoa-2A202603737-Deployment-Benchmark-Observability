"""An atomic Redis sliding window shared by every worker and instance."""
import hashlib
import uuid

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

# Redis supplies the clock; Lua makes pruning, counting and adding indivisible.
_SLIDING_WINDOW = r.register_script("""
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + tonumber(clock[2]) / 1000
local window = 60000
local limit = tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local count = redis.call('ZCARD', KEYS[1])
if count >= limit then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    local retry = math.max(1, math.ceil((tonumber(oldest[2]) + window - now) / 1000))
    return {0, retry}
end
redis.call('ZADD', KEYS[1], now, ARGV[2])
redis.call('PEXPIRE', KEYS[1], window)
return {1, 0}
""")


def check_rate_limit(key: str) -> None:
    # Redis stores a digest rather than the secret API key itself.
    redis_key = "agent:rate:" + hashlib.sha256(key.encode("utf-8")).hexdigest()
    allowed, retry_after = _SLIDING_WINDOW(
        keys=[redis_key], args=[settings.rate_limit_per_minute, uuid.uuid4().hex]
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )
