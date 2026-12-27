"""Authorized local inbox, separate from the strategy. No external service."""
from collections import Counter
from time import perf_counter_ns as now, thread_time_ns as cpu

from .ledger import Book


class Delivery:
    def __init__(self, mode, lag, ticket):
        self.mode, self.lag, self.ticket = mode, lag, ticket
        self.version = 0
        self.book = Book(mode)
        self.counts = Counter()
        self.eligible, self.queue = {}, {}
        self.ordinal = 0
        self.seen = set()

    @property
    def basis(self):
        return self.book.basis

    @property
    def shift(self):
        return self.book.shift

    @property
    def halt(self):
        return self.book.halt

    def clear(self):
        self.counts["purged"] += len(self.queue)
        self.book.discard()
        self.queue.clear()
        self.eligible.clear()

    def epoch(self, version):
        if version != self.version+1 or self.queue or self.eligible:
            raise ValueError("version boundary")
        self.version = version
        self.seen.clear()
        self.ordinal = 0
        self.book = Book(self.mode)

    def read(self, entry, prior):
        t = self.ticket()
        if t.version != self.version or t.unit in self.seen or not t.observe or now() >= t.until:
            raise PermissionError("admission")
        # Only the owner decides which messages are available. The readout gets no due time.
        ready = [key for key, item in self.queue.items() if self.ordinal >= item[0]]
        for key in ready:
            self.deliver(key)
        self.seen.add(t.unit)
        index = len(self.book.issued)
        self.eligible[t.unit] = t.version, self.ordinal, index, entry, t.until
        self.ordinal += 1
        choice = self.book.choose(entry)
        return choice.offer

    def confirmed(self, entry, method, prior):
        # A trusted callback from Checked.confirm after the SDK terminal and service verification.
        t = self.ticket()
        record = self.eligible.get(t.unit)
        if (not record or record[0] != t.version or
                t.version != self.version or record[3:] != (entry, t.until) or
                not t.observe or now() >= t.until or record[2] in self.book.known):
            raise PermissionError("unmatched approval")
        key = t.version, t.unit
        if key in self.queue:
            raise PermissionError("duplicate")
        wait = self.lag and record[1] == 8
        self.queue[key] = (self.ordinal+2*int(wait), record, method, now(), wait)
        if not wait:
            self.deliver(key)

    def deliver(self, key):
        start, usage = now(), cpu()
        item = self.queue.get(key)
        if not item:
            raise PermissionError("missing")
        due, record, method, stamp, delayed = item
        if (key[0] != self.version or self.eligible.get(key[1]) != record or
                start >= record[-1] or self.ordinal < due):
            raise PermissionError("out of scope")
        self.book.release(record[2], method)
        del self.queue[key]
        phase = "delayed" if delayed else "immediate"
        self.counts[phase] += 1
        self.counts[phase+"_wait"] += start-stamp
        self.counts[phase+"_cpu"] += cpu()-usage
        self.counts[phase+"_work"] += now()-start
