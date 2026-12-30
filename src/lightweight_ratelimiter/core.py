"""
Mini Rate Limiter - Sliding Window Log Method
O(n) time complexity
"""

from collections import deque, OrderedDict
import time
from collections.abc import Callable
import math
from dataclasses import dataclass
import threading


@dataclass(frozen=True)
class Decision:
    allowed: bool
    remaining: int
    retry_after: int

class CapacityExceeded(Exception):
    """Raised when the limiter has no room for another user."""


class RateLimiter:
    def __init__(
        self,
        max_requests: int,
        window_size: int,
        *,
        capacity: int = 1000,
        clock: Callable[[], float] = time.monotonic
    ):
        if (
            type(max_requests) is not int
            or type(window_size) is not int
            or type(capacity) is not int
        ):
            raise TypeError("max_requests, window_size and capacity must be integers")

        if max_requests <= 0 or window_size <= 0 or capacity <= 0:
            raise ValueError("max_requests, window_size and capacity must be positive")

        self._max_requests = max_requests
        self._window_size = window_size
        self._window: OrderedDict[str, deque[float]] = OrderedDict()
        self._capacity = capacity
        self._clock = clock
        # ensure one thread executes the locked code at a time
        self._lock = threading.Lock()

    @property
    def max_requests(self) -> int:
        return self._max_requests

    @property
    def window_size(self) -> int:
        return self._window_size

    @property
    def capacity(self) -> int:
        return self._capacity

    def _validate_user_id(self, user_id: str) -> None:
        if not isinstance(user_id, str):
            raise TypeError("user_id must be a string")
        if not user_id or user_id != user_id.strip():
            raise ValueError("invalid user_id")
        if len(user_id) > 128:
            raise ValueError("user_id must be maximum 128 characters")

    def allow_request(self, user_id: str) -> bool:
        return self.check(user_id).allowed

    def remaining_requests(self, user_id: str) -> int:
        self._validate_user_id(user_id)

        with self._lock:
            if user_id not in self._window:
                return self.max_requests

            requests = self._window[user_id]

            current_time = self._clock()
            self._remove_expired(user_id, current_time)

            return self.max_requests - len(requests)

    def reset_user(self, user_id: str) -> bool:
        """
        delete the user
        """
        self._validate_user_id(user_id)

        with self._lock:
            if user_id not in self._window:
                return False

            del self._window[user_id]

            return True

    def retry_after(self, user_id: str) -> int:
        """
        return how many seconds after user can retry
        0 if user can still make request
        """
        self._validate_user_id(user_id)

        with self._lock:
            if user_id not in self._window:
                return 0

            current_time = self._clock()
            self._remove_expired(user_id, current_time)

            requests = self._window[user_id]

            if len(requests) >= self.max_requests:
                # calculate when the oldest active requesti will expire
                return math.ceil(requests[0] + self._window_size - current_time)

            # 0 if request is below limit (they can make request)
            return 0

    def cleanup(self) -> int:
        with self._lock:
            count = 0

            current_time = self._clock()

            for user_id, requests in list(self._window.items()):
                self._remove_expired(user_id, current_time)
                if not requests:
                    del self._window[user_id]
                    count += 1

            return count

    def _remove_expired(self, user_id: str, timestamp: float) -> None:
        """
        helper to remove expired request
        """
        requests = self._window.get(user_id)

        while requests and timestamp >= requests[0] + self._window_size:
            requests.popleft()

    def check(self, user_id: str) -> Decision:
        """Evaluate a request atomically and return its rate limit decision."""
        self._validate_user_id(user_id)

        with self._lock:
            current_time = self._clock()

            if user_id not in self._window:
                if len(self._window) >= self.capacity:
                    oldest_user = next(iter(self._window))
                    oldest_requests = self._window[oldest_user]
                    # Protect users with active requests
                    if oldest_requests and current_time < oldest_requests[-1] + self.window_size:
                        raise CapacityExceeded(
                            f"Cannot track more than {self.capacity} users."
                        )
                    # remove the expired user
                    self._window.popitem(last=False)

                self._window[user_id] = deque()

            requests = self._window[user_id]

            self._remove_expired(user_id, current_time)

            if len(requests) >= self.max_requests:
                wait = max(1, math.ceil(requests[0] + self._window_size - current_time))

                return Decision(allowed=False, remaining=0, retry_after=wait)

            requests.append(current_time)

            self._window.move_to_end(user_id)

            return Decision(
                allowed=True, remaining=self.max_requests - len(requests), retry_after=0
            )
