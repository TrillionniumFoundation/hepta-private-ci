"""Bounded control-only checkpoint observations. Never reads tensor contents.

The samples bracket existing deadline/capture checkpoints, not isolated numeric
kernels. Their wall/CPU deltas include retention, observer and scheduler costs.
No background thread, signal, Torch hook or additional numerical call is added.
"""
import os
from pathlib import Path
import resource
import time

from desktop_io import canonical, need, pin, read, write, fsyncdir


def bounded_proc(path, cap):
    try:
        with open(path, 'rb') as handle:
            raw = handle.read(cap + 1)
            need(len(raw) <= cap and handle.read(1) == b'', 'Finite proc observation EOF')
        return {'path': str(path), 'original_utf8': raw.decode('utf-8', 'strict'), **pin(raw)}
    except OSError as error:
        return {'path': str(path), 'unavailable': {'type': type(error).__name__,
                'errno': error.errno, 'message': str(error)}}


def snapshot(stage, entry):
    before = time.monotonic_ns()
    r = resource.getrusage(resource.RUSAGE_SELF)
    usage = {k: getattr(r, k) for k in ('ru_utime', 'ru_stime', 'ru_maxrss',
        'ru_minflt', 'ru_majflt', 'ru_inblock', 'ru_oublock', 'ru_nvcsw', 'ru_nivcsw')}
    pid = os.getpid()
    result = {'schema': 'ndu.encoder.control-observation.v2', 'stage': stage,
        'monotonic_ns_begin': before,
        'wall_unix_ns': time.time_ns(), 'elapsed_since_entry_seconds': time.monotonic() - entry,
        'process_cpu_ns': time.process_time_ns(), 'rusage_self': usage,
        'ru_maxrss_unit': 'KiB on this fixed Linux profile',
        'affinity': sorted(os.sched_getaffinity(0)),
        'proc_io': bounded_proc('/proc/%d/io' % pid, 4096),
        'main_thread_schedstat': bounded_proc('/proc/%d/schedstat' % pid, 4096),
        'schedstat_scope': 'main thread runtime_ns, runqueue_wait_ns, timeslices; not all-thread CPU',
        'cpu_stat': bounded_proc('/proc/stat', 65536),
        'snapshot_atomic': False, 'exclusive_CPU_claimed': False,
        'wall_minus_CPU_is_not_an_IO_measurement': True}
    result['monotonic_ns_end'] = time.monotonic_ns()
    return result


def calls_state(session):
    if session is None:
        return {'session_assigned': False}
    calls = getattr(session, 'calls', None)
    towers = getattr(session, 'towers', None)
    if calls is None:
        return {'session_assigned': True, 'calls_constructed': False}
    last = None
    if calls.rows:
        row = calls.rows[-1]
        last = {k: row[k] for k in ('id', 'role', 'attempted', 'returned', 'durable')}
        need(type(last['id']) is int and type(last['role']) is str and
             all(type(last[k]) is bool for k in ('attempted', 'returned', 'durable')),
             'Only original plain call counters, no tensor introspection')
    need(type(calls.number) is int and type(calls.captures) is int and type(calls.failed) is bool,
         'Original observed scalar call counters')
    if towers is not None:
        need(set(towers) == {'vision', 'audio', 'language'} and
             all(type(v) is int for v in towers.values()), 'Original tower counters only')
        towers = dict(towers)
    return {'session_assigned': True, 'calls_constructed': True,
        'requested': calls.number, 'captures': calls.captures, 'failed': calls.failed,
        'last_call': last, 'tower_counts': towers}


class Checkpoints:
    MAX_EVENTS = 96
    MAX_SINGLE = 65536
    MAX_TOTAL = 8 << 20

    def __init__(self, output, entry, session, guard):
        self.root = Path(output) / 'performance'
        self.root.mkdir(mode=0o700, exist_ok=False)
        fsyncdir(self.root.parent)
        self.entry, self.session, self.guard = entry, session, guard
        self.events, self.attempts = [], []
        self.total = 0
        self.last_state = None
        self.in_sample = False
        self.sealed = False

    def mark(self, stage):
        need(not self.sealed and not self.in_sample, 'Unsealed nonrecursive control observation')
        self.guard()
        self.in_sample = True
        try:
            state = calls_state(self.session())
            event = snapshot(stage, self.entry)
            event['original_call_checkpoint'] = state
            event['sequence'] = len(self.attempts)
            raw = canonical(event)
            need(len(self.attempts) < self.MAX_EVENTS and len(raw) <= self.MAX_SINGLE
                 and self.total + len(raw) <= self.MAX_TOTAL, 'Finite unchanged-archive observation reserve')
            name = 'SAMPLE_%04d.json' % len(self.attempts)
            self.attempts.append({'name': name, 'intended': pin(raw), 'complete': False})
            self.total += len(raw)
            record = write(self.root / name, raw, self.MAX_SINGLE, self.guard)
            self.attempts[-1]['complete'] = True
            self.events.append({'name': name, 'bytes': record['bytes'], 'sha256': record['sha256']})
            self.last_state = canonical(state)
        finally:
            self.in_sample = False

    def checkpoint(self):
        if self.sealed or self.in_sample:
            return
        state = canonical(calls_state(self.session()))
        if state != self.last_state:
            self.mark('original_deadline_call_or_capture_checkpoint')

    def finish(self):
        need(not self.sealed, 'One complete control observation index')
        for item in self.events:
            raw = read(self.root / item['name'], self.MAX_SINGLE, check=self.guard)
            need(pin(raw) == {k: item[k] for k in ('bytes', 'sha256')}, 'Whole control sample readback')
        raw = canonical({'schema': 'ndu.encoder.control-observation-index.v2',
            'events': self.events, 'attempts': self.attempts, 'reserved_bytes': self.total,
            'new_model_calls': 0, 'numerical_tensor_words_read': 0,
            'intervals_include_original_retention_and_observer_work': True,
            'full_archive_and_normal_remain_required': True})
        result = write(self.root / 'INDEX.json', raw, self.MAX_SINGLE, self.guard)
        self.sealed = True
        return {'index': result, 'complete_samples': len(self.events),
                'attempts': len(self.attempts), 'sample_bytes': self.total,
                'additional_model_calls': 0, 'kernel_only_timing_claimed': False}
