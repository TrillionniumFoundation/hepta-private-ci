"""Exact finite-state encoder design on a dyadic objective, with a separate enumeration."""

from dataclasses import asdict, dataclass
from functools import lru_cache

import numpy as np

WIDTHS = (0, 1, 2, 3)
SCALE = 1 << 44
PRICE = 1 / 16384
PRICES = (0.0, 1 / 65536, PRICE, 1 / 4096, 1 / 1024)
STATES = 8
LEVELS = 81
ROOTS = 4
STOP = 0
ALL = (1 << STATES) - 1
MEMBER = np.array(
    [[(v >> z) & 1 for z in range(STATES)] for v in range(ALL + 1)], dtype=np.int64
)


@dataclass(frozen=True, order=True)
class Code:
    width: int
    blocks: tuple
    choices: tuple

    def __post_init__(self):
        if (
            type(self.width) is not int
            or self.width not in WIDTHS
            or len(self.blocks) != len(self.choices)
            or not 1 <= len(self.blocks) <= 2**self.width
        ):
            raise ValueError("message capacity")
        covered = 0
        for key in self.blocks:
            if type(key) is not int or not 0 < key <= ALL or covered & key:
                raise ValueError("partition")
            covered |= key
        if covered != ALL:
            raise ValueError("missing state")
        if any(type(i) is not int or i not in range(LEVELS + 1) for i in self.choices):
            raise ValueError("unknown output")
        if STOP in self.choices and (self.choices != (STOP,) or self.width):
            raise ValueError("cannot stop after observing V without paying")

    @property
    def purchase(self):
        return self.choices != (STOP,)

    def encode(self, state):
        if not self.purchase or type(state) is not int or not 0 <= state < STATES:
            raise ValueError("no such observation")
        return next(i for i, subset in enumerate(self.blocks) if subset & (1 << state))

    def decode(self, signal):
        if type(signal) is not int or not 0 <= signal < len(self.choices):
            raise ValueError("not an admitted signal")
        return self.choices[signal]

    def execute(self, read):
        if not self.purchase:
            return STOP
        evidence = read()
        signal = self.encode(evidence)
        return self.decode(signal)

    def record(self):
        return asdict(self)


FINISH = Code(0, (ALL,), (STOP,))


@lru_cache(maxsize=1)
def partitions():
    """Independent restricted-growth enumeration in order of first symbol."""
    rows = []

    def extend(prefix):
        if len(prefix) == STATES:
            blocks = tuple(
                sum(1 << k for k, item in enumerate(prefix) if item == i)
                for i in range(max(prefix) + 1)
            )
            rows.append(blocks)
            return
        for symbol in range(max(prefix) + 2):
            extend((*prefix, symbol))

    extend((0,))
    if len(rows) != len(set(rows)) or len(rows) != 4140:
        raise ArithmeticError("incomplete partition reference")
    rows.sort(key=lambda b: (len(b), b))
    array = np.zeros((len(rows), STATES), dtype=np.int64)
    for i, b in enumerate(rows):
        array[i, : len(b)] = b
    return tuple(rows), array, np.count_nonzero(array, axis=1)


def projection(mask):
    if type(mask) is not int or mask not in range(8):
        raise ValueError("unknown sensor mask")
    return tuple(
        sum(1 << i for i in range(STATES) if i & mask == v)
        for v in range(8)
        if v & mask == v
    )


@lru_cache(None)
def heads(left):
    bit = left & -left
    return tuple(i for i in range(bit, left + 1) if i & bit and i & left == i)


def solve(scores):
    """Bit-exact DP and certificate on the rounded joint value table for one root."""
    if (
        scores.shape != (STATES, LEVELS + 1)
        or not np.isfinite(scores).all()
        or np.abs(scores).max() > 1
    ):
        raise ValueError("conditional table")
    a = np.rint(scores * SCALE).astype(np.int64)
    aggregate = MEMBER @ a[:, 1:]
    actions = aggregate.argmax(1) + 1
    best = aggregate.max(1)
    stop = int(a[:, 0].sum())

    @lru_cache(None)
    def dp(left, limit):
        if left == 0:
            return 0, ()
        lead = int(best[left]), (left,)
        if limit <= 1:
            return lead
        for block in heads(left):
            if block == left:
                continue
            val, rest = dp(left ^ block, limit - 1)
            trial = int(best[block]) + val, (block, *rest)
            if (-trial[0], len(trial[1]), trial[1]) < (-lead[0], len(lead[1]), lead[1]):
                lead = trial
        return lead

    rows, indices, counts = partitions()
    all_values = best[indices].sum(1)
    unrestricted = []
    for width in WIDTHS:
        val, blocks = dp(ALL, 1 << width)
        index = int(all_values[counts <= (1 << width)].argmax())
        if (val, blocks) != (int(all_values[index]), rows[index]):
            raise ArithmeticError("independent block enumeration disagrees")
        rule = Code(width, blocks, tuple(int(actions[c]) for c in blocks))
        unrestricted.append((val, rule))
    sensors = []
    for mask in range(8):
        blocks = projection(mask)
        rule = Code(mask.bit_count(), blocks, tuple(int(actions[c]) for c in blocks))
        sensors.append((int(best[list(blocks)].sum()), rule))
    for value, rule in (*unrestricted, *sensors):
        selected = np.array([rule.decode(rule.encode(z)) for z in range(8)])
        if int(a[np.arange(STATES), selected].sum()) != value:
            raise ArithmeticError("invalid action trace")
    return (stop, FINISH), unrestricted, sensors


def choose(entries, price):
    if price not in PRICES:
        raise ValueError("unregistered price")
    cost = int(price * SCALE)
    # Prefer stopping on ties, then a narrower code and a smaller partition.
    scored = [(value - cost * rule.width, rule) for value, rule in entries]
    return min(
        scored,
        key=lambda item: (
            -item[0],
            item[1].purchase,
            item[1].width,
            len(item[1].blocks),
            item[1],
        ),
    )


def decide(solved, kind, price):
    stop, full, project = solved
    if kind == "flex":
        options = full
    elif kind == "sensor":
        options = project
    elif type(kind) is int and kind in WIDTHS:
        options = [full[kind]]
    else:
        raise ValueError("unknown policy")
    return choose([stop, *options], price)


def all_kinds(scores, price):
    solved = solve(scores)
    plans = {k: decide(solved, k, price) for k in (*WIDTHS, "sensor", "flex")}
    if plans["flex"][0] < max(x[0] for x in plans.values()):
        raise ArithmeticError("nested admissible set")
    previous = 3
    for p in PRICES:
        _, rule = decide(solved, "flex", p)
        if rule.width > previous:
            raise ArithmeticError("width increased with price")
        previous = rule.width
    return plans, solved
