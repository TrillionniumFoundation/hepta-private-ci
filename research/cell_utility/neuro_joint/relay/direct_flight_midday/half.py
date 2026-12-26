"""Retain insertion suppression and same-day evidence across a publication."""
from dataclasses import dataclass
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import update
from ..direct_flight_delay.route import GLOBAL, USERS, accumulate, synchronize
from ..direct_flight_stream.state import merge

ORDER = (8, 1, 2, 4, 12, 24)
EMPTY = ((),)*8


@dataclass(frozen=True, slots=True)
class State:
    opening: int
    published: int
    history: tuple = EMPTY


@dataclass(frozen=True, slots=True)
class Half:
    end: State
    actions: bytes
    up: int
    down: int
    exchanges: int
    scans: int
    feasible: int
    trace: str

    @property
    def wire(self):
        return self.up+self.down+70*self.exchanges


def encode(history):
    return tuple(tuple(sorted(v.items())) for v in history)


def change(h, periods=ORDER):
    check(0 <= h <= 384, "drift")
    return min(periods, key=lambda k: 70000*h*(k-1)+384*70*(24//k))


def half(src, entry, batches, k, reverse, reset=False):
    check(k in ORDER and len(batches) == 24 and len(entry.history) == 8, "midpoint schema")
    carried = [dict(v) for v in entry.history]
    check(update(entry.opening, merge(carried)) == entry.published, "valid carry")
    seen = [{} for _ in USERS] if reset else [v.copy() for v in carried]
    pending = [set() for _ in USERS]
    base = [entry.published if reset else entry.opening]*8
    published = [entry.published]*8
    current = published.copy()
    actions, traces = bytearray(), []
    up = down = scans = feasible = 0
    for r, batch in enumerate(batches):
        arms = [1 ^ ((current[i] >> idx) & 1) for i, (_, idx, _) in enumerate(batch)]
        ordered = [None]*8
        for i, (q, _, j) in enumerate(batch):
            arm = arms[i]
            ordered[j] = arm
            receipt = src.selected(q, arm)
            scans += receipt.scans
            feasible += receipt.price is not None
            current[i] = update(current[i], receipt.facts)
            accumulate(seen[i], pending[i], receipt.facts)
        actions.extend(ordered)
        if (r+1) % k == 0:
            published, u, d = synchronize(GLOBAL, base, published, current, seen, pending, reverse)
            check(len(set(published)) == 1, "half publication")
            # Even the cold uploader validates against the complete preceding history.
            if reset:
                check(update(entry.opening, merge(carried+seen)) == published[0], "full-day evidence")
            current = published.copy()
            up += u
            down += d
            pending = [set() for _ in USERS]
            traces.append((published[0], u, d))
    check(not any(pending) and len(actions) == 192, "half complete")
    if reset:
        seen = [merge(pair) for pair in zip(carried, seen, strict=True)]
    state = State(entry.opening, published[0], encode(seen))
    return Half(state, bytes(actions), up, down, 24//k, scans, feasible, digest([traces, actions.hex()]))
