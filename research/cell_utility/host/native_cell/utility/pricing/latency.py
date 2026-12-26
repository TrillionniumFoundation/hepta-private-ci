"""Measure read alternatives under one frozen generation and the same approved identity."""
from hashlib import sha256
import json
from time import perf_counter_ns

import numpy as np

from host import SHADOW
from host.native_cell.owner import check_matrix
from stream_owner import require
from .models import ordinary

PATHS = ("native","count","cached_native","cached_count")


class Reads:
    def __init__(self, owner, shadow):
        self.owner, self.shadow = owner, shadow
        with owner.host._transaction():
            owner._authorize(shadow, SHADOW)
            self.epoch = owner._epoch()

    def check(self):
        self.owner._authorize(self.shadow, SHADOW)
        require(self.epoch == self.owner._epoch(), "stale cached read")

    def read(self, name):
        if name == "native":
            return self.owner.consume(*self.shadow)
        with self.owner.host._transaction():
            self.check()
            if name == "count":
                rows = [[0,0] for _ in range(5)]
                for raw, in self.owner.db.execute("SELECT counts FROM cell_counts"):
                    for pair, delta in zip(rows, check_matrix(json.loads(raw)), strict=True):
                        pair[0] += delta[0]
                        pair[1] += delta[1]
                require(any(sum(row) for row in rows), "empty count")
        require(sha256(self.owner.worker.read_bytes()).hexdigest() == self.owner.code, "program identity")
        values = ordinary(rows) if name == "count" else self.saved[name]
        with self.owner.host._transaction():
            self.check()
        return values

    def initialize(self):
        self.saved, self.init_ns = {}, {}
        for name in ("native","count"):
            start = perf_counter_ns()
            self.saved["cached_"+name] = self.read(name)
            self.init_ns[name] = perf_counter_ns()-start
        require(self.saved["cached_native"] == self.saved["cached_count"], "different initial read")
        return self.saved["cached_count"]


def benchmark(owner, shadow):
    reads = Reads(owner, shadow)
    values = reads.initialize()
    timings = {k:[] for k in PATHS}
    for index in range(106):
        offset = index % len(PATHS)
        for name in PATHS[offset:]+PATHS[:offset]:
            start = perf_counter_ns()
            actual = reads.read(name)
            elapsed = perf_counter_ns()-start
            require(actual == values, "different benchmark output")
            if index >= 5:
                timings[name].append(elapsed)
    return dict(init_ns=reads.init_ns,
                median_ns={k:int(np.median(v)) for k, v in timings.items()},
                p95_ns={k:int(np.quantile(v, .95)) for k, v in timings.items()})
