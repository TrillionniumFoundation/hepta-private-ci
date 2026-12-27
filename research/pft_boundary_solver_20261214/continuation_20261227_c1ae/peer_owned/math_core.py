"""Frozen full-vocabulary objective for the peer-owned training experiment."""

import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import time

import numpy as np
from scipy.special import logsumexp

INPUT_SHA = '3808619e95c586d1cd87ec1df14016e6928f4245cdb5083f0881d64e81b4b916'
INPUT_SIZE = 17810025
V, D, R, TRAIN = 50304, 9, 96, 64
MU, ALPHA, STEPS = 0.1, 10.0 / 11.0, 200
PARTS = ((0, 25152), (25152, 50304))
CHECKPOINTS = (0, 1, 10, 50, 100, 200)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).digest()


def file_sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def save_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_bytes(canonical(value) + b'\n')
    temporary.replace(path)


def environment(expected_threads):
    libraries = sorted({line.split(maxsplit=5)[-1].strip()
                        for line in Path('/proc/self/maps').read_text().splitlines()
                        if 'openblas' in line.lower() and '/' in line})
    pools = []
    for path in libraries:
        handle = ctypes.CDLL(path)
        for name in ('scipy_openblas_get_num_threads64_', 'scipy_openblas_get_num_threads',
                     'openblas_get_num_threads64_', 'openblas_get_num_threads'):
            if hasattr(handle, name):
                get = getattr(handle, name)
                get.restype, get.argtypes = ctypes.c_int, []
                pools.append({'library': path, 'threads': get(), 'getter': name})
                break
    if not pools or any(pool['threads'] != expected_threads for pool in pools):
        raise ValueError('observed BLAS thread count does not match protocol')
    affinity = sorted(os.sched_getaffinity(0))
    if len(affinity) != 2:
        raise ValueError('experiment must inherit exactly two allowed logical CPUs')
    return {'pid': os.getpid(), 'numpy': np.__version__, 'python': platform.python_version(),
            'platform': platform.platform(), 'blas': pools, 'affinity': affinity,
            'host_sha256': sha(platform.node().encode()).hex(),
            'boot_sha256': file_sha('/proc/sys/kernel/random/boot_id'),
            'loadavg': list(os.getloadavg()), 'exclusive_host': False,
            'cgroup': Path('/proc/self/cgroup').read_text()}


def load_inputs(path):
    path = Path(path)
    if path.stat().st_size != INPUT_SIZE or file_sha(path) != INPUT_SHA:
        raise ValueError('frozen training/protection input identity mismatch')
    with np.load(path, allow_pickle=False) as archive:
        wanted = {f'{split}_{key}' for split in ('train', 'protection')
                  for key in ('z', 'phi', 'y', 'task')}
        if set(archive.files) != wanted:
            raise ValueError('unexpected input arrays; held-out data are not accepted')
        data = {key: archive[key] for key in wanted}
    for split, n, tasks in (('train', TRAIN, 32), ('protection', R - TRAIN, 16)):
        for key, shape, dtype in (('z', (n, V), '<f4'), ('phi', (n, D), '<f8'),
                                  ('y', (n,), '<i8'), ('task', (n,), '<i8')):
            a = data[f'{split}_{key}']
            if a.shape != shape or a.dtype.str != dtype or not np.isfinite(a).all():
                raise ValueError('frozen shape/dtype/finiteness mismatch')
        _, count = np.unique(data[f'{split}_task'], return_counts=True)
        if len(count) != tasks or not np.all(count == 2):
            raise ValueError('task weights differ from the fixed protocol')
    base = np.concatenate((data['train_z'], data['protection_z'])).astype('<f8')
    phi = np.concatenate((data['train_phi'], data['protection_phi']))
    if np.linalg.norm(phi, axis=1).max() > 1.001:
        raise ValueError('feature norm exceeds the declared smoothness domain')
    labels = data['train_y']
    if np.any((labels < 0) | (labels >= V)):
        raise ValueError('invalid training label')
    q = np.zeros((R, V), dtype='<f8')
    q[np.arange(TRAIN), labels] = 1
    lp0 = np.empty((R - TRAIN, V), dtype='<f8')
    for first in range(0, R - TRAIN, 16):
        z = base[TRAIN + first:TRAIN + first + 16]
        lp0[first:first + 16] = z - logsumexp(z, axis=1)[:, None]
    q[TRAIN:] = np.exp(lp0)
    mass = q.sum(axis=1)
    if np.any((mass <= 0) | (mass > 1.001)) or np.any(q < 0):
        raise ValueError('teacher mass violates the declared contract')
    weight = np.r_[np.full(TRAIN, 1 / TRAIN), np.full(R - TRAIN, 1 / (R - TRAIN))]
    return {'base': base, 'phi': phi, 'q': q, 'lp0': lp0, 'mass': mass,
            'weight': weight, 'labels': labels}


