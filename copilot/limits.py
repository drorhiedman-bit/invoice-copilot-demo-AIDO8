"""Two of the three limit layers (architecture.md §5). The third, per-minute limits
to the model, is handled by the Anthropic SDK's retries with backoff."""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import date, datetime, timedelta
from typing import Callable

MESSAGES_PER_HOUR = 30
MAX_INVOICE_BYTES = 20_000


class RateLimiter:
    """Users -> us: N messages per user per rolling hour."""

    def __init__(self, per_hour: int = MESSAGES_PER_HOUR, now: Callable[[], datetime] = datetime.now):
        self.per_hour = per_hour
        self.now = now
        self.seen: dict[str, deque] = defaultdict(deque)

    def allow(self, user: str) -> bool:
        t = self.now()
        q = self.seen[user]
        while q and t - q[0] >= timedelta(hours=1):
            q.popleft()
        if len(q) >= self.per_hour:
            return False
        q.append(t)
        return True


class SpendCap:
    """Us -> wallet: a hard cap in dollars per day."""

    MESSAGE = "We've reached today's budget. Back tomorrow."

    def __init__(self, cap_usd: float, today: Callable[[], date] = date.today):
        self.cap = cap_usd
        self.today = today
        self.day = today()
        self.spent = 0.0

    def _roll(self) -> None:
        if self.today() != self.day:
            self.day, self.spent = self.today(), 0.0

    def allow(self) -> bool:
        self._roll()
        return self.spent < self.cap

    def add(self, usd: float) -> None:
        self._roll()
        self.spent += usd


# USD per 1M tokens (input, output). Check anthropic.com/pricing before relying on these.
PRICES = {
    "claude-sonnet-5-6": (3.0, 15.0),
    "claude-haiku-5-5": (1.0, 5.0),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    p_in, p_out = PRICES.get(model, (3.0, 15.0))
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000
