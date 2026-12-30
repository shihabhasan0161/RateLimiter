"""
Test driven development - First failing test then development
"""

import pytest
from lightweight_ratelimiter import RateLimiter, CapacityExceeded
from dataclasses import FrozenInstanceError
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

USER_ID_METHODS = [
    "allow_request",
    "remaining_requests",
    "retry_after",
    "reset_user",
]


class FakeClock:
    def __init__(self):
        self.current_time = 0.0

    def __call__(self) -> float:
        return self.current_time

    def set(self, timestamp: float) -> None:
        if timestamp < self.current_time:
            raise ValueError("Time cannot be set backward.")
        self.current_time = timestamp


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def limiter(clock):
    return RateLimiter(3, 10, clock=clock)


def test_allow_request(limiter, clock):
    clock.set(1)
    assert limiter.allow_request("user1")


def test_request_limit(limiter, clock):
    clock.set(1)
    assert limiter.allow_request("user1")
    clock.set(2)
    assert limiter.allow_request("user1")
    clock.set(3)
    assert limiter.allow_request("user1")
    clock.set(4)
    assert not limiter.allow_request("user1")
    clock.set(5)
    assert not limiter.allow_request("user1")


def test_expired_request(limiter, clock):
    clock.set(1)
    assert limiter.allow_request("user1")
    clock.set(2)
    assert limiter.allow_request("user1")
    clock.set(3)
    assert limiter.allow_request("user1")
    clock.set(10)
    assert not limiter.allow_request("user1")
    clock.set(11)
    assert limiter.allow_request("user1")


def test_remaining_request(limiter, clock):
    clock.set(0)
    assert limiter.remaining_requests("user1") == 3
    clock.set(1)
    limiter.allow_request("user1")
    assert limiter.remaining_requests("user1") == 2
    clock.set(2)
    limiter.allow_request("user1")
    assert limiter.remaining_requests("user1") == 1
    clock.set(3)
    limiter.allow_request("user1")
    assert limiter.remaining_requests("user1") == 0


def test_retry_after(limiter, clock):
    clock.set(24)
    assert limiter.allow_request("Alice")
    clock.set(25)
    assert limiter.allow_request("Alice")
    clock.set(26)
    assert limiter.allow_request("Alice")
    clock.set(27)
    assert not limiter.allow_request("Alice")
    assert limiter.retry_after("Alice") == 7
    clock.set(30)
    assert limiter.retry_after("Alice") == 4
    clock.set(34)
    assert limiter.retry_after("Alice") == 0
    assert limiter.allow_request("Alice")


def test_user_isolation(limiter, clock):
    clock.set(1)
    assert limiter.allow_request("Alice")
    clock.set(2)
    assert limiter.allow_request("Alice")
    clock.set(3)
    assert limiter.allow_request("Alice")
    clock.set(4)
    assert limiter.allow_request("Bob")
    assert limiter.remaining_requests("Alice") == 0
    assert limiter.remaining_requests("Bob") == 2
    assert limiter.reset_user("Alice")
    assert not limiter.reset_user("Alice")
    assert limiter.remaining_requests("Bob") == 2


def test_cleanup(limiter, clock):
    clock.set(1)
    assert limiter.allow_request("Alice")
    clock.set(5)
    assert limiter.allow_request("Bob")
    clock.set(11)
    assert limiter.cleanup() == 1
    assert limiter.remaining_requests("Bob") == 2
    assert limiter.cleanup() == 0
    clock.set(15)
    assert limiter.cleanup() == 1


def test_identical_timestamps(limiter, clock):
    clock.set(5)
    assert limiter.allow_request("Alice")
    assert limiter.allow_request("Alice")
    assert limiter.allow_request("Alice")
    assert not limiter.allow_request("Alice")
    clock.set(15)
    assert limiter.remaining_requests("Alice") == 3


@pytest.mark.parametrize(
    "max_requests, window_size",
    [
        (0, 10),
        (-1, 10),
        (3, 0),
        (3, -1),
    ],
)
def test_invalid_configuration(max_requests, window_size):
    with pytest.raises(ValueError):
        RateLimiter(max_requests, window_size)