def make_blocks(data):
    blocks = []
    for lo, hi in PARTS:
        q = data['q'][:, lo:hi].copy()
        base = data['base'][:, lo:hi].copy()
        t = (q * data['weight'][:, None]).T @ data['phi']
        c = float(np.sum(data['weight'][TRAIN:, None] * q[TRAIN:] * data['lp0'][:, lo:hi])
                  - np.sum(data['weight'][:, None] * q * base))
        blocks.append({'base': base, 'phi': data['phi'], 'weight_mass': data['weight'] * data['mass'],
                       'target': t, 'constant': np.array(c), 'mass': data['mass']})
    return blocks


def local_gradient(block, matrix, exponent, sums):
    probability = exponent / sums[:, None]
    gradient = MU * matrix + (probability * block['weight_mass'][:, None]).T @ block['phi'] - block['target']
    term = MU * np.sum(matrix * matrix) / 2 - np.sum(block['target'] * matrix) + float(block['constant'])
    if not np.isfinite(gradient).all() or not np.isfinite(term):
        raise ValueError('nonfinite local gradient/objective')
    return gradient, float(term)


def independent_final(data, matrix):
    """Row-wise original loss and outer-product gradient; no precomputed T/C."""
    started, cpu = time.perf_counter(), time.process_time()
    gradient = MU * matrix.copy()
    ce, protection = [], []
    normalizers, predictions = [], []
    for r in range(R):
        z = data['base'][r] + matrix @ data['phi'][r]
        m = float(z.max())
        exponential = np.exp(z - m)
        total = math.fsum(exponential.tolist())
        log_z = m + math.log(total)
        probability = exponential / total
        residual = data['mass'][r] * probability - data['q'][r]
        gradient += data['weight'][r] * residual[:, None] * data['phi'][r][None, :]
        if r < TRAIN:
            ce.append(data['weight'][r] * (log_z - z[data['labels'][r]]))
        else:
            protection.append(data['weight'][r] * math.fsum(
                (data['q'][r] * (data['lp0'][r - TRAIN] - z + log_z)).tolist()))
        normalizers.append(log_z)
        predictions.append(int(np.argmax(z)))
    regularizer = MU * float(np.sum(matrix * matrix)) / 2
    residual = float(np.linalg.norm(gradient))
    return {'objective': math.fsum(ce) + math.fsum(protection) + regularizer,
            'training_ce': math.fsum(ce), 'protection_literal_loss': math.fsum(protection),
            'regularizer': regularizer, 'gradient_l2': residual,
            'parameter_error_bound_from_diagnostic': residual / MU,
            'objective_gap_bound_from_diagnostic': residual * residual / (2 * MU),
            'rigorous_floating_point_enclosure': False,
            'training_correct': int(np.sum(np.array(predictions[:TRAIN]) == data['labels'])),
            'teacher_mass_max_abs_error': float(np.max(np.abs(data['mass'] - 1))),
            'wall_seconds': time.perf_counter() - started, 'cpu_seconds': time.process_time() - cpu}, gradient, np.array(normalizers)
