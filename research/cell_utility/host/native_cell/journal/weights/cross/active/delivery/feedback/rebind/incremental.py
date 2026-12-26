"""Incremental reference. Prior rows are never sufficient to authorize an update."""
from collections import Counter
from time import perf_counter_ns as clock

from prefix import root
from stream_owner import require
from .......bridge import one_vote
from ......codec import Stamp, digest
from ...port import pack
from ..ledger import Snapshot
from ..policy import Policy, TEST, restrict


class Incremental:
    def __init__(self):
        self.clear()

    def clear(self):
        self.rows = self.labels = ()
        self.epoch = self.state = self.weights = None

    def build(self, owner, stats):
        with owner.host._transaction():
            owner._valid()
            rows = tuple(owner.db.execute(
                "SELECT e.task,e.slot,e.first,c.counts,c.unit,e.use,e.role "
                "FROM entry e JOIN claim a ON a.task=e.task JOIN cell_counts c ON c.lease=e.owner "
                "WHERE a.done=1 ORDER BY c.rowid"))
            epoch = owner._epoch()
        require(digest(owner.binary.read_bytes()) == owner.identity and owner.mode == "vote",
                "changed program")
        extend = (self.epoch is not None and self.epoch+1 == epoch
                  and len(rows) == len(self.rows)+1 and self.rows == rows[:-1])
        labels = list(self.labels) if extend else []
        for task, x, first, raw, _, purpose, role in (rows[-1:] if extend else rows):
            require(task in owner.grants and purpose == owner.purpose
                    and (role == "service") == (x in TEST), "approved support")
            labels.append((x, first ^ int(one_vote(raw) == "D")))
        model = Policy("vote", () if extend else labels)
        if extend:
            model.state = restrict(self.state, *labels[-1])
        same = extend and model.state == self.state
        raw = self.weights if same else model.weights()
        units = [row[4] for row in rows]
        stamp = Stamp(epoch+1, root([owner.purpose, epoch, units, labels]))
        bundle = pack(stamp, raw)
        with owner.host._transaction():
            owner._valid()
            require(owner._epoch() == epoch, "stale evidence")
            owner.pin = bundle.pin
        self.rows, self.labels = rows, tuple(labels)
        self.epoch, self.state, self.weights = epoch, model.state, raw
        stats.update(append=int(extend), reuse=int(same), full=int(not extend))
        return Snapshot(bundle, len(rows))


class Paired:
    def __init__(self, index):
        self.next = index
        self.incremental = Incremental()

    def compile(self, owner, group, measurements, *, withdrawal=False):
        if withdrawal:
            self.incremental.clear()
        descriptions = {}
        timings = {}
        flags = Counter()
        for key in (("original", "delta") if self.next % 2 == 0 else ("delta", "original")):
            start = clock()
            snap = owner.compile() if key == "original" else self.incremental.build(owner, flags)
            timings[key] = clock()-start
            descriptions[key] = snap
        require(descriptions["original"] == descriptions["delta"], "different publications")
        result = descriptions["original" if self.next % 2 == 0 else "delta"]
        self.next += 1
        cached = group.jobs[-1].held
        if group.generation is None:
            kind = "first"
        elif cached is None:
            kind = "fresh"
        elif cached == result.bundle.weights:
            kind = "same"
        else:
            kind = "changed"
        measurements["host"][kind].update(**timings, **flags, n=1)
        if withdrawal:
            require(flags["full"] == 1, "rebuild on withdrawal")
        group.bind(owner, result, measurements, kind)
        return result, kind
