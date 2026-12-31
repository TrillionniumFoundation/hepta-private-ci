"""One persistent qualification deadline, distinct from core deadlines."""

import signal
from time import monotonic_ns

from .q_contract import PHASE_NS


class QualificationDeadline(TimeoutError):
    pass


class PhaseClock:
    def __init__(self):
        self.started_ns = monotonic_ns()
        self.deadline_ns = self.started_ns + PHASE_NS
        self.expired = False
        self.installed = False
        self.previous_handler = None

    def _alarm(self, signum, frame):
        self.expired = True
        raise QualificationDeadline("QUALIFICATION_PHASE_DEADLINE")

    def check(self):
        if self.expired or monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise QualificationDeadline("QUALIFICATION_PHASE_DEADLINE")

    def install(self):
        self.check()
        if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
            raise RuntimeError("EXISTING_PROCESS_TIMER")
        self.previous_handler = signal.getsignal(signal.SIGALRM)
        signal.signal(signal.SIGALRM, self._alarm)
        self.installed = True
        remaining = (self.deadline_ns - monotonic_ns()) / 1_000_000_000
        if remaining <= 0:
            self.expired = True
            raise QualificationDeadline("QUALIFICATION_PHASE_DEADLINE")
        signal.setitimer(signal.ITIMER_REAL, remaining)
        self.check()

    def disarm(self):
        if self.installed:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.previous_handler)
            self.installed = False

    def snapshot(self):
        elapsed = monotonic_ns() - self.started_ns
        return {"started_ns": self.started_ns, "deadline_ns": self.deadline_ns,
                "elapsed_ns": elapsed,
                "expired": self.expired or elapsed >= PHASE_NS,
                "timer_installed": self.installed}
