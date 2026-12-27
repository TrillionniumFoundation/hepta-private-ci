"""E has two independently acknowledged decisions. No data may be read at registration."""
import json
from threading import Event, Lock
from time import perf_counter_ns as now

from stream_owner import require
from ..consume.local import Approval
from ..crossover.clock import Clocked
from ..envelope.channel import Client, Receiver
from ..lookup.wire import encode


class EarlyReceiver(Receiver):
    def handle(self, data):
        seq, op, args = json.loads(data)
        if op != "carry" or args[1] is not None:
            return super().handle(data)
        require(seq == self.seq, "sequence")
        self.seq += 1
        # No entry, method, data or threshold. Apply only the previous outcome.
        old = self.site.confirm(*args[2])
        try:
            self.site.issue(Approval(**args[0]))
            accepted = True
        except PermissionError:
            accepted = False
        return encode([seq, True, [old, accepted]])


class Front(Clocked):
    def __init__(self, pool, path, owner, source, code):
        method, arm = code[:2]
        require(method in "HQR" and arm in "SAME" and code[2:] in ("", "+"), "mode")
        self.gate = Lock()
        self.early, self.stop = arm == "E", code.endswith("+")
        self.admission = self.flag = None
        self.signals = self.registrations = 0
        self.original, self.canceled = [], []
        Client.__init__(self, pool, EarlyReceiver(path, owner, source), "M" if self.early else arm)
        self.call("listen", method)
        self.entries, self.applied, self.generated = [], [], []
        self.site = self.receiver.site
        self.watch()

    def watch(self):
        super().watch()
        read = self.site.policy.read

        def candidate(entry, mode):
            # The only extra signal at the readout is a boolean for the same ticket.
            method = read(entry, mode)
            self.original[-1] = (entry, method)
            if self.stop and method is not None:
                require(self.site.ticket.unit == self.latest.unit, "wrong readiness scope")
                if self.flag.is_set():
                    self.canceled[-1] = True
                    return None
            return method

        self.site.policy.read = candidate

    def submit(self, op, *args):
        if not self.gate.acquire(blocking=False):
            raise PermissionError("approval transition")
        try:
            return self.operation(op, *args)
        finally:
            self.gate.release()

    def finish(self, *, terminal, approved):
        if not self.gate.acquire(blocking=False):
            raise PermissionError("approval transition")
        try:
            return super().finish(terminal=terminal, approved=approved)
        finally:
            self.gate.release()

    def withdraw(self, unit):
        with self.gate:
            super().withdraw(unit)

    def operation(self, op, *args):
        if op == "issue":
            require(self.admission is None and (self.latest is None or self.sent_final),
                    "previous task incomplete")
            result = super().submit(op, *args)
            self.original.append(None)
            self.canceled.append(False)
            self.flag = Event() if self.stop else None
            if self.early and self.held is not None:
                self.admission = self.pending
                self.pending = None
                self.dispatch((vars(self.admission), None))
                self.registrations += 1
            return result
        if op == "propose" and self.admission is not None:
            self.entries[-1][1] = now()
            t, entry, _ = args
            require(t is self.admission and t.observe is True, "wrong entry grant")
            self.flush()
            self.admission = None
            return self.send("propose", t, entry, None)
        if op == "demand":
            if self.stop and self.latest is not None:
                require(self.latest is args[0], "wrong demand grant")
                if not self.flag.is_set():
                    self.flag.set()
                    self.signals += 1
            if self.admission is not None:
                require(self.admission is args[0], "wrong admission")
                self.flush()
                self.admission = None
        if op in ("epoch", "close", "revoke"):
            self.admission = None
        return super().submit(op, *args)

    def canonical(self):
        # Local audit only. The proposed method and the real method are never fed back here.
        history, dropped_good, dropped_bad, misses = [], 0, 0, 0
        i = 0
        for event in self.receiver.trace:
            if event[0] != "service":
                history.append(event)
                continue
            state, emitted = event[1]
            candidate = self.original[i]
            if self.canceled[i]:
                require(emitted == (event[2], None) and self.stop and
                        self.entries[i][3] > 0, "not a canceled attempt")
                if candidate[1] == event[4]:
                    dropped_good += 1
                else:
                    dropped_bad += 1
            else:
                require(emitted == candidate, "unexplained difference")
            misses += int(candidate is not None and candidate[1] is not None and
                          candidate[1] != event[4])
            history.append(("service", (state, candidate), *event[2:]))
            i += 1
        require(i == len(self.original), "missing task")
        return history, [self.registrations, self.signals, dropped_good, dropped_bad, misses]
