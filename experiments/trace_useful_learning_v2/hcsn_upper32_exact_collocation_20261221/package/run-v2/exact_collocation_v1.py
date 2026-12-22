#!/usr/bin/env python3
"""One frozen exact lower-bound analysis of saved 2560 x 8 designs."""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import time
WALL_START, CPU_START = time.perf_counter(), time.process_time()
import csv
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import resource
import signal
import sys
import traceback
import numpy as np
import scipy
from scipy import linalg

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'execution-v1'
ID = 'upper32-exact-collocation-round0-d01ae8c518bc-v2'
N, P = 2560, 8


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')


def exact(value):
    return F.from_float(float(value))


def encoded(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'binary64_approximation': float(value)}


def solve_exact(matrix, rhs, counts):
    a = [list(row) + [value] for row, value in zip(matrix, rhs)]
    for col in range(P):
        pivot = next((j for j in range(col, P) if a[j][col]), None)
        if pivot is None:
            raise ValueError('preselected 8-row matrix is exactly singular')
        a[col], a[pivot] = a[pivot], a[col]
        diagonal = a[col][col]
        for k in range(col, P + 1):
            a[col][k] /= diagonal
            counts['exact_solver_divisions'] += 1
        for j in range(P):
            if j == col:
                continue
            coefficient = a[j][col]
            for k in range(col, P + 1):
                a[j][k] -= coefficient * a[col][k]
                counts['exact_solver_multiply_subtract_pairs'] += 1
    return [a[j][-1] for j in range(P)]


