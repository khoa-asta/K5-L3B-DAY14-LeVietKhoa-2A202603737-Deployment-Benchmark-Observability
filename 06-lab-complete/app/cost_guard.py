"""Global daily mock-LLM accounting stored in Redis, using UTC days."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = settings.price_input_per_1k
PRICE_OUTPUT_PER_1K = settings.price_output_per_1k


def _daily_key() -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return "agent:cost:" + now.date().isoformat(), int(midnight.timestamp())


def check_budget() -> None:
    key, _ = _daily_key()
    spent = Decimal(r.get(key) or "0")
    if spent >= Decimal(str(settings.daily_budget_usd)):
        raise HTTPException(status_code=402, detail="Daily budget exceeded")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts must be nonnegative")
    cost = (
        Decimal(input_tokens) * Decimal(str(PRICE_INPUT_PER_1K))
        + Decimal(output_tokens) * Decimal(str(PRICE_OUTPUT_PER_1K))
    ) / 1000
    key, expires_at = _daily_key()
    # Increment and expiry are committed together; concurrent updates aren't lost.
    with r.pipeline(transaction=True) as pipe:
        pipe.incrbyfloat(key, str(cost))
        pipe.expireat(key, expires_at)
        pipe.execute()
    return float(cost)
