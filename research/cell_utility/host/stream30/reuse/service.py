"""Private in-memory lookup scope with a two-step local result admission."""
from collections import OrderedDict
from dataclasses import dataclass
from time import perf_counter_ns as now, process_time_ns as cpu

from prefix import encoded
from stream_owner import require
from ..connection.public import DIRECT, CONNECTION
from ..connection.archive import key_of

STYLES = {"raw": -1, "merge": 0, "one": 1, "four": 4}


def count_only(rows, key):
    method, a, b, day = key
    count = 0
    for flight in rows.values():
        if flight["origin"] != a or flight["dates"].get(day, {}).get("status") != "available":
            continue
        if method == DIRECT:
            count += flight["destination"] == b
            continue
        arrive = flight["scheduled_arrival_time_est"]
        then = "2024-05-"+str(int(day[-2:])+1) if "+1" in arrive else day
        via = flight["destination"]
        for tail in rows.values():
            if (tail["origin"] == via and tail["destination"] == b and
                    tail["scheduled_departure_time_est"] >= arrive and
                    tail["dates"].get(then, {}).get("status") == "available"):
                count += 1
    return count


def fetch(engine, rows, contract, key):
    if contract == "count":
        return count_only(rows, key)
    if key[0] == DIRECT:
        return [f.model_dump() for f in engine.search_direct_flight(*key[1:])]
    return [[f.model_dump() for f in route] for route in engine.search_onestop_flight(*key[1:])]


@dataclass(frozen=True)
class Scope:
    epoch: int
    version: int
    stage: int
    contract: str
    strategy: str
    read: bool
    merge: bool
    reuse: bool
    review: bool


class Ledger:
    def __init__(self, engine, rows):
        self.engine, self.rows = engine, rows
        self.scope = self.pending = None
        self.keep = OrderedDict()
        self.high = 0
        self.last = 0

    def open(self, scope):
        require(scope.epoch > self.high and scope.contract in ("full", "count") and
                scope.strategy in STYLES and scope.stage > 0 and scope.version > 0, "new lease only")
        self.close()
        self.scope = scope
        self.high = scope.epoch
        self.last = 0

    def close(self):
        self.keep.clear()
        self.pending = self.scope = None

    def check(self, scope):
        if self.scope != scope or not scope.read or not scope.review:
            raise PermissionError("read or scope invalid")

    def request(self, scope, seq, batch):
        self.check(scope)
        require(self.pending is None and batch and seq == self.last+1, "one pending result")
        actual = STYLES[scope.strategy]
        merge = scope.merge and actual >= 0
        prior = scope.reuse and actual > 0
        prepared = {}
        results = []
        scans = hits = copies = latency = used = 0
        for key in batch:
            method, a, b, day = key
            require(method in (DIRECT, CONNECTION) and
                    key_of(dict(arguments=dict(origin=a, destination=b, date=day))) == key[1:], "scope key")
            if merge and key in prepared:
                value = prepared[key]
                copies += 1
            elif prior and key in self.keep:
                value = self.keep[key]
                hits += 1
            else:
                t, c = now(), cpu()
                result = fetch(self.engine, self.rows, scope.contract, key)
                used += cpu()-c
                latency += now()-t
                value = encoded(result).decode('ascii')
                scans += 1
            if merge:
                prepared[key] = value
            results.append(value)
        self.pending = seq, batch, results
        return results, [scans, hits, copies, latency, used]

    def settle(self, scope, seq, confirmed):
        self.check(scope)
        require(self.pending is not None and self.pending[0] == seq, "matching pending batch")
        _, batch, results = self.pending
        self.pending = None
        if confirmed is not True:
            self.close()
            return 0, 0
        self.last = seq
        cap = STYLES[scope.strategy]
        if cap > 0 and scope.reuse:
            for key, value in zip(batch, results, strict=True):
                self.keep[key] = value
                self.keep.move_to_end(key)
                if len(self.keep) > cap:
                    self.keep.popitem(last=False)
        return len(self.keep), sum(len(encoded(k))+len(v) for k, v in self.keep.items())
