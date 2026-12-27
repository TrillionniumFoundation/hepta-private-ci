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


def weights(tasks):
    ids, counts = np.unique(tasks, return_counts=True)
    table = dict(zip(ids.tolist(), counts.tolist()))
    return np.array([1.0 / (len(ids) * table[t]) for t in tasks], dtype=np.float64)


def log_probabilities(z):
    maximum = np.max(z, axis=1)
    log_z = maximum + np.log(np.sum(np.exp(z - maximum[:, None]), axis=1))
    return z - log_z[:, None], maximum, log_z


def load_fixture(directory, protocol):
    directory = Path(directory)
    for name, identity in protocol['inputs'].items():
        path = directory / name
        if path.stat().st_size != identity['bytes'] or digest_file(path) != identity['sha256']:
            raise ValueError('original input identity mismatch: ' + name)
    with np.load(directory / 'FIT_INPUTS.npz', allow_pickle=False) as archive:
        data = {key: archive[key] for key in protocol['input_arrays']}
    for key, spec in protocol['input_arrays'].items():
        value = data[key]
        if list(value.shape) != spec['shape'] or value.dtype.str != spec['dtype']:
            raise ValueError('shape/dtype mismatch: ' + key)
        if not np.isfinite(value).all():
            raise ValueError('nonfinite input: ' + key)
    with np.load(directory / 'COEFFICIENTS.npz', allow_pickle=False) as archive:
        matrix = archive[protocol['coefficient_key']]
    if matrix.shape != (50304, 9) or matrix.dtype.str != '<f8' or not np.isfinite(matrix).all():
        raise ValueError('coefficient contract mismatch')
    parent_lp, _, _ = log_probabilities(data['protection_z'].astype(np.float64))
    parent_probability = np.exp(parent_lp)
    parent_mass_error = float(np.max(np.abs(parent_probability.sum(axis=1) - 1)))
    if parent_mass_error > 1e-12:
        raise ValueError('fixed parent target does not have unit global mass')
    train_weight, protection_weight = weights(data['train_task']), weights(data['protection_task'])
    if not (np.all((data['train_y'] >= 0) & (data['train_y'] < 50304))
            and abs(train_weight.sum() - 1) < 1e-12 and abs(protection_weight.sum() - 1) < 1e-12):
        raise ValueError('global weights or labels invalid')
    return {'base': np.concatenate((data['train_z'], data['protection_z'])),
            'phi': np.concatenate((data['train_phi'], data['protection_phi'])),
            'weight': np.concatenate((train_weight, protocol['gamma'] * protection_weight)),
            'labels': data['train_y'], 'parent_lp': parent_lp, 'parent_p': parent_probability,
            'matrix': matrix, 'parent_mass_error': parent_mass_error, 'train_rows': 64}


def coefficient_at(matrix, alpha):
    return np.zeros_like(matrix) if alpha == 0 else matrix * alpha


def central_value_gradient(fixture, alpha, mu):
    """Full vocabulary, independent 16-row blocks matching the frozen objective."""
    matrix = coefficient_at(fixture['matrix'], alpha)
    gradient = mu * matrix.copy()
    ce, kl, regularizer = 0.0, 0.0, float(mu * np.sum(matrix * matrix) / 2)
    maxima, normalizers = [], []
    for first in range(0, 96, 16):
        stop = first + 16
        phi, weight = fixture['phi'][first:stop], fixture['weight'][first:stop]
        logits = fixture['base'][first:stop].astype(np.float64) + phi @ matrix.T
        lp, maximum, log_z = log_probabilities(logits)
        probability = np.exp(lp)
        if first < 64:
            labels = fixture['labels'][first:stop]
            ce -= float(weight @ lp[np.arange(16), labels])
            probability[np.arange(16), labels] -= 1
        else:
            p0 = fixture['parent_p'][first - 64:stop - 64]
            lp0 = fixture['parent_lp'][first - 64:stop - 64]
            kl += float(weight @ np.sum(p0 * (lp0 - lp), axis=1))
            probability -= p0
        gradient += (probability * weight[:, None]).T @ phi
        maxima.append(maximum)
        normalizers.append(log_z)
    components = {'ce': ce, 'protection_kl': kl, 'regularizer': regularizer,
                  'objective': ce + kl + regularizer,
                  'gradient_norm_squared': float(np.sum(gradient * gradient))}
    return gradient, np.concatenate(maxima), np.concatenate(normalizers), components


def usage():
    own, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return {'controller_cpu_seconds': time.process_time(),
            'reaped_children_user_seconds': children.ru_utime,
            'reaped_children_system_seconds': children.ru_stime,
            'controller_maxrss_kib': own.ru_maxrss}
