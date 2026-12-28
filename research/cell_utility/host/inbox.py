"""Bounded same-host research callbacks, serialized by a private worker connection."""
from collections import deque
from threading import Condition, Event, Thread
from time import perf_counter_ns

from host import Controller, LEARN, SHADOW
from host.controller import _copy_event, _seconds
from stream_owner import opaque, require


class _Ticket:
    def __init__(self, inbox):
        self._inbox, self._ready, self._done = inbox, Event(), Event()
        self._session = self._result = self._label = self._last_item = None
        self._last_seq = -1
        self._sealed = self._committing = False

    def _resolve(self, outcome):
        # Called only with the inbox condition held. The worker holds its own
        # temporary reference to an in-flight prefix until that callback returns.
        if self._result is None:
            self._result = outcome
            self._session = self._label = self._last_item = None
            self._inbox._active.discard(self)
            self._ready.set()
            self._done.set()

    def push(self, event):
        """False means the proposal was not enqueued. Inspect wait() for the outcome."""
        with self._inbox._condition:
            if self._result is not None or self._sealed:
                return False
            try:
                item = _copy_event(event, self._inbox.domain)
            except ValueError:
                self._resolve("invalid")
                return False
            if self._last_item == item:
                return True
            if item["seq"] != self._last_seq + 1:
                self._resolve("invalid")
                return False
            self._last_seq, self._last_item, self._label = item["seq"], item, None
            return self._inbox._submit(self, "push", item)

    def finish(self, *, success):
        with self._inbox._condition:
            if self._result is not None or self._sealed:
                return False
            self._sealed, self._label = True, None
            if type(success) is not bool:
                self._resolve("invalid")
                return False
            return self._inbox._submit(self, "finish", success)

    def cancel(self):
        with self._inbox._condition:
            if self._result is not None or self._committing:
                return False
            self._resolve("cancelled")
            return True

    def wait(self, timeout=None):
        if not self._done.wait(timeout):
            raise TimeoutError("pending outcome, no conclusion about commit")
        return self._result

    def take(self, controller):
        """Retrieve at most one still-current label via a caller-thread controller."""
        with self._inbox._condition:
            label, session = self._label, self._session
            if label is None:
                return None
        # Never hold the queue lock while accessing SQLite or solving a model.
        try:
            with controller._transaction():
                for key, purpose in ((session._shadow, SHADOW), (session._learn, LEARN)):
                    if key is not None:
                        controller._authorize(session._source, key, purpose)
                require(controller._store._read()[-1] == label.version, "stale model")
        except (ValueError, PermissionError):
            self.cancel()
            return None
        with self._inbox._condition:
            if self._label is not label:
                return None
            self._label = None
            return label


class Inbox:
    """One bounded FIFO and one worker. Explicitly close or use a with block."""

    def __init__(self, path, domain, *, capacity=512, max_sessions=4, clock=_seconds):
        require(type(capacity) is int and 1 <= capacity <= 8192, "queue capacity")
        require(type(max_sessions) is int and 1 <= max_sessions <= 32, "active limit")
        self.domain, self._limit, self._capacity = domain, max_sessions, capacity
        self._condition, self._queue, self._active = Condition(), deque(), set()
        self._closed, self._booted, self._error = False, Event(), None
        self._peak = self._queued_ns = self._longest_ns = self._dequeued = 0
        self._thread = Thread(target=self._run, args=(path, clock), name="cell-local-inbox")
        self._thread.start()
        self._booted.wait()
        if self._error:
            raise RuntimeError("inbox worker could not start") from self._error

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        with self._condition:
            self._closed = True
            for ticket in tuple(self._active):
                if not ticket._committing:
                    ticket._resolve("cancelled")
            self._condition.notify_all()
        self._thread.join()

    def metrics(self):
        with self._condition:
            return dict(peak=self._peak, residence_ns=self._queued_ns,
                        max_residence_ns=self._longest_ns, dequeued=self._dequeued)

    def _submit(self, ticket, kind, payload):
        if len(self._queue) >= self._capacity:
            ticket._resolve("overload")
            return False
        self._queue.append((ticket, kind, payload, perf_counter_ns()))
        self._peak = max(self._peak, len(self._queue))
        self._condition.notify()
        return True

    def start(self, source, group, trial, *, learn=None, shadow=None, expected=None, timeout=15):
        """Wait for a permission check before accepting content. No progress on timeout."""
        opaque(source)
        opaque(group)
        for value in (learn, shadow, expected):
            if value is not None:
                opaque(value)
        require(type(trial) is int and 0 <= trial < 4, "trial")
        require(learn is not None or shadow is not None, "no purpose")
        ticket = _Ticket(self)
        with self._condition:
            require(not self._closed, "closed inbox")
            if len(self._active) == self._limit:
                ticket._resolve("overload")
                return ticket
            self._active.add(ticket)
            self._submit(ticket, "start", dict(source=source, group=group, trial=trial,
                                               learn=learn, shadow=shadow, expected=expected))
        if not ticket._ready.wait(timeout):
            ticket.cancel()
            raise TimeoutError("inbox open timed out")
        return ticket

    def _dispatch(self, controller, ticket, kind, payload, session):
        try:
            if kind == "start":
                opened = controller.start(**payload)
                with self._condition:
                    if ticket._result is None:
                        ticket._session = opened
                        ticket._ready.set()
                return
            if kind == "push":
                label = session.push(payload)
                with self._condition:
                    if (ticket._result is None and not ticket._sealed and label is not None
                            and label.after_seq == ticket._last_seq):
                        ticket._label = label
                return
            outcome = session.finish(success=payload)
        except PermissionError:
            outcome = "permission"
        except ValueError as error:
            outcome = "stale" if str(error) == "stale model" else "invalid"
        except Exception:
            # A failed acknowledgement after a terminal call does not prove rollback.
            outcome = "unknown" if kind == "finish" else "worker_error"
        with self._condition:
            ticket._resolve(outcome)

    def _run(self, path, clock):
        controller = None
        try:
            controller = Controller(path, self.domain, clock=clock)
            self._booted.set()
            while True:
                with self._condition:
                    self._condition.wait_for(lambda: self._closed or self._queue)
                    if not self._queue:
                        return
                    ticket, kind, payload, since = self._queue.popleft()
                    lag = perf_counter_ns() - since
                    self._queued_ns += lag
                    self._longest_ns = max(self._longest_ns, lag)
                    self._dequeued += 1
                    if ticket._result is not None:
                        del ticket, kind, payload
                        continue
                    session = ticket._session
                    if kind == "finish":
                        ticket._committing = True
                self._dispatch(controller, ticket, kind, payload, session)
                del ticket, kind, payload, session
        except BaseException as error:
            self._error = error
        finally:
            with self._condition:
                self._closed = True
                self._queue.clear()
                for ticket in tuple(self._active):
                    ticket._resolve("unknown" if ticket._committing else "worker_error")
                self._booted.set()
            if controller is not None:
                controller.close()
