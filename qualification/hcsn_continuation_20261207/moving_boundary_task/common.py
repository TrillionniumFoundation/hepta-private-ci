"""Frozen protocol constants, task populations and artifact identities."""
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
SEEDS = (870211, 870217, 870223)
POPULATIONS = (870509, 870521)
CONDS = ('id', 'amplitude', 'timing', 'noise', 'half_step', 'quarter_step')
RIDGES = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.)
HEAD_PENALTY, LEARNING_RATE, EPOCHS = 1e-3, .003, 80
SOURCE_FILES = ('model.py', 'common.py', 'qualify.py', 'experiment.py',
                'verify.py', 'PROTOCOL.md', 'DEVELOPMENT.md', 'geometry.npz', 'GEOMETRY.json')
THREAD_KEYS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
               'NUMEXPR_NUM_THREADS')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def sources():
    return {name: digest(HERE/name) for name in SOURCE_FILES}


def environment():
    return {'python': sys.version, 'numpy': np.__version__,
            'platform': platform.platform(),
            'threads': {k: os.environ.get(k) for k in THREAD_KEYS},
            'arithmetic': 'NumPy float64 CPU; no GPU kernel or GPU speed claim'}


def seal(output):
    output.mkdir(parents=True, exist_ok=False)
    result = {'sha256': sources(), 'environment': environment()}
    write_json(output/'SOURCE_SEAL.json', result)
    return result


def check_seal(output):
    expected = json.loads((output/'SOURCE_SEAL.json').read_text())
    if expected['sha256'] != sources():
        raise ArithmeticError('source identity changed after qualification')
    old, new = expected['environment'], environment()
    for key in ('python', 'numpy', 'threads'):
        if old[key] != new[key]:
            raise ArithmeticError('execution environment changed: '+key)
    if any(new['threads'][k] != '1' for k in THREAD_KEYS):
        raise ArithmeticError('all four declared thread variables must equal 1')
    return expected


def task(seed, count):
    rng = np.random.default_rng(seed)
    a, b = rng.uniform(-1., 1., (2, count))
    query = rng.choice([-1., 1.], count)
    starts = rng.integers(14, 21, count)
    x = np.zeros((count, 40, 5))
    x[:, :4, 0], x[:, :4, 1] = a[:, None], 1.
    for j, start in enumerate(starts):
        x[j, start:start+4, 2], x[j, start:start+4, 3] = b[j], 1.
    x[:, 30:, 4] = query[:, None]
    return x, np.where(query < 0, a, b)


def population(seed, count=256):
    x, y = task(seed, count)
    rng = np.random.default_rng(seed+1000000)
    a, b, query = x[:, 0, 0], x[:, :, 2].sum(1)/4, x[:, -1, 4]
    timing = np.zeros_like(x)
    astart, bstart, qstart = (rng.integers(0, 5, count),
                             rng.integers(12, 25, count), rng.integers(29, 36, count))
    for j in range(count):
        timing[j, astart[j]:astart[j]+4, 0] = a[j]
        timing[j, astart[j]:astart[j]+4, 1] = 1.
        timing[j, bstart[j]:bstart[j]+4, 2] = b[j]
        timing[j, bstart[j]:bstart[j]+4, 3] = 1.
        timing[j, qstart[j]:, 4] = query[j]
    amplitude = x.copy()
    amplitude[:, :, (0, 2)] *= 1.5
    noise = x.copy()
    noise[:, :, (0, 2)] += rng.normal(0., .03, (count, 40, 2))
    return {'id_x': x, 'id_y': y, 'amplitude_x': amplitude,
            'amplitude_y': 1.5*y, 'timing_x': timing, 'timing_y': y.copy(),
            'noise_x': noise, 'noise_y': y.copy(),
            'half_step_x': np.repeat(x, 2, axis=1), 'half_step_y': y.copy(),
            'quarter_step_x': np.repeat(x, 4, axis=1), 'quarter_step_y': y.copy()}


def ridge(features, target, value):
    design = np.column_stack([features, np.ones(len(target))])
    if value == 0.:
        weight = np.linalg.lstsq(design, target, rcond=None)[0]
    else:
        matrix = design.T@design/len(target)
        matrix += np.diag(np.r_[np.full(features.shape[1], value), 0.])
        weight = np.linalg.solve(matrix, design.T@target/len(target))
    residual = design.T@(design@weight-target)/len(target)
    residual[:-1] += value*weight[:-1]
    return weight, float(abs(residual).max())


def diagnostics(run):
    keys = ('mass_error', 'minimum_state', 'max_log_boundary_motion',
            'boundary_range', 'max_intercell_level_signal', 'coordinate_error',
            'events_per_cell')
    return {key: run[key] for key in keys}
