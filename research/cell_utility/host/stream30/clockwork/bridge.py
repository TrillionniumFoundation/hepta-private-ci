"""The SDK reaches these pipes only via the ordinary approved host operations."""
from collections import Counter
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import perf_counter_ns as now

import numpy as np
from stream_owner import require
from ..lookup.service import Search
from .pipe import Stream


def reaped():
    item = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e9*(item.ru_stime+item.ru_utime))


class Child:
    """One process at a time. Only use synthetic inputs under a temporary directory."""
    def __init__(self, folder, n, batch, kind, mode, delay, owner=None):
        self.meter = Counter()
        self.folder, self.seq = Path(folder), 0
        self.set_scope("open")
        rights = dict(script=True, demand=True, all=mode == "U", preview=mode[0] in "HQ")
        enrollment = [owner.source, owner.view] if mode[0] == "H" else []
        root = Path(__file__).resolve().parents[3]
        code = (f"import sys;sys.path.insert(0,{str(root)!r});"
                "from host.stream30.clockwork.worker import listen;"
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
            self.call("open", [n, batch, kind, mode, delay, rights, str(folder), enrollment])
        except BaseException:
            self.stop()
            raise

    def stop(self):
        self.io.close()
        try:
            return self.proc.wait(15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            raise

    def set_scope(self, state):
        require(state in ("open", "no_preview", "off"), "scope")
        stage = self.folder/"pending"
        stage.write_text(state, encoding="ascii")
        stage.replace(self.folder/"scope")

    def call(self, op, args=None, table=b""):
        n, start = self.seq, now()
        self.seq += 1
        self.io.put([n, op, args], table)
        try:
            if op == "table":
                return None
            (seq, value), payload = self.io.get()
            require(n == seq and not payload, "out of order")
            return value
        finally:
            self.meter[op] += now()-start

    def close(self):
        t = now()
        try:
            counts, source, init, usage, before = self.call("close")
        finally:
            status = self.stop()
        self.meter["close_full"] = now()-t
        self.meter["cpu"] = reaped()-self.cpu_before
        self.meter["before_exit"] = usage
        p = self.io.count
        require(status == 0 and before["read"] == p["sent"] and
                before["arrived"] == self.seq == p["packets"] and
                p["read"] > before["sent"] and p["arrived"] == 1+before["packets"] and
                p["arrived"] == self.seq+1-counts.get("tables", 0), "incomplete exchange")
        self.meter.update(source=source, init=init)
        return counts, dict(self.meter), dict(p)


def payload(card):
    return np.asarray(card.data, dtype="<u4").tobytes()


class Bridge:
    def __init__(self, inner, child, learned, delay):
        self.inner, self.child = inner, child
        self.learned, self.delay = learned, delay
        site = self.site = inner.receiver.site
        self.due = self.request = None
        self.stats, self.calls = {}, 0
        demand = site.demand

        def request(t, ctx, key, version, values, when):
            self.request = [t.unit, ctx, vars(key), version, values]
            return demand(t, ctx, key, version, values, when)

        site.demand = request
        site.compute = self.compute
        if learned:
            propose = site.propose

            def publish(t, ctx, streamed=None):
                propose(t, ctx, streamed)
                if site.cache:
                    require(len(site.cache) == 1 and site.active(), "one current candidate")
                    key, card = site.cache.popitem()
                    until = min([t.until, *site.policy.units.values()])
                    self.child.call("table", [t.unit, key.site, key.version, key.method, until],
                                    payload(card))

            site.propose = publish
            # The old scratch vector cannot cross the process boundary.
            site.build = lambda key, origin: Search.compute(site, key, origin)

    def submit(self, op, *args):
        if op == "issue":
            start, self.due = self.child.call("arm", vars(args[0]))
            require(self.due-start == self.delay*1000000, "changed deadline")
        return self.inner.submit(op, *args)

    def withdraw(self, unit):
        # Withdraw before due under the single owner. Cancel pending preview at both ends.
        self.child.set_scope("no_preview")
        self.inner.withdraw(unit)

    def epoch(self, v):
        self.inner.call("epoch", v)
        require(self.child.call("epoch", v) is True, "no epoch")

    def compute(self, key, kind, radius=None):
        require(kind == "direct" and self.request[2] == vars(key), "unknown lookup")
        begin = now()
        reply = self.child.call("claim", self.request)
        end = now()
        require(reply is not None, "claim denied")
        value, due, wake, ready, received, label, ack = reply
        require(due == self.due and due <= wake <= ready <= ack <= end, "clock order")
        if label in ("taken", "invalid", "wrong"):
            require(received is not None and received <= due, "not timely")
        elif label == "late":
            require(received > due, "not late")
        else:
            require(received is None and label in ("missing", "built", "cached"), "status")
        tally = self.stats.setdefault(label, Counter())
        tally.update(count=1, wake=wake-due, ready=ready-due, ack=ack-due,
                     receipt=end-due, before=int(ready <= begin), sent=begin-due,
                     table=0 if received is None else received-due)
        self.calls += 1
        return value

    def release(self):
        del self.site.compute
        if self.learned:
            del self.site.build
            del self.site.propose
            self.inner.release()
        else:
            del self.site.demand
