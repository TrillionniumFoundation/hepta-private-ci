"""Exact matching of the result the host accepted and the earlier issued selection."""
from time import perf_counter_ns as now, thread_time_ns as cpu

from ..credit.inbox import Delivery
from ..credit.ledger import Book


class UsedBook(Book):
    def __init__(self, mode):
        self.by_use = mode == "U"
        super().__init__("B" if self.by_use else ("R" if mode == "C" else mode))

    def settle(self, index, method, used):
        if (type(index) is not int or index not in self.issued or type(used) is not bool or
                (used and method != self.issued[index][1].offer)):
            raise ValueError("invalid consumption")
        choice = self.issued[index][1]
        super().release(index, method)
        # No concurrent selector can read a partially processed receipt.
        if self.by_use and choice.borrowed and method == choice.offer and not used:
            self.credits -= 1


class Verified(Delivery):
    """The same local authority as Checked.confirm. The selector sees only released evidence."""
    def __init__(self, mode, ticket):
        super().__init__("B" if mode == "U" else ("R" if mode == "C" else mode), True, ticket)
        self.code, self.facts = mode, {}

    def clear(self):
        self.counts["removed"] += len(self.facts)
        self.facts.clear()
        super().clear()

    def epoch(self, version):
        if self.facts:
            raise PermissionError("unreleased consumption")
        super().epoch(version)
        self.book = UsedBook(self.code)

    def stage(self, key, entry, actual, used):
        start, usage = now(), cpu()
        t = self.ticket()
        record = self.eligible.get(t.unit)
        if (not record or key != (self.version, t.unit) or t.version != self.version or
                not t.observe or not t.service or start >= t.until or key in self.facts or
                record[3:] != (entry, t.until) or record[2] in self.book.known or
                type(actual) is not int or actual not in range(6) or type(used) is not bool or
                (used and actual != self.book.issued[record[2]][1].offer)):
            raise PermissionError("unmatched service")
        self.facts[key] = actual, used
        self.counts["staged"] += 1
        self.counts["stage_cpu"] += cpu()-usage
        self.counts["stage_ns"] += now()-start

    def confirmed(self, entry, method, prior):
        t = self.ticket()
        fact = self.facts.get((t.version, t.unit))
        if not fact or fact[0] != method:
            raise PermissionError("missing or conflicting service")
        super().confirmed(entry, method, prior)

    def deliver(self, key):
        start, usage = now(), cpu()
        item = self.queue.get(key)
        receipt = self.facts.get(key)
        if not item or not receipt:
            raise PermissionError("absent")
        due, record, method, stamp, delayed = item
        if (key[0] != self.version or self.eligible.get(key[1]) != record or
                start >= record[-1] or self.ordinal < due or receipt[0] != method):
            raise PermissionError("out of scope")
        self.book.settle(record[2], method, receipt[1])
        del self.queue[key]
        del self.facts[key]
        phase = "delayed" if delayed else "immediate"
        self.counts[phase] += 1
        self.counts["redeemed"] += int(receipt[1])
        self.counts[phase+"_wait"] += start-stamp
        self.counts[phase+"_cpu"] += cpu()-usage
        self.counts[phase+"_work"] += now()-start
