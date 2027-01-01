"""One persistent phase deadline, followed only by bounded evidence cleanup."""
import signal
from time import monotonic_ns
from .q_contract import SCIENCE_SECONDS, SUPERVISOR_SECONDS


class QualificationDeadline(TimeoutError):
    pass


class Clock:
    def __init__(self):
        self.started_ns = monotonic_ns()
        self.deadline_ns = self.started_ns + SCIENCE_SECONDS * 1_000_000_000
        self.final_deadline_ns = self.started_ns + SUPERVISOR_SECONDS * 1_000_000_000
        self.expired = self.cleanup_expired = self.closed = False
        self.cleanup_deadline_ns = None
        self.previous_handler = None
        self.armed = False

    def _alarm(self, signum, frame):
        if self.closed:
            self.cleanup_expired = True
        else:
            self.expired = True
        raise QualificationDeadline("persistent qualification deadline")

    def arm(self):
        if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
            raise RuntimeError("EXISTING_ALARM")
        self.previous_handler = signal.getsignal(signal.SIGALRM)
        signal.signal(signal.SIGALRM, self._alarm)
        self.armed = True
        self._arm_until(self.deadline_ns)

    def _arm_until(self, bound):
        remaining = bound - monotonic_ns()
        if remaining <= 0:
            self._alarm(None, None)
        signal.setitimer(signal.ITIMER_REAL, remaining / 1_000_000_000)

    def check(self):
        if self.closed or self.expired or monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise QualificationDeadline("science phase expired; no further call")

    def cleanup(self):
        if not self.closed:
            self.closed = True
            self.cleanup_deadline_ns = min(
                self.final_deadline_ns, monotonic_ns() + 30_000_000_000)
            if self.armed:
                self._arm_until(self.cleanup_deadline_ns)

    def cleanup_check(self):
        if (not self.closed or self.cleanup_deadline_ns is None
                or self.cleanup_expired or monotonic_ns() >= self.cleanup_deadline_ns):
            self.cleanup_expired = True
            raise QualificationDeadline("cleanup deadline was reached")

    def final_check(self):
        if self.expired:
            raise QualificationDeadline("science deadline was reached")
        self.cleanup_check()

    def disarm(self):
        if self.armed:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.previous_handler)
            self.armed = False

    def record(self):
        return dict(started_ns=self.started_ns, deadline_ns=self.deadline_ns,
            cleanup_deadline_ns=self.cleanup_deadline_ns,
            observed_ns=monotonic_ns(), expired=self.expired,
            cleanup_expired=self.cleanup_expired, closed=self.closed)
