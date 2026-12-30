"""Per-process 120-second work plus bounded close; absolute hard exit at 180."""
import os
import resource
import signal
import time


class WorkExpired(BaseException):
    pass


class Budget:
    def __init__(self, started):
        self.started = started
        self.absolute = started + 180.0
        self.closing = False
        self.close_end = None
        self.function_started = False
        signal.signal(signal.SIGALRM, self._signal)
        signal.signal(signal.SIGXCPU, self._signal)
        self._arm(started + 120.0)

    def _arm(self, deadline):
        signal.setitimer(signal.ITIMER_REAL, max(0.001, deadline - time.monotonic()))

    def _signal(self, *_):
        if self.closing:
            os._exit(124)
        self.close()
        raise WorkExpired('Desktop work/CPU deadline; no scientific retry')

    def close(self):
        if not self.closing:
            self.closing = True
            self.close_end = min(self.absolute, time.monotonic() + 60.0)
            self._arm(self.close_end)

    def check(self):
        now = time.monotonic()
        if self.closing:
            if now >= self.close_end:
                os._exit(124)
        elif now >= self.started + 120.0:
            self._signal()

    def begin_function(self):
        self.check()
        if self.closing or self.function_started:
            raise ValueError('Exactly one mathematical entry in this desktop phase')
        self.function_started = True

    def end_function(self):
        self.check()


def lower_limits():
    """Only narrows own affinity/limits and lowers own scheduling priority."""
    available = os.sched_getaffinity(0)
    if not available:
        raise ValueError('No available CPU')
    os.sched_setaffinity(0, {min(available)})
    current = os.nice(0)
    if current < 15:
        os.nice(15 - current)
    wanted = {'CPU': (90, 120), 'AS': (1 << 30, 1 << 30),
              'FSIZE': (128 << 20, 128 << 20), 'NOFILE': (64, 64), 'CORE': (0, 0)}
    actual = {}
    for name, limits in wanted.items():
        kind = getattr(resource, 'RLIMIT_' + name)
        old = resource.getrlimit(kind)
        if any(v != resource.RLIM_INFINITY and v < n for v, n in zip(old, limits)):
            raise ValueError('Inherited resource below the declared desktop profile: ' + name)
        resource.setrlimit(kind, limits)
        actual[name] = list(resource.getrlimit(kind))
    if len(os.sched_getaffinity(0)) != 1 or os.nice(0) < 15:
        raise ValueError('Actual one CPU and nice15 required')
    return {'schema': 'ndu.dynamic-share.saved-arithmetic.desktop.resources.v1',
            'actual_rlimits': actual, 'affinity': sorted(os.sched_getaffinity(0)),
            'nice': os.nice(0), 'work_close_absolute': [120, 60, 180],
            'host_kind': 'desktop', 'Colab_attestation_claimed': False,
            'cgroup_limits_claimed_by_this_process': False}
