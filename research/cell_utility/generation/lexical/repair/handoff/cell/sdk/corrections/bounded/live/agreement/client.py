"""Exact top-class agreement. A disconnected client is permanently closed."""
from collections import Counter
from time import process_time_ns
from zlib import crc32

from .....telemetry.model import Predict
from ....online import CLASSES
from ..stream import Client, finite, forecast, require
from .wire import order


class Agree(Client):
    def __init__(self, link):
        super().__init__(link)
        self.shadow = None if link.mode == "relay" else Predict("history", None)
        self.pending = []
        self.work = Counter()
        self.total.update(extra_predictions=0, extra_updates=0, forced=0, escaped=0, hint_bits=0)
        self.confirmed = 0
        self.stage = "open"

    def begin(self):
        super().begin()
        if self.shadow:
            self.shadow.last.clear()

    def stop(self, phase):
        self.closed = True
        self.ready = False
        self.stage = phase

    def announce(self, methods):
        require(self.ready and self.flight is None and not self.closed, "request not due")
        methods = finite(methods, 14)
        start = process_time_ns()
        estimates, expected = forecast(self.kt, methods)
        self.work["base_prediction"] += process_time_ns()-start
        start = process_time_ns()
        ranks = (0,)*len(methods)
        refresh = False
        if self.shadow is None:
            ranks = tuple(CLASSES.index(p) for p in expected)
        elif self.pending:
            self.total["extra_predictions"] += len(methods)
            old, choices = forecast(self.shadow, methods)
            if self.link.mode == "preflush":
                refresh = choices != expected
            else:
                ranks = tuple(order(m).index(p) for m, p in zip(old, expected, strict=True))
        self.work["comparison"] += process_time_ns()-start
        if refresh:
            self.flush()
            self.total["forced"] += 1
        try:
            received, escaped = self.link.hint(methods, self.first, ranks)
            require(received == expected, "prediction mismatch")
        except (ValueError, OSError):
            self.stop("preview_unconfirmed")
            raise
        self.first = False
        if self.link.mode != "preflush":
            self.total["hint_bits"] += 2*(len(methods)+escaped)
            self.total["escaped"] += escaped
        self.control["live_check"] = crc32(bytes(received), self.control["live_check"])
        self.flight = methods, estimates, expected
        return expected, received

    def respond(self, labels):
        require(self.flight is not None and not self.closed, "no confirmed request")
        methods = self.flight[0]
        labels = finite(labels, 7)
        require(len(labels) == len(methods), "whole batch required")
        if self.shadow is not None:
            self.pending.append(tuple(zip(methods, labels, strict=True)))
        super().respond(labels)

    def flush(self):
        try:
            super().flush()
        except (OSError, ValueError):
            if not self.closed and self.flight is None:
                self.stop("delivery_unconfirmed")
            raise
        self.confirmed = self.control["events"]
        if self.pending:
            tick = process_time_ns()
            for group in self.pending:
                self.shadow.update(group)
                self.total["extra_updates"] += len(group)
            self.pending.clear()
            self.work["shadow_update"] += process_time_ns()-tick

    def finish(self):
        require(not self.closed and not self.ready, "unfinished or closed")
        try:
            result = super().finish()
        except (ValueError, OSError):
            self.stop("end_unconfirmed")
            raise
        self.stage = "complete"
        require(not result["changed"] and self.confirmed == result["events"], "disagreement")
        return result
