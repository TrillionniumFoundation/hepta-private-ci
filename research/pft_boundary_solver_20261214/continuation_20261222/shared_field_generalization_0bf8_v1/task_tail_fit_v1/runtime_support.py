"""Fixed cached full-softmax objective and observable resource contracts."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest_bytes(value):
    return hashlib.sha256(value).hexdigest()


def digest_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(canonical(value) + b'\n')
    temporary.replace(path)


def source_contract(root, protocol_sha):
    path = Path(root) / 'PROTOCOL.json'
    if digest_file(path) != protocol_sha:
        raise ValueError('protocol identity mismatch')
    protocol = json.loads(path.read_text())
    for name, expected in protocol['source_sha256'].items():
        if digest_file(Path(root) / name) != expected:
            raise ValueError('source identity mismatch: ' + name)
    return protocol


def runtime_info(expected_threads):
    """Observe loaded OpenBLAS getters; never infer actual threads from env alone."""
    libraries = sorted({str(Path(line.split(maxsplit=5)[-1].strip()).resolve())
                        for line in Path('/proc/self/maps').read_text().splitlines()
                        if 'openblas' in line.lower() and '/' in line})
    pools = []
    for path in libraries:
        handle = ctypes.CDLL(path)
        found = False
        for prefix in ('scipy_openblas_', 'openblas_'):
            for suffix in ('64_', ''):
                name = prefix + 'get_num_threads' + suffix
                if not hasattr(handle, name):
                    continue
                function = getattr(handle, name)
                function.restype, function.argtypes = ctypes.c_int, []
                item = {'library': path, 'getter': name, 'num_threads': function()}
                for label, stem in (('configuration', 'get_config'), ('core', 'get_corename')):
                    if hasattr(handle, prefix + stem + suffix):
                        getter = getattr(handle, prefix + stem + suffix)
                        getter.restype, getter.argtypes = ctypes.c_char_p, []
                        value = getter()
                        item[label] = value.decode() if value else None
                pools.append(item)
                found = True
                break
            if found:
                break
    if not pools or any(p['num_threads'] != expected_threads for p in pools):
        raise RuntimeError('actual OpenBLAS thread count failed: ' + repr(pools))
    cgroup_text = Path('/proc/self/cgroup').read_text()
    limits = []
    for line in cgroup_text.splitlines():
        if line.startswith('0::'):
            cursor = Path('/sys/fs/cgroup') / line[3:].lstrip('/')
            while str(cursor).startswith('/sys/fs/cgroup'):
                limit = cursor / 'cpu.max'
                if limit.is_file():
                    raw = limit.read_text().strip()
                    quota, period = raw.split()
                    limits.append({'path': str(limit), 'value': raw,
                                   'cpu_budget': None if quota == 'max' else int(quota) / int(period)})
                if cursor == Path('/sys/fs/cgroup'):
                    break
                cursor = cursor.parent
    budgets = [x['cpu_budget'] for x in limits if x['cpu_budget'] is not None]
    budget = min(budgets) if budgets else None
    if budget is None or abs(budget - 2.0) > 1e-12:
        raise RuntimeError('registered whole-job cgroup CPU budget is not 2: ' + repr(limits))
    return {'pid': os.getpid(), 'python': sys.executable, 'python_version': sys.version,
            'numpy': np.__version__, 'openblas': pools, 'requested_blas_threads': expected_threads,
            'process_threads': len(list(Path('/proc/self/task').iterdir())),
            'affinity': sorted(os.sched_getaffinity(0)), 'cgroup': cgroup_text,
            'cgroup_cpu_limits': limits, 'effective_cgroup_cpu_budget': budget,
            'loadavg': list(os.getloadavg()), 'exclusive_host': False,
            'hostname_sha256': digest_bytes(os.uname().nodename.encode()),
            'boot_id_sha256': digest_bytes(Path('/proc/sys/kernel/random/boot_id').read_bytes()),
            'clock': 'CLOCK_MONOTONIC on one recorded host boot'}



class Ledger:
    def __init__(self, path):
        self.path = Path(path)
        self.records = []
        self.path.touch(exist_ok=False)

    def emit(self, event):
        with self.path.open('ab') as handle:
            handle.write(canonical(event) + b'\n')

    def begin(self, purpose, kind):
        token = {'id': len(self.records), 'purpose': purpose, 'kind': kind,
                 'rows_completed': 0, 'wall_start': time.perf_counter(),
                 'cpu_start': time.process_time(), 'status': 'started'}
        self.records.append(token)
        self.emit({'event': 'begin', 'id': token['id'], 'purpose': purpose, 'kind': kind})
        return token

    def rows(self, token, count):
        token['rows_completed'] += int(count)

    def end(self, token, result):
        token.update({'status': 'completed', 'wall_seconds': time.perf_counter() - token['wall_start'],
                      'cpu_seconds': time.process_time() - token['cpu_start'], 'result': result})
        self.emit({'event': 'end', **{k: v for k, v in token.items() if k not in ('wall_start', 'cpu_start')}})

    def fail(self, token, error, partial_rows_unknown=False):
        token.update({'status': 'failed', 'wall_seconds': time.perf_counter() - token['wall_start'],
                      'cpu_seconds': time.process_time() - token['cpu_start'],
                      'partial_rows_unknown': partial_rows_unknown,
                      'error': type(error).__name__, 'message': str(error)})
        self.emit({'event': 'failure', **{k: v for k, v in token.items() if k not in ('wall_start', 'cpu_start', 'result')}})

    def summary(self):
        grouped = {}
        for item in self.records:
            group = grouped.setdefault(item['purpose'], {'calls_started': 0, 'calls_completed': 0,
                                       'rows_completed': 0, 'cpu_seconds': 0.0, 'wall_seconds': 0.0})
            group['calls_started'] += 1
            group['calls_completed'] += item['status'] == 'completed'
            group['rows_completed'] += item['rows_completed']
            group['cpu_seconds'] += item.get('cpu_seconds', 0.0)
            group['wall_seconds'] += item.get('wall_seconds', 0.0)
        return {'by_purpose': grouped, 'total_calls_started': len(self.records),
                'total_forward_rows_completed': sum(x['rows_completed'] for x in self.records),
                'partial_row_counts_known': all(not x.get('partial_rows_unknown', False) for x in self.records),
                'note': 'Preparation passes and every independent/finite-difference/legacy call are included; per-call walls overlap no other scientific process in this driver.'}


def array_identity(array):
    value = np.ascontiguousarray(array, dtype='<f8')
    return {'shape': list(value.shape), 'dtype': value.dtype.str, 'bytes': value.nbytes,
            'sha256': digest_bytes(value.tobytes())}


def save_checkpoint(path, matrix):
    temporary = Path(path).with_name(Path(path).name + '.tmp')
    with temporary.open('wb') as handle:
        np.save(handle, np.ascontiguousarray(matrix, dtype='<f8'), allow_pickle=False)
    temporary.replace(path)
