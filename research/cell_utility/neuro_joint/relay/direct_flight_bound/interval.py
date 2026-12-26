"""Two independent support reachability relaxations and a realizable witness."""
from dataclasses import dataclass
from ..direct_flight.simulator import check


@dataclass(frozen=True, slots=True)
class Event:
    slot: int
    coverage: tuple
    success: tuple
    feasible: tuple


@dataclass(frozen=True, slots=True)
class Day:
    target: int
    rounds: tuple
    size: int


@dataclass(frozen=True, slots=True)
class Bound:
    actions: bytes
    low: int
    high: int
    possible: int
    guaranteed: int


def triples(bits, size):
    result = 0
    for start in range(0, size, 3):
        if bits & (7 << start):
            result |= 7 << start
    return result


def packed(day, low, high):
    x, size = day.target, day.size
    check((low & ~high) == 0 and 0 <= high < 1 << size, "opening bounds")
    possible = guaranteed = 0
    actions = bytearray()
    for batch in day.rounds:
        cover = must = 0
        for e in batch:
            bit = 1 << e.slot
            d = bool(bit & (high | (possible & x)))
            t = bool(bit & (~low | (possible & ~x)))
            check(d or t, "nonempty action")
            actions.append(d+2*t)
            u, v = e.coverage
            cover |= (u if d else 0) | (v if t else 0)
            must |= u & v if d and t else (u if d else v)
        possible |= cover
        guaranteed |= must
    guaranteed |= triples(low, size)
    check(guaranteed & ~possible == 0, "coverage order")
    return Bound(bytes(actions), (low & ~possible) | (x & (guaranteed | low)),
                 (high & ~guaranteed) | (x & possible), possible, guaranteed)


def positions(bits):
    return {i for i in range(bits.bit_length()) if bits >> i & 1}


def encode(indices):
    return sum(2**i for i in indices)


def scalar(day, low, high):
    maybe, certain, labels = set(), set(), []
    initial = [set(range((low >> j) & 1, 1+((high >> j) & 1))) for j in range(day.size)]
    actual = [(day.target >> j) & 1 for j in range(day.size)]
    for batch in day.rounds:
        incoming = []
        for event in batch:
            i = event.slot
            options = initial[i].copy()
            if i in maybe:
                options.add(actual[i])
            names = [1-v for v in sorted(options)]
            labels.append(sum(1 << a for a in names))
            incoming.append([positions(event.coverage[a]) for a in names])
        for answers in incoming:
            maybe.update(set.union(*answers))
            certain.update(set.intersection(*answers))
    for j in range(0, day.size, 3):
        if {1} in initial[j:j+3]:
            certain.update(range(j, j+3))
    lo, hi = [], []
    for i, start in enumerate(initial):
        ending = set() if i in certain else start.copy()
        if i in maybe:
            ending.add(actual[i])
        if min(ending):
            lo.append(i)
        if max(ending):
            hi.append(i)
    return Bound(bytes(labels), encode(lo), encode(hi), encode(maybe), encode(certain))


def witness(day, opening, cert):
    state, decisions = opening, bytearray()
    for batch in day.rounds:
        effects = 0
        for item in batch:
            arm = 1-((state >> item.slot) & 1)
            check(cert.actions[len(decisions)] & (1 << arm), "witness action")
            effects |= item.coverage[arm]
            decisions.append(arm)
        state = (state & ~effects) | (day.target & effects)
    check(not cert.low & ~state and not state & ~cert.high, "witness endpoint")
    return bytes(decisions), state
