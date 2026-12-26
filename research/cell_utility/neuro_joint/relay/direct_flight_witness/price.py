from collections import defaultdict
from struct import Struct

from ..direct_flight.simulator import PROFILES, check
from ..direct_flight_fare.history import INF, valid

RECORD = Struct("!HI")
SIZE = Struct("!H")
SLOTS = 384


def encode(values):
    n = len(values)
    check(n <= SLOTS and all(0 <= i < SLOTS and 0 <= v < INF for i, v in values.items()), "records")
    header = bytes([n]) if n < 255 else bytes([255])+SIZE.pack(n)
    return header+b"".join(RECORD.pack(i, v) for i, v in sorted(values.items()))


def decode(payload):
    check(len(payload) > 0, "empty frame")
    n, offset = payload[0], 1
    if n == 255:
        check(len(payload) >= 3, "extended size")
        n, offset = SIZE.unpack_from(payload, 1)[0], 3
        check(255 <= n <= SLOTS, "extension")
    check(len(payload) == offset+n*6, "count")
    out = dict(RECORD.iter_unpack(payload[offset:]))
    check(len(out) == n and encode(out) == payload, "unique canonical prices")
    return out


class Cell:
    def __init__(self, roster):
        self.roster = roster
        self.legs = set()
        self.start = defaultdict(list)
        self.end = defaultdict(list)
        self.price = {}
        self.direct = {}

    def combine(self, a, b):
        u, _, _, end, mask, lo, hi = a
        _, v, begin, _, m, x, y = b
        if u == v or begin < end+2700 or (u, v) not in self.roster:
            return
        for j, (cabin, n) in enumerate(PROFILES):
            if mask & m & (1 << j):
                i = 3*self.roster[u, v]+j
                total = (lo+x if cabin == "economy" else hi+y)*n
                check(total < INF, "price overflow")
                self.price[i] = min(self.price.get(i, INF), total)

    def add(self, rows):
        for r in rows:
            if r in self.legs:
                continue
            check(valid(r), "leg fields")
            self.legs.add(r)
            u, v, _, _, mask, low, high = r
            for a in self.end[u]:
                self.combine(a, r)
            for b in self.start[v]:
                self.combine(r, b)
            self.start[u].append(r)
            self.end[v].append(r)
            if (u, v) in self.roster:
                for j, (cabin, n) in enumerate(PROFILES):
                    if mask & (1 << j):
                        total = n*(low if cabin == "economy" else high)
                        slot = 3*self.roster[u, v]+j
                        check(total < INF, "direct overflow")
                        self.direct[slot] = max(self.direct.get(slot, -1), total)

    def proposals(self, previous, gate):
        return {i: value for i, value in self.price.items()
                if value < previous.get(i, INF) and (not gate or value < self.direct.get(i, -1))}


def publish(cells, previous, gate, reverse):
    peers = range(7, 0, -1) if reverse else range(1, 8)
    proposals = [c.proposals(previous, gate) for c in cells]
    updated = previous | proposals[0]
    up = down = 0
    for i in peers:
        payload = encode(proposals[i])
        up += len(payload)
        for slot, value in decode(payload).items():
            updated[slot] = min(updated.get(slot, INF), value)
    for i in peers:
        known = previous | proposals[i]
        missing = {k: v for k, v in updated.items() if v < known.get(k, INF)}
        payload = encode(missing)
        down += len(payload)
        check(known | decode(payload) == updated, "exact price recovery")
    return updated, up, down
