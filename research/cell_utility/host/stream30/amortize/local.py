"""One-task scratch, an approved count readout, and a local two-exchange client."""
from concurrent.futures import Future
import json
from time import perf_counter_ns as now

import numpy as np

from stream_owner import require
from ..consume.learn import LABELS, Reader, translate
from ..consume.local import Approval, Key
from ..dispatch.compact import authorized
from ..lookup.index import Grants, Index
from ..lookup.service import Search
from ..lookup.wire import Link, Receiver, encode

MODES = "GLUICJKVFR"
JOINED = "JKVFR"
LEARNED = "CJKV"


def counted(stats):
    table = []
    for c in range(6):
        # Last-action flag in positions 8..23. The method target occupies columns 65 onward.
        counts = stats[1, 8+1+c, 65:]
        require(len(counts) == len(LABELS), "wrong vocabulary")
        winners = np.flatnonzero(counts == counts.max())
        table.append(translate(LABELS[int(winners[0])]) if len(winners) == 1 else None)
    return tuple(table)


class Small(Reader):
    def __init__(self, path, owner):
        super().__init__(path, owner, "S")
        try:
            with self.host._transaction():
                _, total, _ = authorized(self.endpoint, self.source, self.view, self.revision)
                self.table = counted(total)
        except BaseException:
            self.close()
            raise


class Pending:
    def __init__(self, kernel):
        self.owner = kernel

    def __getitem__(self, radius):
        np.less_equal(self.owner.d, radius, out=self.owner.hit)
        return np.count_nonzero(self.owner.hit)


class Once(Search):
    """One immutable pending method, aliasing a single query's workspace only until demand."""
    def build(self, key, origin):
        require(not self.cache and origin == "spec", "one pending method")
        return self.compute(key, origin)

    def compute(self, key, kind, radius=None):
        if kind != "spec":
            return super().compute(key, kind, radius)
        from time import process_time_ns as cpu
        start, usage = now(), cpu()
        check = lambda: self.check(key, kind)
        check()
        x, vector = self.source.read(key, check)
        self.meter["row_bytes"] += x.nbytes+vector.nbytes
        self.meter["reads"] += 1
        k = self.kernel
        for j in range(x.shape[0]):
            out = k.scratch if j else k.d
            np.subtract(x[j], int(vector[j]), dtype=np.int16, out=out)
            np.abs(out, out=out)
            if j:
                np.add(k.d, out, out=k.d)
        self.meter["spec"] += 1
        self.meter["spec_ns"] += now()-start
        self.meter["spec_cpu"] += cpu()-usage
        try:
            check()
        except PermissionError:
            self.meter["unused"] += 1
            raise
        return Index(Pending(k))

    def demand(self, *args):
        try:
            return super().demand(*args)
        finally:
            # A miss overwrites the scratch vector. Even a rejected demand retires that vector.
            for key in list(self.cache):
                self.drop(key, "retired")


class JoinedReceiver(Receiver):
    def handle(self, data):
        # Standard operations retain the original codec. The two extra frame types are
        # identified by their operation field, never by a prediction or candidate value.
        seq, operation, args = json.loads(data)
        if operation not in ("start", "offer"):
            return super().handle(data)
        require(seq == self.seq, "out of order")
        self.seq += 1
        try:
            if operation == "start":
                method, count, scopes = args
                require(self.site is None and method in JOINED, "one start")
                if method == "J":
                    reader = Reader(self.path, self.enrollment, "C")
                elif method in "KV":
                    reader = Small(self.path, self.enrollment)
                else:
                    reader = None
                active = "C" if method in LEARNED else method
                service = Once if method in "VFR" else Search
                self.site = service(active, count, self.source, Grants(**scopes), reader)
            else:
                t = Approval(**args[0])
                self.site.issue(t)
                self.site.propose(t, args[1])
        except PermissionError:
            return encode([seq, False, None])
        return encode([seq, True, None])


def resolved(value=None):
    done = Future()
    done.set_result(value)
    return done


class JoinedLink(Link):
    """Local registration is provisional. Only receiver admission permits reference access."""
    pending = None
    missed = 0

    def submit(self, operation, *args):
        if operation == "issue":
            require(self.pending is None, "unresolved admission")
            t, = args
            if t.service is not True or now() >= t.until:
                raise PermissionError("rejected at host")
            self.pending = t
            return resolved()
        if operation == "propose":
            t, entry, _ = args
            if self.pending is None:
                self.missed += 1
                return resolved()
            require(t is self.pending and t.observe is True, "wrong offer")
            self.pending = None
            return super().submit("offer", vars(t), entry)
        if operation == "demand" and self.pending is not None:
            require(args[0] is self.pending, "wrong admission")
            super().submit("issue", self.pending).result(10)
            self.pending = None
        return super().submit(operation, *args)


class Inline:
    """A strong in-process control. Same downstream checks, no thread messages."""
    def __init__(self, source, sites):
        self.service = Search("G", sites, source, Grants(demand=True))

    def submit(self, op, *args):
        require(op in ("issue", "demand"), "inline service only")
        return resolved(getattr(self.service, op)(*args))

    def call(self, op, *args):
        if op == "epoch":
            self.service.epoch(*args)
        else:
            require(op == "close", "control")
            self.service.revoke()
            return dict(self.service.meter)

    def accounting(self):
        return {}


def connect(pool, db, owner, source, mode, sites):
    if mode == "I":
        return Inline(source, sites)
    if mode in JOINED:
        link = JoinedLink(pool, JoinedReceiver(db, owner, source))
        link.call("start", mode, sites, dict(demand=True, preview=True, complete=False))
        return link
    link = Link(pool, Receiver(db, owner, source))
    link.call("open", mode, sites, dict(demand=True, preview=(mode == "C"), complete=(mode == "U")))
    return link
