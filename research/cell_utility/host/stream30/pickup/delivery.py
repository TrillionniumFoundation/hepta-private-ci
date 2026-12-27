"""Separate the time of the actual claim from the time of the producer's audit."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter_ns as now

from stream_owner import require
from ..amortize.local import resolved
from ..clockwork.bridge import Bridge
from ..consume.local import legal
from ..lookup.index import reduce


class Pickup(Bridge):
    def __init__(self, inner, child, learned, delay, order):
        super().__init__(inner, child, learned, delay)
        require(order in ("S", "J", "F"), "delivery")
        self.order = order
        self.other = None if order == "S" else ThreadPoolExecutor(1)
        self.active = self.receipt = self.started = None
        self.logs = []

    def permit(self, t):
        if (t is not self.active or not t.service or now() >= t.until or
                (self.child.folder/"scope").read_text("ascii") == "off"):
            raise PermissionError("service unavailable")

    def submit(self, op, *args):
        if op == "issue":
            require(self.active is None, "previous work not fully checked")
            self.active, = args
            self.early = self.receipt = self.started = self.proposal = self.checked = None
            self.permit(self.active)
            return super().submit(op, *args)
        if op == "propose":
            require(self.active is args[0] and self.proposal is None, "proposal scope")
            self.proposal = super().submit(op, *args)
            # The owner joins this future after the SDK completes. Failure suppresses training.
            return resolved()
        require(op == "demand" and self.started is None, "one demand")
        t, ctx, key, version, values, when = args
        self.permit(t)
        require(legal(ctx) and key.site == t.site and t.version == key.version == version,
                "demand scope")
        reduce(key, version, values)
        self.started = when
        self.authorized = [t.unit, ctx, vars(key), version, list(values)]
        if self.other is not None:
            self.early = self.other.submit(self.collect, t)
        self.checked = super().submit(op, *args)
        return self.early if self.order == "F" else self.checked

    def collect(self, t):
        self.permit(t)
        begin = now()
        answer = self.child.call("claim", self.authorized)
        if answer is None:
            raise PermissionError("claim refused")
        self.permit(t)
        end = now()
        value, due, wake, ready, received, label, ack = answer
        require(due == self.due and due <= wake <= ready <= ack <= end and
                self.started <= begin <= ack, "receipt clocks")
        self.receipt = (begin, end, answer)
        return value

    def compute(self, key, kind, radius=None):
        require(kind == "direct" and self.request == self.authorized and
                self.request[2] == vars(key), "different producer ticket")
        return (self.collect(self.active) if self.early is None else self.early.result(15))

    def reconcile(self, latency, *, terminal, approved):
        # Never authorize an update on a failed proposal, early return alone or stale scope.
        terminal_at = now()
        if self.proposal is not None:
            self.proposal.result(15)
        value = self.checked.result(15)
        self.permit(self.active)
        begin, end, reply = self.receipt
        require(type(value) is int and reply[0] == value, "delivery mismatch")
        function_at = self.started+latency
        require(end <= function_at <= terminal_at, "function order")
        joined = now()
        self.logs.append((self.started, begin, end, function_at, terminal_at, joined, reply))
        if self.learned:
            self.inner.finish(terminal=terminal, approved=approved)
        self.calls += 1
        self.active = None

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
                        (received <= due and label in ("taken", "wrong", "invalid")), "deadline")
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

    def release(self):
        if self.other is not None:
            self.other.shutdown(wait=True)
        super().release()
