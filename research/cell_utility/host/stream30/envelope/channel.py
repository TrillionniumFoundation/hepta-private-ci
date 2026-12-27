"""Transport choices for the same authorized service. One ordered worker and one caller."""
from concurrent.futures import Future
import json
from time import perf_counter_ns as now

from stream_owner import require
from ..amortize.local import Small, resolved
from ..consume.local import Approval
from ..lookup.index import Grants
from ..lookup.wire import Link as Frames, encode
from ..shift.feedback import Readout, Service, Wire as Legacy


class Checked(Service):
    def snapshot(self):
        p = self.policy
        return (self.version, len(p.units), tuple(sorted(p.rule.basis.items())),
                p.rule.shift, p.rule.halt, p.live)

    def epoch(self, version):
        if self.version is not None:
            self.trace.append(("boundary", self.snapshot()))
        super().epoch(version)
        self.canceled = set()

    def revoke(self):
        self.trace.append(("boundary", self.snapshot()))
        super().revoke()

    def cancel(self, unit):
        require(unit in self.policy.units or
                (self.ticket is not None and unit == self.ticket.unit and self.done is not None),
                "unknown ordinary source")
        self.canceled.add(unit)
        self.policy.clear()
        self.flush("removed")
        self.meter["cleared"] += 1
        return True

    def confirm(self, unit, terminal, approved, until):
        t = self.ticket
        require(t is not None and unit == t.unit and self.done is not None and
                type(terminal) is bool and type(approved) is bool and
                type(until) is int and until == t.until, "wrong completion")
        if unit in self.canceled:
            self.meter["canceled"] += 1
            return False
        try:
            okay = super().confirm(unit, terminal, approved, until)
        except PermissionError:
            if now() < until:
                raise
            # Never extend an expired authorization to enable a late receipt.
            self.meter["expired"] += 1
            if terminal and approved:
                self.invalidate()
            okay = False
        self.trace.append(("receipt", okay, self.snapshot()))
        return okay

    def demand(self, ticket, entry, key, version, values, when):
        first = self.done is None
        state = self.snapshot(), self.offer
        value = super().demand(ticket, entry, key, version, values, when)
        if first:
            self.trace.append(("service", state, entry, key.site, key.method, value))
        return value


class Receiver(Legacy):
    def __init__(self, *args):
        super().__init__(*args)
        self.trace = []

    def handle(self, data):
        seq, op, args = json.loads(data)
        if op not in ("listen", "confirm", "cancel", "offer", "carry"):
            return super().handle(data)
        require(seq == self.seq, "sequence")
        self.seq += 1
        if op == "listen":
            mode, = args
            require(self.site is None and mode in ("R", "Q", "H"), "one start")
            prior = Small(self.path, self.enrollment) if mode == "H" else None
            self.site = Checked("C", 6, self.source, Grants(demand=True, preview=True),
                                Readout(mode, prior))
            self.site.trace = self.trace
            result = None
        elif op == "confirm":
            result = self.site.confirm(*args)
        elif op == "cancel":
            result = self.site.cancel(*args)
        else:
            old = self.site.confirm(*args[2]) if op == "carry" else None
            fresh = Approval(**args[0])
            try:
                self.site.issue(fresh)
                self.site.propose(fresh, args[1])
                accepted = True
            except PermissionError:
                accepted = False
            if op == "offer":
                return encode([seq, accepted, None])
            result = [old, accepted]
        return encode([seq, True, result])


class Client(Frames):
    """An admission is provisional until the receiver accepts it. No background timer."""
    def __init__(self, executor, receiver, path):
        super().__init__(executor, receiver)
        require(path in ("S", "A", "M"), "delivery")
        self.path = path
        self.latest = self.pending = self.held = self.flight = None
        self.sent_final = False
        self.missed = self.combined = self.peak = self.dropped = 0
        self.wait = 0
        self.elapsed = []
        self.accepted = []
        self.drained = 0

    def send(self, op, *args):
        return super().submit(op, *args)

    def dispatch(self, prefix=None):
        require(self.held is not None and self.flight is None, "single slot")
        proof, start = self.held
        joined = prefix is not None
        if joined:
            future = self.send("carry", *prefix, proof)
            self.combined += 1
        else:
            future = self.send("confirm", *proof)
        stamp = Future()
        future.add_done_callback(lambda f: stamp.set_result((now(), f)))
        self.flight = stamp, start, joined
        self.held = None
        return future

    def flush(self):
        if self.held is not None:
            self.dispatch()
        if self.flight is None:
            return
        stamp, start, joined = self.flight
        before = now()
        received, future = stamp.result(15)
        result = future.result()
        self.wait += now()-before
        self.flight = None
        previous, current = result if joined else (result, True)
        require(type(previous) is bool and type(current) is bool, "independent decisions")
        self.elapsed.append(received-start)
        self.accepted.append(previous)
        self.drained += 1
        if not current:
            raise PermissionError("next admission refused")

    def finish(self, *, terminal, approved):
        # Called only by the trusted host after its own outcome checks.
        self.flush()
        require(self.latest is not None and not self.sent_final and
                type(terminal) is bool and type(approved) is bool, "one terminal")
        t = self.latest
        self.sent_final = True
        self.held = ((t.unit, terminal, approved, t.until), now())
        self.peak = 1
        if self.path != "M":
            self.dispatch()
        if self.path == "S":
            self.flush()

    def withdraw(self, unit):
        if self.held is not None and self.held[0][0] == unit:
            self.held = None
            self.dropped += 1
        self.flush()
        require(self.send("cancel", unit).result(15), "cancel acknowledgment")

    def submit(self, op, *args):
        if op == "issue":
            require(self.pending is None, "pending admission")
            t, = args
            if t.service is not True or now() >= t.until:
                raise PermissionError("not permitted")
            self.latest = self.pending = t
            self.sent_final = False
            return resolved()
        if op == "propose":
            t, entry, _ = args
            if self.pending is None:
                self.missed += 1
                return resolved()
            require(t is self.pending and t.observe is True, "invalid offer")
            self.pending = None
            if self.path == "M" and self.held is not None:
                return self.dispatch((vars(t), entry))
            self.flush()
            return self.send("offer", vars(t), entry)
        if op == "demand":
            if self.pending is not None:
                require(args[0] is self.pending, "wrong admission")
                self.flush()
                self.send("issue", self.pending).result(15)
                self.pending = None
            # Ordered after a joined offer, even if that offer is still being computed.
            return self.send(op, *args)
        require(op in ("listen", "close", "epoch", "revoke", "suspend"), "operation")
        self.flush()
        if op in ("epoch", "close", "revoke"):
            self.latest = self.pending = None
        return self.send(op, *args)

    def details(self):
        require(self.held is self.flight is None and self.drained == len(self.accepted),
                "pending receipt")
        return [self.drained, sum(self.accepted), self.combined, self.dropped, self.peak,
                sum(self.elapsed), max(self.elapsed, default=0), self.wait]


def client(pool, path, owner, source, mode):
    link = Client(pool, Receiver(path, owner, source), mode[1])
    link.call("listen", mode[0])
    return link