def test_injected_clock(limiter, clock):
    clock.set(1.0)
    assert limiter.allow_request("Alice")
    assert limiter.allow_request("Alice")
    assert limiter.allow_request("Alice")
    assert not limiter.allow_request("Alice")

    clock.set(10.99)
    assert not limiter.allow_request("Alice")

    clock.set(11.0)
    assert limiter.allow_request("Alice")


@pytest.mark.parametrize(
    "max_requests, window_size",
    [
        (True, 10),
        (False, 10),
        (3.5, 10),
        ("3", 10),
        (3, True),
        (3, False),
        (3, 10.5),
        (3, "10"),
    ],
)
def test_invalid_configuration_types(max_requests, window_size):
    with pytest.raises(TypeError):
        RateLimiter(max_requests, window_size)


@pytest.mark.parametrize("method_name", USER_ID_METHODS)
@pytest.mark.parametrize("user_id", [None, 123, True, 3.5])
def test_invalid_user_id_types(limiter, method_name, user_id):
    method = getattr(limiter, method_name)
    with pytest.raises(TypeError):
        method(user_id)


@pytest.mark.parametrize("method_name", USER_ID_METHODS)
@pytest.mark.parametrize("user_id", ["", "   ", " Alice", "Alice ", "a" * 129])
def test_invalid_user_id_values(limiter, method_name, user_id):
    method = getattr(limiter, method_name)

    with pytest.raises(ValueError):
        method(user_id)


def test_maximum_user_id_length(limiter):
    user = "a" * 128
    assert limiter.allow_request(user)


@pytest.mark.parametrize(
    "attribute, original_value, new_value",
    [
        ("max_requests", 3, 5),
        ("window_size", 10, 20),
        ("capacity", 1000, 2000),
    ],
)
def test_readonly_configuration(limiter, attribute, original_value, new_value):
    assert getattr(limiter, attribute) == original_value

    with pytest.raises(AttributeError):
        setattr(limiter, attribute, new_value)

    assert getattr(limiter, attribute) == original_value


def test_check_allowed(limiter, clock):
    clock.set(1)
    decision = limiter.check("Alice")
    assert decision.allowed is True
    assert decision.remaining == 2
    assert decision.retry_after == 0


def test_check_denied(limiter, clock):
    clock.set(1)
    assert limiter.allow_request("Alice")
    clock.set(2)
    assert limiter.allow_request("Alice")
    clock.set(3)
    assert limiter.allow_request("Alice")
    clock.set(4)
    decision = limiter.check("Alice")
    assert decision.allowed is False
    assert decision.remaining == 0
    assert decision.retry_after == 7


def test_check_fractional_retry(limiter, clock):
    clock.set(1)
    assert limiter.allow_request("Alice")
    clock.set(2)
    assert limiter.allow_request("Alice")
    clock.set(3)
    assert limiter.allow_request("Alice")
    clock.set(10.75)
    decision = limiter.check("Alice")
    assert decision.allowed is False
    assert decision.retry_after == 1
    clock.set(11)
    decision = limiter.check("Alice")
    assert decision.allowed is True
    assert decision.remaining == 0
    assert decision.retry_after == 0


def test_decision_immutable(limiter):
    decision = limiter.check("Alice")
    with pytest.raises(FrozenInstanceError):
        decision.allowed = False


def test_concurrent_requests(limiter, clock):
    clock.set(1)

    barrier = Barrier(20, timeout=5)

    def make_request():
        barrier.wait()
        return limiter.check("Alice")

    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = [executor.submit(make_request) for _ in range(20)]

        decisions = [future.result(timeout=5) for future in futures]

    allowed = sum(d.allowed for d in decisions)
    denied = sum(not d.allowed for d in decisions)

    assert len(decisions) == 20
    assert allowed == 3
    assert denied == 17
    assert limiter.remaining_requests("Alice") == 0


def test_concurrent_multiple_users(limiter, clock):
    clock.set(1)

    barrier = Barrier(20, timeout=5)

    users = ["Alice", "Bob"] * 10

    def make_request(user_id):
        barrier.wait()
        return user_id, limiter.check(user_id)

    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = [executor.submit(make_request, user_id) for user_id in users]

        decisions = [future.result(timeout=5) for future in futures]

    for user in set(users):
        results = [decision for user_id, decision in decisions if user_id == user]

        assert len(results) == 10
        assert sum(d.allowed for d in results) == 3
        assert sum(not d.allowed for d in results) == 7
        assert limiter.remaining_requests(user) == 0


