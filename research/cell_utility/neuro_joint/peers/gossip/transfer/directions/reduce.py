"""Membership uses only the fixed-coordinate prior table, never validation data."""
from typing import NamedTuple

import numpy as np

from ..compact.fields import D, N, SLOTS
from ..projection.equal import SIZES
from ..selector import check
from ..support.protocol import KEEP, OMIT, eligible


GROUPS = 16
UP, DOWN = 255, 63
METHODS = ("axis", "walsh", "ward")
SEEDS = tuple(range(2412354, 2412386))
LIVE = tuple((rule, 0) for rule in METHODS) + (
    ("random", SEEDS[0]), ("pool", 0), ("fallback", 0))


class Frame(NamedTuple):
    values: np.ndarray
    counts: np.ndarray | None
    wide: bool
    route: np.ndarray | None = None


def children(i):
    return [x for x in (2*i+1, 2*i+2) if x < N]


def count(i):
    return min(GROUPS, SIZES[i])


def sylvester():
    h = np.ones((1, 1), dtype=np.int64)
    for _ in range(4):
        h = np.block([[h, h], [h, -h]])
    return h


HADAMARD = sylvester()


def bisect(values, weights):
    # All comparisons are integral. Each group contains incoming centroids.
    ids = np.zeros(len(values), dtype=int)
    for k in range(1, GROUPS):
        mass = np.bincount(ids, weights=weights, minlength=k).astype(np.int64)
        sums = np.zeros((k, values.shape[1]), dtype=np.int64)
        square = np.zeros_like(sums)
        np.add.at(sums, ids, values * weights[:, None])
        np.add.at(square, ids, values**2 * weights[:, None])
        score = mass[:, None] * square - sums**2
        selected, col = divmod(int(score.argmax()), values.shape[1])
        if score[selected, col] == 0:
            sizes = np.bincount(ids, minlength=k)
            members = np.flatnonzero(ids == sizes.argmax())
            ids[members[len(members)//2:]] = k
        else:
            right = (ids == selected) & (values[:, col] * mass[selected] > sums[selected, col])
            ids[right] = k
    return ids


def ward(values, weights):
    ids = np.arange(len(values))
    mass = weights.copy()
    sums = values * mass[:, None]
    while len(mass) > GROUPS:
        i, j = np.triu_indices(len(mass), k=1)
        difference = sums[i] * mass[j, None] - sums[j] * mass[i, None]
        cost = (difference**2).sum(axis=1) / (mass[i]*mass[j]*(mass[i]+mass[j]))
        chosen = int(cost.argmin())
        left, right = i[chosen], j[chosen]
        ids[ids == right] = left
        ids[ids > right] -= 1
        mass[left] += mass[right]
        sums[left] += sums[right]
        mass = np.delete(mass, right)
        sums = np.delete(sums, right, axis=0)
    return ids


def membership(rule, i, x, weights, seed):
    if len(x) <= GROUPS:
        return np.arange(len(x))
    if rule == "axis":
        return bisect(x, weights)
    if rule == "walsh":
        return bisect(x @ HADAMARD, weights)
    if rule == "ward":
        return ward(x, weights)
    check(rule == "random", "unknown reduction")
    order = np.random.default_rng([seed, i]).permutation(len(x))
    groups = np.empty(len(x), dtype=int)
    groups[order] = np.arange(len(x)) % GROUPS
    return groups


def own(prior, counts, rule):
    if rule == "pool":
        return Frame(counts.copy(), None, bool(counts[:, OMIT].any()))
    witness = sum(1 << int(j) for j in np.flatnonzero(counts[0]))
    compact = eligible(prior, None if rule == "fallback" else witness)
    return Frame(np.rint(prior[None, :] * UP).astype(np.int64), np.ones(1, dtype=int), not compact)


def gather(i, local, incoming, rule, seed):
    check(len(incoming) == len(children(i)), "missing child")
    tables = [local, *incoming]
    wide = any(t.wide for t in tables)
    if rule == "pool":
        merged = np.stack([t.values for t in tables]).sum(axis=0)
        check((merged <= 65535).all(), "pool overflow")
        return Frame(merged, None, wide), None
    x = np.concatenate([t.values for t in tables])
    weights = np.concatenate([t.counts for t in tables])
    selection = membership("axis" if rule == "fallback" else rule, i, x[:, KEEP], weights, seed)
    m = np.bincount(selection, weights=weights, minlength=count(i)).astype(np.int64)
    check(len(m) == count(i) and m.sum() == SIZES[i] and (m > 0).all(), "empty or bad cluster")
    sums = np.zeros((count(i), D), dtype=np.int64)
    np.add.at(sums, selection, x * weights[:, None])
    means = (2*sums + m[:, None]) // (2*m[:, None])
    return Frame(means, m, wide), selection


def root(frame):
    if frame.counts is None:
        return frame
    out = (2*frame.values*DOWN + UP) // (2*UP)
    return Frame(out, frame.counts, frame.wide, np.arange(GROUPS))


def route(i, assignment, message):
    if message.counts is None:
        return None, [message] * len(children(i))
    positions = message.route[assignment]
    pos, outgoing = 1, []
    for child in children(i):
        k = count(child)
        outgoing.append(message._replace(route=positions[pos:pos+k]))
        pos += k
    check(pos == len(positions), "routing coverage")
    return int(positions[0]), outgoing


def slots(model):
    result = np.zeros((2, 64), dtype=np.int64)
    for x, n in model.counts.items():
        pos = 32*x[0] + 16*x[11] + 8*x[2] + 4*x[3] + 2*x[4] + x[5]
        result[:, pos] += (n, model.positive[x])
    check(result[0, SLOTS].sum() == sum(model.counts.values()), "unreachable observed coordinate")
    return result[:, SLOTS]


def pooled(values):
    n, k = values
    check(values.shape == (2, D) and (n >= k).all() and (k >= 0).all(), "counts")
    coarse = SLOTS // 8
    base = ((np.bincount(coarse, weights=k, minlength=8) + 2) /
            (np.bincount(coarse, weights=n, minlength=8) + 4))
    return np.rint(((k + 4*base[coarse]) / (n+4)) * 65535) / 65535
