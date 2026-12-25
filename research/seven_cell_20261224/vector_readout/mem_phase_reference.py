"""Independent deque reference for the fixed phase memory contract."""
from collections import deque

Q = 1 << 24
CAPACITY = 168
MAX_WORD = (1 << 64) - 1
MAGIC = 0x484D5031


class PhaseMemoryReference:
    def __init__(self, features, period):
        if type(features) is not int or not 1 <= features <= 64:
            raise ValueError("features outside 1..64")
        if type(period) is not int or not 1 <= period <= MAX_WORD:
            raise ValueError("period must be a positive u64")
        self.features, self.period = features, period
        self.history = deque(maxlen=CAPACITY)
        self.last_tick = None
        self.gaps = 0
        self.accepted_in_segment = 0

    def step(self, tick, current):
        if type(tick) is not int or not 0 <= tick <= MAX_WORD:
            raise ValueError("tick must be u64")
        if len(current) != self.features or any(type(x) is not int or not 0 <= x <= 2 * Q for x in current):
            raise ValueError("invalid encoded row")
        if self.last_tick is not None and tick <= self.last_tick:
            raise ValueError("time must increase")
        gap = self.last_tick is not None and tick - self.last_tick != self.period
        if gap and self.gaps == MAX_WORD:
            raise ValueError("gap counter would overflow")
        if gap:
            self.history.clear()
            self.accepted_in_segment = 0
            self.gaps += 1
        self.history.append(tuple(current))
        self.accepted_in_segment += 1
        self.last_tick = tick
        ready = len(self.history) == CAPACITY
        lags = [*self.history[0], *self.history[5]] if ready else [Q] * (2 * self.features)
        return [int(ready), len(self.history), self.accepted_in_segment % CAPACITY, self.gaps, *lags]