def test_default_capacity(limiter):
    assert limiter.capacity == 1000


def test_custom_capacity():
    limiter = RateLimiter(3, 10, capacity=1100)
    assert limiter.capacity == 1100


@pytest.mark.parametrize("capacity", [0, -1])
def test_invalid_capacity_values(capacity):
    with pytest.raises(ValueError):
        RateLimiter(3, 10, capacity=capacity)


@pytest.mark.parametrize("capacity", [True, False, 1.5, "100", None])
def test_invalid_capacity_types(capacity):
    with pytest.raises(TypeError):
        RateLimiter(3, 10, capacity=capacity)

def test_capacity_exceeded_error(clock):
    limiter = RateLimiter(3, 10, capacity=2, clock=clock)

    assert limiter.allow_request("Alice")
    assert limiter.allow_request("Bob")

    with pytest.raises(CapacityExceeded):
        limiter.check("Charlie")

    # Existing users retain their quotas
    assert limiter.check("Alice").remaining == 1
    assert limiter.remaining_requests("Bob") == 2

    # Charlie was never inserted
    assert limiter.reset_user("Charlie") is False

def test_evict_expired_user(clock):
    limiter = RateLimiter(3, 10, capacity=2, clock=clock)
    clock.set(1)
    assert limiter.allow_request("Alice")
    clock.set(2)
    assert limiter.allow_request("Bob")
    clock.set(9)
    assert limiter.allow_request("Alice")
    clock.set(11)
    with pytest.raises(CapacityExceeded):
        limiter.check("Charlie")
    assert limiter.remaining_requests("Bob") == 2
    clock.set(12)
    assert limiter.allow_request("Charlie")
    assert limiter.remaining_requests("Alice") == 2
    assert limiter.remaining_requests("Charlie") == 2

def test_denied_request_preserves_order(clock):
    limiter = RateLimiter(1, 10, capacity=2, clock=clock)
    clock.set(1)
    assert limiter.allow_request("Alice")
    clock.set(2)
    assert limiter.allow_request("Bob")
    clock.set(10.99)
    assert not limiter.allow_request("Alice")
    clock.set(11)
    assert limiter.allow_request("Charlie")
    assert limiter.remaining_requests("Bob") == 0
    assert not limiter.reset_user("Alice")

def test_concurrent_capacity_enforcement(clock):
    limiter = RateLimiter(3, 10, capacity=5, clock=clock)

    clock.set(1)

    users = [f"user_{i}" for i in range(20)]

    barrier = Barrier(len(users), timeout=5)

    def make_request(user_id):
        barrier.wait()
        try:
            decision = limiter.check(user_id)
        except CapacityExceeded:
            return "capacity_exceeded"

        return "allowed" if decision.allowed else "denied"

    with ThreadPoolExecutor(max_workers=len(users)) as executor:
        results = list(executor.map(make_request, users, timeout=10))

    assert results.count("allowed") == 5
    assert results.count("capacity_exceeded") == 15
    assert results.count("denied") == 0

def test_memory_bound(clock):
    limiter = RateLimiter(3, 10, capacity=5, clock=clock)

    accepted = 0
    capacity_exceeded = 0

    for i in range(1000):
        clock.set((i // 10) * 10)

        user_id = f"user_{i}"

        try:
            decision = limiter.check(user_id)
        except CapacityExceeded:
            capacity_exceeded += 1
        else:
            assert decision.allowed
            accepted += 1

        assert len(limiter._window) <= limiter.capacity

    assert accepted == 500
    assert capacity_exceeded == 500

    clock.set(1000)
    assert limiter.cleanup() == 5
    assert limiter.cleanup() == 0

def test_fractional_expiration_boundary(clock):
    limiter = RateLimiter(1, 10, clock=clock)

    clock.set(60.1)
    assert limiter.allow_request("Alice")

    clock.set(70.1)
    assert limiter.retry_after("Alice") == 0
    assert limiter.allow_request("Alice")