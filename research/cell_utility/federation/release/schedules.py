"""Fixed, public task slots. Exact rank and fair-bit information for noiseless sums."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import comb, log, log2, sqrt

import numpy as np

from prefix import root
from student.retail import check

from ..blocks import SIZE, bucket

N = 76
EXPIRE = 16
DIM = SIZE // 2
DELTA = 1e-6
REPEATS = 32
CLIPS = (16, 64, 256)
EPS = (2, 8)


@dataclass(frozen=True)
class Schedule:
    name: str
    messages: tuple
    final: tuple
    delay: int | None
    owner_vector_ops: int
    receiver_vector_ops: int

    def matrix(self):
        rows = np.zeros((len(self.messages), N), dtype=np.int64)
        for i, group in enumerate(self.messages):
            rows[i, list(group)] = 1
        check(np.array_equal(rows[list(self.final)].sum(axis=0), np.arange(N) >= EXPIRE),
              "final population drift")
        return rows


def schedules(keys):
    check(len(keys) == len(set(keys)) == N, "task roster")
    check(list(keys) == sorted(keys, key=lambda k: root(["release-v1", k])), "fixed order")
    final = tuple(range(EXPIRE, N))
    for size in (1, 4, 16):
        messages = tuple(tuple(range(i, N)) for i in range(0, EXPIRE + 1, size))
        yield Schedule(f"global_{size}", messages, (len(messages) - 1,), size - 1, N - 1 + EXPIRE, 0)
    groups = tuple(tuple(j for j, key in enumerate(keys) if bucket(key) == i) for i in range(8))
    check(all(groups), "empty partition")
    latest = tuple(tuple(j for j in group if j >= EXPIRE) for group in groups)
    yield Schedule("fixed_8", groups + latest, tuple(range(8, 16)), 15, N - 8 + EXPIRE, 14)
    cohorts = tuple(tuple(range(i, i + 4)) for i in range(0, EXPIRE, 4)) + (final,)
    yield Schedule("disjoint", cohorts, (4,), 3, N - 5, 8)
    yield Schedule("final", (final,), (0,), None, len(final) - 1, 0)


def rank(rows):
    """Exact elimination over rational numbers, with row pivots in encounter order."""
    basis = []
    for row in rows:
        residual = [Fraction(int(x)) for x in row]
        for index, pivot in basis:
            if residual[index]:
                residual = [x - residual[index] * y for x, y in zip(residual, pivot, strict=True)]
        if any(residual):
            first = next(i for i, x in enumerate(residual) if x)
            basis.append((first, [x / residual[first] for x in residual]))
    return len(basis)


@lru_cache(maxsize=None)
def entropy(n):
    probabilities = [comb(n, k) / 2**n for k in range(n + 1)]
    return -sum(p * log2(p) for p in probabilities)


def disclosure(a):
    patterns = Counter(tuple(col) for col in a.T if col.any())
    check(rank(patterns) == len(patterns), "dependent pattern classes")
    sizes = sorted(patterns.values())
    # Each independent pattern yields a separate sum. All-zero columns are silent.
    informations = [entropy(n) - entropy(n - 1) for n in sizes]
    return dict(rank=len(sizes), group_sizes=sizes, linear_singletons=sizes.count(1),
                silent=int((a.sum(axis=0) == 0).sum()),
                transcript_bits=sum(map(entropy, sizes)),
                mean_slot_bits=sum(m * x for m, x in zip(sizes, informations, strict=True)) / a.shape[1],
                max_slot_bits=max(informations, default=0))


def describe(schedule):
    a = schedule.matrix()
    return dict(messages=len(a), final_sum_terms=len(schedule.final),
                max_releases_per_task=int(a.sum(axis=0).max()),
                delay_in_removal_events=schedule.delay, measured_on_initial=bool(schedule.delay is not None),
                owner_add_or_subtract=schedule.owner_vector_ops,
                recipient_add_or_subtract=schedule.receiver_vector_ops,
                logical_uint16_bytes=len(a) * SIZE, logical_float64_bytes=len(a) * DIM * 8,
                noise_draws=len(a) * DIM, exact=disclosure(a))


def distance(eps):
    z = sqrt(2 * log(1 / DELTA))
    return sqrt(z * z + 2 * eps) - z


def bound(d):
    return d * d / 2 + sqrt(2 * log(1 / DELTA)) * d


def composition(count):
    all_releases = sqrt(count * len(CLIPS) * REPEATS * sum(distance(eps)**2 for eps in EPS))
    return dict(delta=DELTA, normalized_distance_grid=all_releases, epsilon_grid=bound(all_releases),
                epsilon_32_repeats={str(eps): bound(distance(eps) * sqrt(REPEATS)) for eps in EPS})
