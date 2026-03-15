from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from src.links.utils import is_expired


def make_link(expires_at):
    return SimpleNamespace(expires_at=expires_at)


def test_no_expiry():
    link = make_link(None)
    assert is_expired(link) is False


def test_future_expiry():
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    link = make_link(future)
    assert is_expired(link) is False


def test_past_expiry():
    past = datetime.now(timezone.utc) - timedelta(seconds=1)
    link = make_link(past)
    assert is_expired(link) is True


def test_exact_boundary():
    # expires_at == now is considered expired (>=)
    exact = datetime.now(timezone.utc)
    link = make_link(exact)
    # Might be equal or just past — both are expired
    assert is_expired(link) is True


def test_naive_datetime_treated_as_utc():
    # Naive datetimes (no tzinfo) should still be handled correctly
    past_naive = datetime.utcnow() - timedelta(hours=1)
    link = make_link(past_naive)
    assert is_expired(link) is True


def test_far_future():
    far_future = datetime.now(timezone.utc) + timedelta(days=365)
    link = make_link(far_future)
    assert is_expired(link) is False
