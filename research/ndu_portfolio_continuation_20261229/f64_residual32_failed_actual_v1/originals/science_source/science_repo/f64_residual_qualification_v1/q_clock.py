"""Persistent phase deadline, separate from the expected per-call Deadline refusal."""
import signal
import time
from .q_contract import PHASE_NS


class QualificationDeadline(BaseException):
    pass


class Clock:
    def __init__(self):
        self.started_ns = time.monotonic_ns()
        self.deadline_ns = self.started_ns + PHASE_NS
        self.expired = False
        self.previous_handler = None

    def checkpoint(self):
        if self.expired or time.monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise QualificationDeadline("F64_QUALIFICATION_PHASE_DEADLINE")

    def alarm(self, signum, frame):
        self.expired = True
        raise QualificationDeadline("F64_QUALIFICATION_PHASE_DEADLINE")

    def arm(self):
        self.previous_handler = signal.signal(signal.SIGALRM, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, PHASE_NS / 1000000000)
        self.checkpoint()

    def disarm(self):
        signal.setitimer(signal.ITIMER_REAL, 0)
        if self.previous_handler is not None:
            signal.signal(signal.SIGALRM, self.previous_handler)
