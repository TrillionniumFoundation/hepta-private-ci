"""Bounded stdlib-only worker for one registered 64-column parameter owner.

This program does not load a model, import NumPy, repair environments, or connect
to a network. A separately recorded controller transfers requests and receipts.
"""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import socket
import struct
import sys
import time

SCHEMA = 'pft.physical-target-gram.stdlib.v1'
SHAPES = {'H': (33, 64), 'P': (16, 64), 'B': (33, 16), 'C': (33, 28)}
MAX_JSON_BYTES = 262144


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path):
    if Path(path).stat().st_size > MAX_JSON_BYTES:
        raise ValueError('bounded JSON size exceeded')
    data = Path(path).read_bytes()
    if len(data) > MAX_JSON_BYTES:
        raise ValueError('bounded JSON size exceeded')
    return json.loads(data), hashlib.sha256(data).hexdigest()


def dump_new(path, item):
    with Path(path).open('x') as stream:
        json.dump(item, stream, indent=2, allow_nan=False)
        stream.write('\n')


def encode(matrix):
    rows, columns = len(matrix), len(matrix[0]) if matrix else 0
    if any(len(row) != columns for row in matrix):
        raise ValueError('ragged matrix')
    values = [float(value) for row in matrix for value in row]
    if not all(math.isfinite(value) for value in values):
        raise ValueError('nonfinite numeric output')
    raw = struct.pack('<'+'d'*len(values), *values)
    return {'shape': [rows, columns], 'dtype': '<f8',
            'sha256': hashlib.sha256(raw).hexdigest(),
            'data_base64': base64.b64encode(raw).decode('ascii')}


def decode(item, expected):
    if item['shape'] != list(expected) or item['dtype'] != '<f8':
        raise ValueError('array shape or dtype differs from registered dimensions')
    raw = base64.b64decode(item['data_base64'], validate=True)
    size = expected[0]*expected[1]
    if len(raw) != size*8 or hashlib.sha256(raw).hexdigest() != item['sha256']:
        raise ValueError('array length or byte digest differs')
    values = struct.unpack('<'+'d'*size, raw)
    if not all(math.isfinite(value) for value in values):
        raise ValueError('nonfinite input')
    return [list(values[i*expected[1]:(i+1)*expected[1]]) for i in range(expected[0])]


def transpose(matrix):
    return [list(column) for column in zip(*matrix)]


def multiply(a, b):
    if not a or not b or len(a[0]) != len(b):
        raise ValueError('matrix-product shape mismatch')
    bt = transpose(b)
    return [[math.fsum(x*y for x, y in zip(row, column)) for column in bt] for row in a]


def squared_norm(matrix):
    value = math.fsum(value*value for row in matrix for value in row)
    if not math.isfinite(value):
        raise ValueError('nonfinite squared norm')
    return value


def phase_statistics(phase, h, p, payload=None, residual=None):
    """Pure arithmetic entry for synthetic tests; real CLI fixes every shape."""
    if phase == 1:
        return {'PP': encode(multiply(p, transpose(p))),
                'HP': encode(multiply(h, transpose(p))), 'H_squared_norm': squared_norm(h)}, None
    if phase == 2:
        bp = multiply(payload, p)
        residual = [[x-y for x, y in zip(row, projection)] for row, projection in zip(h, bp)]
        return {'K': encode(multiply(residual, transpose(residual))),
                'P_cross': encode(multiply(p, transpose(residual)))}, residual
    if phase == 3:
        if residual is None:
            raise ValueError('phase 3 requires the bound phase 2 residual')
        update = multiply(transpose(residual), payload)
        return {'U': encode(update), 'HU': encode(multiply(h, update)),
                'PU': encode(multiply(p, update)), 'energy': squared_norm(update)/2}, None
    raise ValueError('phase must be 1, 2, or 3')


def apply_resource_limits():
    # Each worker process is isolated; no shared runtime/environment is changed.
    memory = 256*1024*1024
    old_soft, old_hard = resource.getrlimit(resource.RLIMIT_AS)
    if old_hard != resource.RLIM_INFINITY:
        memory = min(memory, old_hard)
    if old_soft != resource.RLIM_INFINITY:
        memory = min(memory, old_soft)
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    old_soft, old_hard = resource.getrlimit(resource.RLIMIT_CPU)
    cpu_hard = 55 if old_hard == resource.RLIM_INFINITY else min(55, old_hard)
    cpu_soft = min(50, cpu_hard) if old_soft == resource.RLIM_INFINITY else min(50, cpu_hard, old_soft)
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_soft, cpu_hard))
    available = os.sched_getaffinity(0)
    if not available:
        raise RuntimeError('no admitted CPU')
    os.sched_setaffinity(0, {min(available)})

    def expired(_signal, _frame):
        raise TimeoutError('worker wall-clock budget exceeded')

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(55)
    return {'address_space_bytes': memory, 'cpu_soft_seconds': cpu_soft,
            'cpu_hard_seconds': cpu_hard, 'wall_alarm_seconds': 55,
            'cpu_affinity': sorted(os.sched_getaffinity(0)), 'controller_outer_timeout_seconds': 60}


