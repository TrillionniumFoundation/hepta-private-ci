"""Generated immutable data, consent checks, integer kernels, and an independent row-major check."""
from dataclasses import dataclass
from time import perf_counter_ns as now, process_time_ns as cpu

import numpy as np

from stream_owner import require
from ..consume.local import Generic, Key, body, SIZE


DIM = 8


class Source:
    def __init__(self, n):
        self.n = n
        self.slabs = {}
        self.probes = {}
        rng = np.random.default_rng(134910)
        for version in (1, 2):
            for site in range(SIZE):
                a = rng.integers(256, size=(DIM, n), dtype=np.uint8)
                a.flags.writeable = False
                b = rng.integers(256, size=(SIZE, DIM), dtype=np.uint8)
                b.flags.writeable = False
                self.slabs[site, version] = a
                self.probes[site, version] = b

    def read(self, key, check):
        check()
        return self.slabs[key.site, key.version], self.probes[key.site, key.version][key.method]


class Grants:
    """A separate pre-read permission. Demand and full-menu access are distinct."""
    def __init__(self, *, demand=False, preview=False, complete=False):
        self.demand, self.preview, self.complete = demand, preview, complete

    def check(self, kind):
        if self.demand is not True or (kind == "spec" and self.preview is not True) or (
                kind == "warm" and self.complete is not True):
            raise PermissionError("local reference use not approved")
        require(kind in ("warm", "spec", "direct", "lazy"), "unknown purpose")


@dataclass(frozen=True)
class Challenge:
    context: int
    key: Key
    points: list
    expected: int


def oracle(source, task, *, approved=False):
    if approved is not True:
        raise PermissionError("no independent scoring grant")
    key = task.key
    x = source.slabs[key.site, key.version]
    target = source.probes[key.site, key.version][key.method].astype(np.int32)
    radius = 430+task.expected % 450
    answer = 0
    for i in range(0, x.shape[1], 32768):
        rows = np.ascontiguousarray(x[:, i:i+32768].T, dtype=np.int32)
        difference = np.maximum(rows, target)-np.minimum(rows, target)
        answer += int((difference.sum(axis=1) <= radius).sum())
    return Challenge(task.context, key, task.points, answer)


@dataclass
class Index:
    data: object
    prepared: int = 0


class Kernel:
    def __init__(self, n):
        self.d = np.empty(n, dtype=np.int16)
        self.scratch = np.empty_like(self.d)
        self.hit = np.empty(n, dtype=np.bool_)

    def compute(self, data, target, radius):
        # Every distance is at most 2040. Avoid a full 8 by n temporary.
        for j in range(DIM):
            out = self.scratch if j else self.d
            np.subtract(data[j], int(target[j]), out=out, dtype=np.int16)
            np.abs(out, out=out)
            if j:
                np.add(self.d, out, out=self.d)
        if radius is None:
            hist = np.bincount(self.d, minlength=DIM*255+1)
            return Index(np.cumsum(hist, dtype=np.int64))
        np.less_equal(self.d, radius, out=self.hit)
        return int(np.count_nonzero(self.hit))


def reduce(key, version, values):
    return 430+Generic.verify(key, body(key, version, values)) % 450


def measured(kernel, source, key, check, meter, kind, radius=None):
    start, used = now(), cpu()
    check()
    slab, vector = source.read(key, check)
    meter["reads"] += 1
    meter["row_bytes"] += slab.nbytes+vector.nbytes
    value = kernel.compute(slab, vector, radius)
    meter[kind] += 1
    meter[kind+"_cpu"] += cpu()-used
    meter[kind+"_ns"] += now()-start
    try:
        check()
    except PermissionError:
        if kind == 'spec':
            meter['unused'] += 1
        raise
    return value
