"""One work clock and unextendible hard closing deadline, including stdout."""
import os
import resource
import signal
import time
from route_contract import ZIP_CAP

WORK, CLOSE, TOTAL, NORMAL = 600, 120, 720, 780
CPU, ADDRESS_SPACE = (480, 600), 1536 << 20

class WorkDeadline(BaseException):
    pass

class Budget:
    def __init__(self, entry_time):
        self.start = entry_time; self.total = entry_time + TOTAL
        self.deadline = entry_time + WORK; self.closing = self.expired = False
        signal.signal(signal.SIGALRM, self.alarm)
        signal.signal(signal.SIGXCPU, self.cpu_alarm)
        resource.setrlimit(resource.RLIMIT_CPU, CPU)
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
        resource.setrlimit(resource.RLIMIT_FSIZE, (ZIP_CAP, ZIP_CAP))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[k] = '1'
        self.arm()
    def arm(self):
        if time.monotonic() >= self.deadline: self.alarm()
        signal.setitimer(signal.ITIMER_REAL, max(.000001, self.deadline-time.monotonic()))
    def close(self):
        if not self.closing:
            self.closing = True
            self.deadline = min(self.total, time.monotonic()+CLOSE)
            self.arm()
        self.check()
    def alarm(self, *unused):
        if self.closing:
            if time.monotonic() >= self.deadline: os._exit(124)
            self.arm(); return
        self.expired = True
        self.close()  # Arm hard exit before any exception cleanup can run.
        raise WorkDeadline('Work expired; closing deadline already armed')
    def cpu_alarm(self, *unused):
        if self.closing: os._exit(124)
        self.expired = True; self.close()
        raise WorkDeadline('CPU soft limit; hard closing deadline already armed')
    def check(self):
        if time.monotonic() >= self.deadline: self.alarm()
    def work_check(self):
        if self.expired or self.closing: raise WorkDeadline('Work permanently closed')
        self.check()