def run_worker(input_path, request_path, state, phase, *, enforce_limits=True):
    started, cpu_started = time.monotonic(), time.process_time()
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True)
    worker_path = Path(__file__).resolve()
    worker_sha = digest(worker_path)
    limits = apply_resource_limits() if enforce_limits else {'synthetic_test_only': True}
    # Never replay a phase after an ambiguous transport result.
    dump_new(state/f'phase_{phase}_started.json', {'schema': SCHEMA, 'phase': phase,
             'pid': os.getpid(), 'worker_sha256': worker_sha, 'started_unix_seconds': time.time()})
    report = {'schema': SCHEMA, 'phase': phase, 'complete': False, 'worker_sha256': worker_sha,
              'arithmetic': 'binary64 products accumulated with math.fsum',
              'limits': limits, 'hostname_observed': socket.gethostname(),
              'python_version': sys.version, 'pid': os.getpid(),
              'model_loads': 0, 'model_forwards': 0, 'network_calls_by_worker': 0,
              'integrity_errors': []}
    bindings = [(worker_path, worker_sha, 'worker')]
    original_error = None
    try:
        inputs, input_sha = load_json(input_path)
        request, request_sha = load_json(request_path)
        bindings.extend([(Path(input_path), input_sha, 'input'), (Path(request_path), request_sha, 'request')])
        report.update(input_sha256=input_sha, request_sha256=request_sha,
                      run_id=inputs['run_id'], owner_id=inputs['owner_id'],
                      source_commit=inputs['source_commit'],
                      parent_candidate_sha256=inputs['parent_candidate_sha256'])
        if inputs['schema'] != SCHEMA or request['schema'] != SCHEMA:
            raise ValueError('protocol schema mismatch')
        if inputs['case'] != 'case_03' or inputs['owner_id'] not in ('owner_0', 'owner_1'):
            raise ValueError('only registered case and owners are supported')
        expected_columns = [0, 64] if inputs['owner_id'] == 'owner_0' else [64, 128]
        if inputs['feature_columns'] != expected_columns:
            raise ValueError('owner parameter-column partition differs')
        if (inputs['worker_sha256'] != worker_sha or request['worker_sha256'] != worker_sha
                or request['input_sha256'] != input_sha or request['run_id'] != inputs['run_id']
                or request['owner_id'] != inputs['owner_id'] or request['phase'] != phase):
            raise ValueError('source/input/request identity mismatch')
        h, p = decode(inputs['H'], SHAPES['H']), decode(inputs['P'], SHAPES['P'])
        report['previous_receipt_sha256'] = request.get('previous_receipt_sha256')
        previous = None
        if phase > 1:
            previous_path = state/f'phase_{phase-1}_result.json'
            previous, previous_sha = load_json(previous_path)
            bindings.append((previous_path, previous_sha, 'previous receipt'))
            if (previous_sha != request['previous_receipt_sha256'] or not previous['complete']
                    or previous['run_id'] != inputs['run_id'] or previous['owner_id'] != inputs['owner_id']
                    or previous['input_sha256'] != input_sha or previous['worker_sha256'] != worker_sha
                    or previous['phase'] != phase-1):
                raise ValueError('previous phase receipt is not the bound successful predecessor')
        elif request.get('previous_receipt_sha256') is not None:
            raise ValueError('phase 1 must not name a predecessor')
        payload, residual = None, None
        if phase == 2:
            payload = decode(request['B'], SHAPES['B'])
        if phase == 3:
            payload = decode(request['C'], SHAPES['C'])
            residual_path = state/'phase_2_residual.json'
            residual_item, residual_sha = load_json(residual_path)
            bindings.append((residual_path, residual_sha, 'residual'))
            if residual_sha != previous['residual_sha256']:
                raise ValueError('phase 2 residual bytes changed')
            residual = decode(residual_item, SHAPES['H'])
        outputs, residual = phase_statistics(phase, h, p, payload, residual)
        if phase == 2:
            residual_path = state/'phase_2_residual.json'
            dump_new(residual_path, encode(residual))
            report['residual_sha256'] = digest(residual_path)
            bindings.append((residual_path, report['residual_sha256'], 'new residual'))
        report['outputs'] = outputs
        report['complete'] = True
    except BaseException as error:
        original_error = error
        report['error'] = repr(error)
        report['complete'] = False
    finally:
        for path, expected, label in bindings:
            try:
                if digest(path) != expected:
                    report['integrity_errors'].append(label+' bytes changed')
            except BaseException as error:
                report['integrity_errors'].append(f'{label} final digest: {error!r}')
        if report['integrity_errors']:
            report['complete'] = False
        report['wall_seconds'] = time.monotonic()-started
        report['cpu_seconds'] = time.process_time()-cpu_started
        report['peak_rss_KiB_linux'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        dump_new(state/f'phase_{phase}_result.json', report)
        if enforce_limits:
            signal.alarm(0)
    if original_error is not None:
        raise original_error
    if not report['complete']:
        raise RuntimeError('worker final integrity check failed')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--phase', type=int, choices=(1, 2, 3), required=True)
    args = parser.parse_args()
    report = run_worker(args.input, args.request, args.state, args.phase)
    print(json.dumps({key: report[key] for key in ('schema', 'phase', 'complete', 'owner_id', 'wall_seconds')}), flush=True)


if __name__ == '__main__':
    main()
