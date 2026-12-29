"""One absolute work/closing clock; hard exit keeps only the durable prefix."""
import os
import resource
import signal
import time

WORK, CLOSE, TOTAL, NORMAL = 600, 120, 720, 780
CPU = (480, 600)
ADDRESS_SPACE = 1536 << 20
ZIP_CAP = 608 << 20


class WorkDeadline(BaseException):
    pass


class Budget:
    def __init__(self):
        self.start = time.monotonic()
        self.deadline = self.start + WORK
        self.total = self.start + TOTAL
        self.expired = False
        self.closing = False
        signal.signal(signal.SIGALRM, self.alarm)
        signal.signal(signal.SIGXCPU, self.cpu_alarm)
        resource.setrlimit(resource.RLIMIT_CPU, CPU)
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
        resource.setrlimit(resource.RLIMIT_FSIZE, (ZIP_CAP, ZIP_CAP))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[key] = '1'
        self.arm()

    def arm(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            self.alarm()
        signal.setitimer(signal.ITIMER_REAL, max(.000001, self.deadline - time.monotonic()))

    def close(self):
        if not self.closing:
            self.closing = True
            self.deadline = min(self.total, time.monotonic() + CLOSE)
            self.arm()
        self.check()

    def cpu_alarm(self, *unused):
        if self.closing:
            os._exit(124)
        self.expired = True
        self.close()
        raise WorkDeadline('CPU work limit; original absolute closing limit is armed')

    def alarm(self, *unused):
        if self.closing:
            if time.monotonic() >= self.deadline:
                os._exit(124)
            self.arm()
            return
        self.expired = True
        self.close()
        raise WorkDeadline('Work expired; no mathematical continuation or retry')

    def check(self):
        if time.monotonic() >= self.deadline:
            self.alarm()

    def work_check(self):
        if self.expired or self.closing:
            raise WorkDeadline('Work phase has permanently ended')
        self.check()
