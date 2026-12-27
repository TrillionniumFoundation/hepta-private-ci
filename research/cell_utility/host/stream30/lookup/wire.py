"""Actual UTF-8 frames across the in-process, single-thread FIFO. No network transport."""
from collections import Counter
from concurrent.futures import Future
import json
from time import perf_counter_ns as now

from stream_owner import require
from ..consume.local import Approval, Key, TRAINED
from ..consume.learn import Reader
from .index import Grants
from .service import Search


def encode(item):
    return (json.dumps(item, separators=(",", ":"), sort_keys=True)+"\n").encode("ascii")


class Address:
    # The existing SDK harness calls pool.submit(address.operation, ...).
    issue, demand, propose = "issue", "demand", "propose"


class Receiver:
    """The source and local enrollment connection parameters are pre-positioned, never sent."""
    def __init__(self, path, enrollment, source):
        self.enrollment, self.path, self.source = enrollment, path, source
        self.site = None
        self.seq = 0

    def handle(self, data):
        n, op, a = json.loads(data)
        require(n == self.seq, "message order")
        self.seq += 1
        value = None
        try:
            if op == "open":
                require(self.site is None, "one open")
                mode, sites, scope = a
                reader = Reader(self.path, self.enrollment, mode) if mode in TRAINED else None
                self.site = Search(mode, sites, self.source, Grants(**scope), reader)
            elif op == "issue":
                self.site.issue(Approval(**a[0]))
            elif op in ("demand", "propose"):
                t = self.site.ticket
                if t is None or a[0] != t.unit:
                    raise PermissionError("wrong ticket")
                if op == "demand":
                    value = self.site.demand(t, a[1], Key(**a[2]), *a[3:])
                else:
                    self.site.propose(t, *a[1:])
            elif op == "epoch":
                self.site.epoch(*a)
            elif op == "suspend":
                self.site.invalidate()
            elif op == "revoke":
                self.site.revoke()
            elif op == "close":
                self.site.revoke()
                if self.site.policy is not None:
                    self.site.policy.close()
                value = dict(self.site.meter)
                self.site = None
            else:
                raise ValueError("unknown control")
        except PermissionError:
            return encode([n, False, None])
        return encode([n, True, value])


class Link:
    def __init__(self, executor, receiver):
        self.executor, self.receiver = executor, receiver
        self.seq, self.sent, self.received, self.count, self.ticks = 0, Counter(), Counter(), Counter(), Counter()

    def submit(self, operation, *args):
        begin = now()
        op, n, a = operation, self.seq, list(args)
        if op == "issue":
            a[0] = vars(a[0])
        if op in ("propose", "demand"):
            a[0] = a[0].unit
        if op == "demand":
            a[2] = vars(a[2])
        payload = encode([n, op, a])
        self.seq += 1
        self.sent[op] += len(payload)
        self.count[op] += 1
        out = Future()

        def receipt(f):
            try:
                raw = f.result()
                self.received[op] += len(raw)
                sequence, accepted, value = json.loads(raw)
                require(sequence == n, "unexpected receipt")
                self.ticks[op] += now()-begin
                if accepted is not True:
                    raise PermissionError("rejected at receiver")
                out.set_result(value)
            except BaseException as e:
                out.set_exception(e)

        self.executor.submit(self.receiver.handle, payload).add_done_callback(receipt)
        return out

    def call(self, operation, *args):
        return self.submit(operation, *args).result(30)

    def accounting(self):
        require(self.sent.keys() == self.received.keys() == self.count.keys(), "missing receipts")
        return {k: [n, self.sent[k], self.received[k], self.ticks[k]] for k, n in self.count.items()}
