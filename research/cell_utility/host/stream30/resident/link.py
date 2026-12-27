"""Reinitialize all active state at each arm boundary. The reference process stays up."""
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
from time import perf_counter_ns as now

from stream_owner import require
from ..admit.channel import Front
from ..amortize.local import connect, resolved
from ..clockwork.bridge import reaped
from ..clockwork.pipe import Stream
from ..lookup.index import Index
from ..pickup.delivery import Pickup
from ..pickup.pipe import Consumer


class Session(Consumer):
    def __init__(self, folder, n, batch, kind, approved):
        self.meter, self.writer, self.reader = Counter(), Lock(), Lock()
        self.folder, self.seq = Path(folder), 0
        self.set_scope("open")
        self.trials = 0
        root = Path(__file__).resolve().parents[3]
        code = (f"import sys;sys.path.insert(0,{str(root)!r});"
                "from host.stream30.resident.worker import listen;"
                "listen(int(sys.argv[1]), int(sys.argv[2]))")
        self.cpu_before = reaped()
        phase = now()
        r1, w1 = os.pipe()
        r2, w2 = os.pipe()
        try:
            self.proc = subprocess.Popen([sys.executable, "-IB", "-c", code, str(r1), str(w2)],
                                         pass_fds=(r1, w2), stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL)
        except BaseException:
            os.close(r2)
            os.close(w1)
            raise
        finally:
            os.close(r1)
            os.close(w2)
        self.io = Stream(r2, w1)
        try:
            require(self.io.get() == (["online"], b""), "startup")
            self.meter["launch"] = now()-phase
            self.call("open", [n, batch, kind, str(folder), approved])
        except BaseException:
            self.stop()
            raise

    def begin(self, mode, delay, owner=None):
        self.set_scope("open")
        self.before = self.meter.copy(), self.io.count.copy()
        grant = dict(script=True, demand=True, preview=True)
        refs = [owner.source, owner.view] if mode == "H" else []
        self.trials += 1
        require(self.call("begin", [mode, delay, grant, refs]) == self.trials, "arm order")

    def end(self):
        counts, used = self.call("end")
        m, pipe = self.before
        return counts, dict(self.meter-m, cpu=used), dict(self.io.count-pipe)


def open_host(pool, path, owner, source, mode):
    if mode == "G":
        host = connect(pool, path, owner, source, "G", 6)
        host.receiver.site.rights.preview = True
        return host
    method = mode if mode in ("H", "R") else "Q"
    host = Front(pool, path, owner, source, method+"M")
    if mode == "Z":
        host.site.policy.rule.read = lambda entry, prior: None
    if mode == "I":
        host.site.policy.rule.read = lambda entry, prior: entry
    return host


class Hint(Pickup):
    def __init__(self, link, child, mode, delay):
        super().__init__(link, child, mode != "G", delay, "F")
        if mode not in ("G", "T"):
            self.site.build = self.hint

    def hint(self, key, origin):
        require(origin == "spec", "one approved hint")
        self.site.check(key, origin)
        self.site.meter["spec"] += 1
        # The existing envelope binds the method, ticket and deadline. No table body.
        return Index(())

    def submit(self, op, *args):
        if not self.learned and op == "propose":
            require(args[0] is self.active and self.active.observe and
                    self.site.rights.preview, "entry not authorized")
            return resolved()
        return super().submit(op, *args)

    def summary(self, counts):
        arrivals = counts.pop("arrivals")
        for arrival, audit in zip(arrivals, self.logs, strict=True):
            start, begin, end, function, terminal, joined, reply = audit
            _, due, wake, ready, received, label, ack = reply
            if arrival is None:
                require(received is None and label in ("missing", "cached"), "unknown status")
            elif received is None:
                require(label == "missing" and arrival > due and arrival >= ack, "late audit")
                label = "late"
            else:
                require(received == arrival and received <= ack, "different arrival")
                require((received > due and label == "late") or
                        (received <= due and label in ("taken", "wrong", "invalid", "busy")), "deadline")
            c = self.stats.setdefault(label, Counter())
            c.update(count=1, wake=wake-due, ready=ready-due, receipt=end-due,
                     start=start-due, dispatch=begin-start, transport=end-begin,
                     resume=function-end, function=function-start, tail=terminal-function,
                     drain=joined-terminal, after=joined-due, post=int(received is None
                                                                     and arrival is not None),
                     early=int(arrival is not None and begin < arrival),
                     arrival=0 if arrival is None else arrival-due,
                     before=int(ready <= begin))
        require(sum(d["post"] for d in self.stats.values()) == counts.get("post_ack", 0),
                "unaccounted late work")
        self.logs.clear()
        return self.stats
