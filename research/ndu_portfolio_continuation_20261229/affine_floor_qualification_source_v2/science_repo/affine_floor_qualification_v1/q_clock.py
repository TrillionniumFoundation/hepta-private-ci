"""Persistent scientific deadline; cleanup never reopens scientific entry."""
import signal
from time import monotonic_ns
from .q_contract import CLEANUP_SECONDS, PHASE_SECONDS

class QualificationDeadline(TimeoutError):
    pass

class Clock:
    def __init__(self):
        self.started = monotonic_ns()
        self.deadline = self.started + PHASE_SECONDS * 1_000_000_000
        self.expired = False
        self.closed = False
        self.cleanup_expired = False
        self.cleanup_deadline = None
        self.old_handler = None
        self.installed = False

    def alarm(self, signum, frame):
        if self.closed:
            self.cleanup_expired = True
        else:
            self.expired = True
        raise QualificationDeadline("fixed qualification deadline")

    def install(self):
        self.old_handler = signal.getsignal(signal.SIGALRM)
        signal.signal(signal.SIGALRM, self.alarm)
        self.installed = True
        signal.setitimer(signal.ITIMER_REAL, PHASE_SECONDS)

    def check(self):
        if self.closed or self.expired or monotonic_ns() >= self.deadline:
            self.expired = True
            raise QualificationDeadline("scientific phase closed or expired")

    def io_check(self):
        if not self.closed:
            self.check()
        elif (self.cleanup_expired or self.cleanup_deadline is None
              or monotonic_ns() >= self.cleanup_deadline):
            self.cleanup_expired = True
            raise QualificationDeadline("cleanup deadline")

    def start_cleanup(self):
        if self.closed:
            return
        self.closed = True
        self.cleanup_deadline = min(
            self.deadline + CLEANUP_SECONDS * 1_000_000_000,
            monotonic_ns() + CLEANUP_SECONDS * 1_000_000_000)
        if self.installed:
            remaining = max(0.001, (self.cleanup_deadline - monotonic_ns()) / 1e9)
            signal.setitimer(signal.ITIMER_REAL, remaining)

    def final_check(self):
        now = monotonic_ns()
        if self.closed and (self.cleanup_deadline is None
                            or now >= self.cleanup_deadline):
            self.cleanup_expired = True
            raise QualificationDeadline("final output exceeded cleanup deadline")
        if self.expired or self.cleanup_expired or now >= self.deadline:
            self.expired = True
            raise QualificationDeadline("final output exceeded scientific phase")

    def disarm(self):
        if self.installed:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.old_handler)
            self.installed = False

    def record(self):
        return {"elapsed_ns": monotonic_ns() - self.started,
                "deadline_ns": self.deadline, "expired": self.expired,
                "scientific_closed": self.closed,
                "cleanup_expired": self.cleanup_expired}