def main():
    if sys.argv[1:] != ['--run-frozen-once']:
        print('Prepared only. Requires frozen independent source review.')
        return 2
    if OUT.exists():
        raise RuntimeError('original execution already exists')
    fs = os.statvfs(ROOT)
    available = fs.f_bavail * fs.f_frsize
    if available < 128 * 1024**2:
        raise RuntimeError('less than 128 MiB available')
    affinity = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {affinity[0]})
    limits = []
    for key, requested in ((resource.RLIMIT_AS, 2 * 1024**3),
                           (resource.RLIMIT_CPU, 180), (resource.RLIMIT_FSIZE, 16 * 1024**2)):
        old = resource.getrlimit(key)
        cap = requested if old[1] == resource.RLIM_INFINITY else min(requested, old[1])
        resource.setrlimit(key, (cap, cap))
        limits.append({'resource': key, 'limit': list(resource.getrlimit(key))})
    OUT.mkdir()
    env = {'python': sys.version, 'numpy': np.__version__, 'scipy': scipy.__version__,
           'platform': platform.platform(), 'byteorder': sys.byteorder,
           'affinity_before': affinity, 'affinity_actual': sorted(os.sched_getaffinity(0)),
           'limits': limits, 'available_bytes': available}
    write(OUT / 'START.json', {'experiment_id': ID, 'environment': env,
                              'unix_ns': time.time_ns(), 'pid': os.getpid()})
    checks, cells, errors = [], [], []
    counts = dict(float_least_squares=0, float_pivoted_qr=0, exact_linear_systems=0,
                  exact_xtr_product_terms=0, exact_xtu_product_terms=0,
                  exact_feasible_residual_product_terms=0, exact_u_dot_y_terms=0,
                  exact_u_square_terms=0, exact_u_l1_terms=0, exact_residual_square_terms=0,
                  exact_solver_divisions=0, exact_solver_multiply_subtract_pairs=0,
                  native_forward_calls=0, native_law_calls=0, target_solves=0,
                  training_updates=0, body_vjp=0, body_jvp=0, ce_evaluations=0, cloud_requests=0)

    def require(name, okay, **detail):
        row = dict(name=name, passed=bool(okay), **detail)
        checks.append(row)
        if not okay:
            raise ValueError(name)

    def verify(freeze, phase):
        for entry in freeze['files']:
            path = ROOT / entry['path']
            require(phase + ':' + entry['path'], path.is_file() and not path.is_symlink()
                    and path.stat().st_size == entry['bytes'] and digest(path) == entry['sha256'])

    try:
        def expired(_signal, _frame):
            raise TimeoutError('fixed 240-second wall budget')
        signal.signal(signal.SIGALRM, expired)
        signal.alarm(240)
        freeze = json.loads((ROOT / 'FREEZE.json').read_bytes())
        verify(freeze, 'before')
        metadata = json.loads((ROOT / 'inputs/EVIDENCE_ROWS.json').read_bytes())
        require('input_shape_metadata', metadata['expected_full_rows'] == 10240
                and metadata['steps_per_example'] == 80
                and metadata['upper_cells'] == [4, 5, 6, 7]
                and metadata['collocation_rows']['columns'] ==
                ['1', 'self', 'lower0', 'lower1', 'lower2', 'lower3', 'negative_Call', 'Risk', 'drive'])
        raw = (ROOT / 'inputs/COLLOCATION_ROWS.f64le').read_bytes()
        require('input_exact_bytes', len(raw) == 32 * 80 * 4 * 9 * 8)
        rows = np.frombuffer(raw, dtype='<f8').reshape(32, 80, 4, 9)
        require('input_finite', np.all(np.isfinite(rows)))
        require('bias_column', np.all(rows[..., 0] == 1.0))
        for index, cell_id in enumerate((4, 5, 6, 7)):
            begun = time.perf_counter()
            design = np.array(rows[:, :, index, :8].reshape(N, P), dtype=np.float64)
            target = np.array(rows[:, :, index, 8].reshape(N), dtype=np.float64)
            theta, residuals, rank, singular = linalg.lstsq(
                design, target, cond=None, lapack_driver='gelsd', check_finite=True)
            counts['float_least_squares'] += 1
            residual = target - design @ theta
            q, r, pivots_all = linalg.qr(design.T, pivoting=True, mode='economic', check_finite=True)
            counts['float_pivoted_qr'] += 1
            pivots = [int(j) for j in pivots_all[:P]]
            require('finite_float_diagnostics:%d' % cell_id,
                    np.all(np.isfinite(theta)) and np.all(np.isfinite(residual))
                    and np.all(np.isfinite(singular)) and len(set(pivots)) == P)
            x = [[exact(v) for v in row] for row in design]
            y, seed = [exact(v) for v in target], [exact(v) for v in residual]
            theta_exact = [exact(v) for v in theta]
            xtr = [sum((x[i][j] * seed[i] for i in range(N)), F(0)) for j in range(P)]
            counts['exact_xtr_product_terms'] += N * P
            matrix = [[x[i][j] for i in pivots] for j in range(P)]
            correction = solve_exact(matrix, [-v for v in xtr], counts)
            counts['exact_linear_systems'] += 1
            witness = list(seed)
            for i, delta in zip(pivots, correction):
                witness[i] += delta
            null_values = [sum((x[i][j] * witness[i] for i in range(N)), F(0)) for j in range(P)]
            counts['exact_xtu_product_terms'] += N * P
            for j, value in enumerate(null_values):
                require('exact_left_null:%d:%d' % (cell_id, j), value == 0)
            uy = sum((u * value for u, value in zip(witness, y)), F(0))
            norm2 = sum((u * u for u in witness), F(0))
            norm1 = sum((abs(u) for u in witness), F(0))
            counts['exact_u_dot_y_terms'] += N
            counts['exact_u_square_terms'] += N
            counts['exact_u_l1_terms'] += N
            fitted_residual = [y[i] - sum((x[i][j] * theta_exact[j] for j in range(P)), F(0))
                               for i in range(N)]
            counts['exact_feasible_residual_product_terms'] += N * P
            upper = sum((v * v for v in fitted_residual), F(0))
            counts['exact_residual_square_terms'] += N
            upper_inf = max(abs(v) for v in fitted_residual)
            if norm2:
                lower, lower_inf = uy * uy / norm2, abs(uy) / norm1
            else:
                require('zero_witness_dot:%d' % cell_id, uy == 0 and norm1 == 0)
                lower, lower_inf = F(0), F(0)
            require('exact_sse_bounds:%d' % cell_id, 0 <= lower <= upper)
            require('exact_infinity_bounds:%d' % cell_id, 0 <= lower_inf <= upper_inf)
            path = OUT / ('witness_cell_%d.csv' % cell_id)
            with path.open('x', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['row', 'example_position', 'time', 'numerator', 'denominator'])
                for i, value in enumerate(witness):
                    writer.writerow([i, i // 80, i % 80, value.numerator, value.denominator])
            record = dict(cell_id=cell_id, shape=[N, P],
                upper_bound_scope="Unconstrained R8 fixed design; original gain constraints are not verified.",
                float_rank=int(rank),
                singular_values=singular.tolist(), float_theta=theta.tolist(),
                float_sse_diagnostic=float(np.dot(residual, residual)),
                float_lapack_residuals=np.asarray(residuals).tolist(), pivot_rows=pivots,
                theta_exact=[encoded(v) for v in theta_exact],
                exact_left_null=[encoded(v) for v in null_values],
                witness_dot_target=encoded(uy), witness_norm2_squared=encoded(norm2),
                witness_norm1=encoded(norm1), sse_lower=encoded(lower), sse_upper=encoded(upper),
                mse_lower=encoded(lower / N), mse_upper=encoded(upper / N),
                infinity_lower=encoded(lower_inf), infinity_upper=encoded(upper_inf),
                lower_upper_ratio=encoded(lower / upper) if upper else None,
                exact_incompatibility=uy != 0, exact_achieved_fit=upper == 0,
                witness_file=path.name, witness_sha256=digest(path),
                wall_seconds=time.perf_counter() - begun)
            cells.append(record)
            write(OUT / ('cell_%d.json' % cell_id), record)
            total_bytes = sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())
            require('output_budget:%d' % cell_id, total_bytes <= 32 * 1024**2, bytes=total_bytes)
            print(json.dumps({'cell_complete': cell_id, 'exact_incompatibility': uy != 0,
                              'sse_lower_approximation': float(lower),
                              'sse_upper_approximation': float(upper)}), flush=True)
        for key in ('float_least_squares', 'float_pivoted_qr', 'exact_linear_systems'):
            require('planned_count:' + key, counts[key] == 4)
        for key in ('exact_xtr_product_terms', 'exact_xtu_product_terms', 'exact_feasible_residual_product_terms'):
            require('planned_count:' + key, counts[key] == 81920)
        verify(freeze, 'after')
    except BaseException as error:
        errors.append({'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()})
    finally:
        signal.alarm(0)
    write(OUT / 'CELL_RESULTS.json', cells)
    write(OUT / 'CHECKS.json', checks)
    write(OUT / 'ERRORS.json', errors)
    report = {'experiment_id': ID, 'complete': len(cells) == 4,
              'passed': len(cells) == 4 and not errors and all(c['passed'] for c in checks),
              'exact_incompatible_cells': [c['cell_id'] for c in cells if c['exact_incompatibility']],
              'checks': len(checks), 'counts': counts, 'errors': errors, 'environment': env,
              'wall_seconds': time.perf_counter() - WALL_START, 'cpu_seconds': time.process_time() - CPU_START,
              'scope': 'Exact rational fixed saved design; no native feedback or new task-quality claim.'}
    write(OUT / 'REPORT.json', report)
    files = [{'path': str(p.relative_to(OUT)), 'bytes': p.stat().st_size, 'sha256': digest(p)}
             for p in sorted(OUT.rglob('*')) if p.is_file()]
    write(OUT / 'OUTPUT_MANIFEST.json', {'files': files, 'excludes': ['OUTPUT_MANIFEST.json']})
    print(json.dumps(report), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
