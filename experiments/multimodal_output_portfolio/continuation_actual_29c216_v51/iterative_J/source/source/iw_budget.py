"""One work deadline, then one immutable absolute closing deadline."""
import os
import resource
import signal
import time
import iw_contract as R


class Budget:
    def __init__(self):
        self.start = time.monotonic()
        self.work_end = self.start + R.WORK
        self.end = None
        self.expired = False
        self.clients = []
        signal.signal(signal.SIGALRM, self.alarm)
        signal.signal(signal.SIGXCPU, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, R.WORK)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (18000, 19800))
        resource.setrlimit(resource.RLIMIT_AS, (R.ADDRESS_SPACE, R.ADDRESS_SPACE))
        allowed = os.sched_getaffinity(0)
        if not allowed: raise ValueError('At least one actually permitted CPU')
        os.sched_setaffinity(0, {min(allowed)})
        for name in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
                     'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS'):
            os.environ[name] = '1'

    def hard(self, *unused):
        for client in self.clients:
            proc = getattr(client, 'process', None)
            if proc is not None and proc.poll() is None:
                try: os.kill(proc.pid, signal.SIGKILL)
                except OSError: pass
        os._exit(124)

    def closing(self):
        if self.end is None:
            self.end = min(self.start + R.TOTAL, time.monotonic() + R.CLOSE)
        signal.signal(signal.SIGALRM, self.hard)
        signal.signal(signal.SIGXCPU, self.hard)
        remaining = self.end - time.monotonic()
        if remaining <= 0: self.hard()
        signal.setitimer(signal.ITIMER_REAL, remaining)
        return self.end

    def alarm(self, *unused):
        self.expired = True
        self.closing()  # The hard deadline precedes all exception unwinding.
        raise RuntimeError('Iterative work deadline; closing cannot restart work')

    def check(self):
        if self.end is not None or self.expired:
            raise RuntimeError('No scientific work after closing starts')
        if time.monotonic() >= self.work_end: self.alarm()

    def guard(self):
        if self.end is None: self.check()
        elif time.monotonic() >= self.end: self.hard()


class Storage:
    def __init__(self):
        self.disk = self.raw = self.files = self.captures = 0
        self.scopes = []

    def write(self, size, final):
        reserve = 0 if final else R.MAX_SCOPES * (64 << 20)
        if (type(size) is not int or size < 0 or self.disk + size > R.EVIDENCE - reserve
                or self.files >= R.MAX_FILES - (0 if final else R.MAX_SCOPES)):
            raise ValueError('Aggregate pre-write evidence and final-index reserve')
        self.disk += size; self.files += 1

    def raw_blob(self, size):
        if self.raw + size > R.RAW: raise ValueError('Aggregate complete raw-word cap')
        self.raw += size

    def capture(self):
        if self.captures >= R.MAX_CAPTURES: raise ValueError('Aggregate capture cap')
        self.captures += 1

    def record(self):
        return {'reserved_disk_bytes': self.disk, 'reserved_raw_bytes': self.raw,
            'reserved_files': self.files, 'reserved_captures': self.captures,
            'scopes': tuple(self.scopes), 'reservations_include_failed_attempts': True}
