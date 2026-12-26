"""Union sufficient statistics, including exact deactivation of shared supports."""
from collections import defaultdict
from dataclasses import dataclass
from itertools import permutations

import numpy as np

from flex_data import INF, NAMES
from table_dp import SPLITS, aggregate
from teachers import require

FULL = (1 << len(NAMES))-1
BITS = tuple(1 << i for i in range(len(NAMES)))


def check_mask(mask):
    require(type(mask) is int and 0 <= mask <= FULL, "source mask")


def supports(shards):
    """Only identical tasks under the pinned simulator and objective may coalesce."""
    require(set(shards) == set(BITS), "all owners")
    data = {}
    owners = defaultdict(int)
    for bit, part in shards.items():
        require(type(bit) is int and part, "shard")
        for key, quote in part.items():
            require(isinstance(key, tuple) and len(key) == 5 and isinstance(quote, tuple)
                    and len(quote) == 6 and all(type(x) is int and 0 < x <= INF for x in quote),
                    "task format")
            require(data.setdefault(key, quote) == quote, "incompatible environment or labels")
            owners[key] |= bit
    groups = defaultdict(list)
    for key in sorted(data):
        groups[owners[key]].append(data[key])
    return dict(groups)


def stats(rows):
    table = np.array(rows, dtype=np.int64)
    return tuple(aggregate(table, cut) for cut in SPLITS)


def equal(left, right):
    return len(left) == len(right) and all(np.array_equal(x, y) for x, y in zip(left, right))


@dataclass(frozen=True)
class SupportIndex:
    by_set: dict

    @classmethod
    def build(cls, shards):
        groups = supports(shards)
        entries = {m: stats(rows) for m, rows in groups.items()}
        require(sum(int(v[0][0, 0]) for v in entries.values()) <= 65535, "too many tasks")
        for tensors in entries.values():
            for v in tensors:
                v.flags.writeable = False
        return cls(entries)

    def empty(self):
        return tuple(np.zeros_like(v) for v in next(iter(self.by_set.values())))

    def move(self, counts, before, after):
        check_mask(before)
        check_mask(after)
        require(len(counts) == len(SPLITS), "table count")
        result = tuple(x.copy() for x in counts)
        for m, tensors in self.by_set.items():
            sign = int(bool(m & after))-int(bool(m & before))
            if sign:
                for v, update in zip(result, tensors, strict=True):
                    require(v.shape == update.shape and v.dtype == np.int64, "table shape")
                    v += sign * update
        require(all((v >= 0).all() and (v[:, 1] <= v[:, 0]).all()
                    and v[0, 0] == result[0][0, 0] for v in result), "bad transition")
        return result

    def total(self, mask):
        return self.move(self.empty(), 0, mask)


def from_scratch(shards, mask):
    check_mask(mask)
    require(mask != 0, "empty training population")
    unique = {}
    for bit in BITS:
        if bit & mask:
            unique.update(shards[bit])
    return stats([unique[k] for k in sorted(unique)])


def recheck(index, shards):
    totals = {0: index.empty()}
    for m in range(1, FULL+1):
        totals[m] = from_scratch(shards, m)
        require(equal(totals[m], index.total(m)), "raw retraining disagreement")
    edges = []
    for m, original in totals.items():
        for bit in BITS:
            if m & bit:
                continue
            target = m | bit
            require(equal(index.move(original, m, target), totals[target])
                    and equal(index.move(totals[target], target, m), original), "edge")
            n = int(totals[target][0][0, 0]-original[0][0, 0])
            naive = tuple(v-u for v, u in zip(totals[target], totals[bit], strict=True))
            over = int(original[0][0, 0]-naive[0][0, 0])
            require(over == int(totals[bit][0][0, 0])-n >= 0
                    and equal(naive, original) == (over == 0), "naive drop")
            edges.append(dict(before=m, bit=bit, new_tasks=n, overdeleted=over))
    return totals, edges


def growth(scores):
    """Count each directed edge once, and also report path-level monotonicity."""
    totals = defaultdict(int)
    for a in range(FULL+1):
        for b in BITS:
            if a & b:
                continue
            d = scores[a | b]["net"] - scores[a]["net"]
            totals["improve" if d > 0 else "harm" if d < 0 else "tie"] += 1
    paths = []
    for order in permutations(BITS):
        mask = 0
        prefix = [scores[mask]["net"]]
        for bit in order:
            mask |= bit
            prefix.append(scores[mask]["net"])
        paths.append(any(v < u for u, v in zip(prefix, prefix[1:])))
    return dict(edges=dict(totals), regressing_orders=sum(paths), orders=len(paths))
