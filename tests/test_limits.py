"""Unit tests for copilot/limits.py (#7). The clock is injected, so tests never wait."""
from datetime import date, datetime, timedelta

from copilot.limits import RateLimiter, SpendCap, cost_usd


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 23, 8, 0)

    def __call__(self):
        return self.t


def test_31st_message_in_an_hour_is_refused():
    clock = Clock()
    rl = RateLimiter(per_hour=30, now=clock)
    assert all(rl.allow("dad") for _ in range(30))
    assert not rl.allow("dad")


def test_limit_is_per_user():
    rl = RateLimiter(per_hour=1, now=Clock())
    assert rl.allow("dad")
    assert rl.allow("dror")


def test_window_rolls_after_an_hour():
    clock = Clock()
    rl = RateLimiter(per_hour=1, now=clock)
    assert rl.allow("dad")
    clock.t += timedelta(minutes=61)
    assert rl.allow("dad")


def test_spend_cap_blocks_then_resets_next_day():
    day = {"d": date(2026, 12, 23)}
    cap = SpendCap(2.0, today=lambda: day["d"])
    cap.add(1.5)
    assert cap.allow()
    cap.add(0.6)
    assert not cap.allow()
    day["d"] = date(2026, 12, 24)
    assert cap.allow()


def test_cost_is_counted_per_token():
    assert cost_usd("claude-sonnet-5-6", 1_000_000, 0) == 3.0
