"""In-process queue. The authorized host alone may certify synthetic SDK completion."""
import json
from time import perf_counter_ns as now

from stream_owner import require
from ..amortize.local import JoinedReceiver, JoinedLink, Once, Small, connect
from ..lookup.index import Grants
from ..lookup.wire import encode
from .rule import Rule


MODES = "GIVRQHS"
CONFIRM = "RQHS"
TEACH = "VHS"


class Readout:
    def __init__(self, method, prior):
        require((method in TEACH) == (prior is not None), "source required")
        self.prior = prior
        self.rule = Rule(method)
        self.units = {}
        self.live = True

    def clear(self):
        self.units.clear()
        self.rule.clear()

    def valid(self):
        if self.live and ((self.prior is not None and not self.prior.valid()) or
                          any(now() >= limit for limit in self.units.values())):
            self.clear()
            self.live = False
        return self.live

    def read(self, context, mode):
        return self.rule.read(context, () if self.prior is None else self.prior.table)

    def close(self):
        self.clear()
        if self.prior is not None:
            self.prior.close()
        self.live = False


class Service(Once):
    def epoch(self, version):
        super().epoch(version)
        self.policy.clear()
        self.claim = None

    def invalidate(self):
        super().invalidate()
        self.policy.clear()
        self.policy.live = False

    def revoke(self):
        super().revoke()
        self.policy.clear()
        self.claim = None

    def issue(self, t):
        super().issue(t)
        self.claim = None

    def forget(self, unit):
        # A feedback withdrawal discards the entire online state and pending vector.
        if unit not in self.policy.units:
            return False
        self.flush("withdrawn_feedback")
        self.policy.clear()
        self.meter["forgotten"] += 1
        return True

    def confirm(self, unit, terminal, approved, until):
        t = self.ticket
        self.valid(t)
        require(unit == t.unit and self.done is not None and type(terminal) is bool and
                type(approved) is bool and type(until) is int, "wrong completion")
        proof = unit, terminal, approved, until
        if self.claim is not None:
            require(self.claim == proof, "different confirmation")
            self.meter["repeat"] += 1
            return False
        self.claim = proof
        if not (terminal and approved and t.observe and now() < until <= t.until and self.observe()):
            self.meter["omitted"] += 1
            return False
        # Do not take any label from the caller. Only consume our own completed service.
        unit2, entry, key, version, _ = self.done[0]
        require(unit2 == unit and version == self.version == key.version and key.site == t.site,
                "completion scope")
        item = self.policy
        item.units[unit] = until
        item.rule.confirmed(entry, key.method, () if item.prior is None else item.prior.table)
        self.meter["confirmed"] += 1
        return True


class Wire(JoinedReceiver):
    def handle(self, data):
        seq, op, args = json.loads(data)
        if op not in ("listen", "confirm", "forget"):
            return super().handle(data)
        require(seq == self.seq, "out of order")
        self.seq += 1
        try:
            if op == "listen":
                mode, sites, scopes = args
                require(self.site is None and mode in CONFIRM, "unexpected start")
                prior = Small(self.path, self.enrollment) if mode in TEACH else None
                self.site = Service("C", sites, self.source, Grants(**scopes), Readout(mode, prior))
                value = None
            elif op == "confirm":
                value = self.site.confirm(*args)
            else:
                value = self.site.forget(*args)
            return encode([seq, True, value])
        except PermissionError:
            return encode([seq, False, None])


class Link(JoinedLink):
    def submit(self, operation, *args):
        result = super().submit(operation, *args)
        if operation == "issue":
            self.latest, = args
        return result

    def complete(self, *, terminal, approved):
        return self.call("confirm", self.latest.unit, terminal, approved, self.latest.until)


def open_service(pool, db, owner, source, method):
    if method not in CONFIRM:
        return connect(pool, db, owner, source, method, 6)
    link = Link(pool, Wire(db, owner, source))
    link.call("listen", method, 6, dict(demand=True, preview=True, complete=False))
    return link
