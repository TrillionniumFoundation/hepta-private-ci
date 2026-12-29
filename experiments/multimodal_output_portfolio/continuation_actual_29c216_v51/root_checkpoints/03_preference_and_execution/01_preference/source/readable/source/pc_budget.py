"""One absolute deadline, two complete work allotments, no timeout retry."""
import os
import resource
import signal
import time
import pc_contract as C

class WorkExpired(BaseException):
    pass

class Budget:
    def __init__(self):
        self.entry = time.monotonic()
        self.work_end = self.entry + C.WORK
        self.deadline = self.work_end
        self.closing = self.work_expired = False
        self.phase = None
        self.phase_cpu = None
        self.phases = []
        signal.signal(signal.SIGALRM, self.expired)
        signal.signal(signal.SIGXCPU, self.expired)
        self.arm()

    def cpu(self):
        r = resource.getrusage(resource.RUSAGE_SELF)
        return r.ru_utime + r.ru_stime

    def arm(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            self.expired()
        signal.setitimer(signal.ITIMER_REAL, left)

    def close(self):
        if not self.closing:
            self.closing = True
            self.deadline = min(self.entry + C.TOTAL, time.monotonic() + C.CLOSE)
        self.arm()

    def expired(self, *_):
        if self.closing:
            os._exit(124)
        self.work_expired = True
        self.close()  # Hard deadline precedes unwinding and all implicit cleanup.
        raise WorkExpired('Fixed work/phase/CPU deadline expired; no further evaluator')

    def check(self):
        if time.monotonic() >= self.deadline:
            self.expired()
        if not self.closing and (self.cpu() >= C.CPU_SOFT or
                (self.phase_cpu is not None and self.cpu() - self.phase_cpu >= C.PER_CPU)):
            self.expired()

    def work(self):
        if self.work_expired or self.closing:
            raise WorkExpired('Work permanently closed')
        self.check()

    def begin(self, label):
        self.work()
        if self.phase is not None or label not in C.CUTS or len(self.phases) >= 2:
            raise ValueError('Only two ordered, nonoverlapping evaluator phases')
        if label != C.CUTS[len(self.phases)]:
            raise ValueError('Fixed cut order')
        now = time.monotonic()
        self.phase = {'label': label, 'start_wall': now - self.entry,
                      'start_CPU': self.cpu(), 'completed': False}
        self.phases.append(self.phase)
        self.phase_cpu = self.phase['start_CPU']
        self.deadline = min(self.work_end, now + C.PER_WORK)
        self.arm()

    def end(self):
        self.work()
        self.phase.update(completed=True, end_wall=time.monotonic() - self.entry,
                          end_CPU=self.cpu())
        self.phase = None
        self.phase_cpu = None
        self.deadline = self.work_end
        self.arm()
