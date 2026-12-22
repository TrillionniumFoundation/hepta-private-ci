#!/usr/bin/env python3
"""Independent stdlib-only exact verification; never invoke original solver."""
import csv
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
SOURCE = Path('/tmp/hepta-upper32-exact-collocation-d01ae8c518bc-v2')
ORIGINAL = SOURCE / 'execution-v1'
OUT = ROOT / 'execution-v1'
PIN = {
    'FREEZE.json': '4f5d1d8bcdd82b35f1ff3b86638061bd12f3f3ac64368f4026b42dc52cf09077',
    'inputs/COLLOCATION_ROWS.f64le': '114e1a3d463bbc22ec95525809fc8b919e971f01bf1e4689994c8096de8fa928',
    'execution-v1/OUTPUT_MANIFEST.json': '8717a6515a41539e48675836f2b128086771c5ca71ae4c8cf266133fe39cbb06',
    'LAUNCH_RESULT.json': 'fc0efda73afaec64ffdb012885b149aaa779761711174b0d9a1d88fac2194e90',
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p, value):
    with p.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def exact_record(v):
    q = F(int(v['numerator']), int(v['denominator']))
    if str(q.numerator) != v['numerator'] or str(q.denominator) != v['denominator']:
        raise ValueError('noncanonical stored Fraction')
    return q


def encoded(v):
    return {'numerator': str(v.numerator), 'denominator': str(v.denominator),
            'binary64_approximation': float(v)}


def main():
    if sys.argv[1:] != ['--verify-once']:
        return 2
    started, cpu_started = time.perf_counter(), time.process_time()
    if OUT.exists():
        raise RuntimeError('verification already attempted')
    if os.statvfs(ROOT).f_bavail * os.statvfs(ROOT).f_frsize < 64 * 1024**2:
        raise RuntimeError('output free space below fixed precheck')
    affinity = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {affinity[0]})
    os.nice(15)
    for name, value in [(resource.RLIMIT_AS, 512 * 1024**2), (resource.RLIMIT_CPU, 60),
                        (resource.RLIMIT_FSIZE, 4 * 1024**2)]:
        old = resource.getrlimit(name)
        cap = value if old[1] == resource.RLIM_INFINITY else min(old[1], value)
        resource.setrlimit(name, (cap, cap))
    OUT.mkdir()
    write(OUT / 'START.json', {'input_pins': PIN, 'script_sha256': digest(Path(__file__)),
          'protocol_sha256': digest(ROOT / 'PROTOCOL.md'), 'pid': os.getpid(),
          'python': sys.version, 'affinity': sorted(os.sched_getaffinity(0)),
          'nice': os.getpriority(os.PRIO_PROCESS, 0), 'unix_ns': time.time_ns()})
    checks, cells, errors = [], [], []
    input_pins = {}
    counts = {'csv_rows': 0, 'exact_xtu_product_terms': 0, 'exact_residual_product_terms': 0,
              'witness_dot_product_terms': 0, 'witness_square_terms': 0,
              'witness_l1_terms': 0, 'residual_square_terms': 0,
              'float_solve': 0, 'qr': 0, 'elimination': 0, 'native_forward': 0}

    def require(name, ok):
        checks.append({'name': name, 'passed': bool(ok)})
        if not ok:
            raise ValueError(name)

    def pinned(path, expected, size=None):
        require('pin:' + str(path), path.is_file() and not path.is_symlink()
                and (size is None or path.stat().st_size == size) and digest(path) == expected)
        input_pins[str(path)] = {'sha256': expected, 'bytes': path.stat().st_size}

    try:
        def expired(_signal, _frame):
            raise TimeoutError('verification analysis exceeded 90 seconds')
        signal.signal(signal.SIGALRM, expired)
        signal.alarm(90)
        for relative, sha in PIN.items():
            pinned(SOURCE / relative, sha)
        freeze = json.loads((SOURCE / 'FREEZE.json').read_bytes())
        for e in freeze['files']:
            pinned(SOURCE / e['path'], e['sha256'], e['bytes'])
        manifest = json.loads((ORIGINAL / 'OUTPUT_MANIFEST.json').read_bytes())
        require('manifest_exclusion', manifest['excludes'] == ['OUTPUT_MANIFEST.json'])
        require('manifest_unique_paths', len({e['path'] for e in manifest['files']}) == len(manifest['files']))
        for e in manifest['files']:
            require('manifest_safe_relative:' + e['path'], len(Path(e['path']).parts) == 1)
            pinned(ORIGINAL / e['path'], e['sha256'], e['bytes'])
        actual = {str(p.relative_to(ORIGINAL)) for p in ORIGINAL.rglob('*') if p.is_file()}
        require('manifest_complete_files', actual == {e['path'] for e in manifest['files']} | {'OUTPUT_MANIFEST.json'})
        launch = json.loads((SOURCE / 'LAUNCH_RESULT.json').read_bytes())
        require('original_launch_success', launch['exit_code'] == 0 and launch['timed_out'] is False)
        pinned(SOURCE / 'STDOUT.txt', launch['stdout_sha256'], launch['stdout_bytes'])
        pinned(SOURCE / 'STDERR.txt', launch['stderr_sha256'], launch['stderr_bytes'])
        require('original_execution_bytes', sum(p.stat().st_size for p in ORIGINAL.rglob('*') if p.is_file()) == launch['final_execution_bytes'])
        report = json.loads((ORIGINAL / 'REPORT.json').read_bytes())
        original_checks = json.loads((ORIGINAL / 'CHECKS.json').read_bytes())
        require('original_report_passed', report['complete'] and report['passed'] and not report['errors'])
        require('original_78_checks', len(original_checks) == report['checks'] == 78 and all(c['passed'] for c in original_checks))
        require('original_errors_empty', json.loads((ORIGINAL / 'ERRORS.json').read_bytes()) == [])
        records = json.loads((ORIGINAL / 'CELL_RESULTS.json').read_bytes())
        require('all_four_records', [c['cell_id'] for c in records] == [4, 5, 6, 7])
        raw = (SOURCE / 'inputs/COLLOCATION_ROWS.f64le').read_bytes()
        require('binary_size', len(raw) == 32 * 80 * 4 * 9 * 8)
        values = struct.unpack('<' + 'd' * (len(raw) // 8), raw)
        require('binary_finite', all(math.isfinite(v) for v in values))
        for k, record in enumerate(records):
            cell = record['cell_id']
            require('per_cell_record:' + str(cell), record == json.loads((ORIGINAL / ('cell_%d.json' % cell)).read_bytes()))
            require('cell_shape:' + str(cell), record['shape'] == [2560, 8])
            path = ORIGINAL / record['witness_file']
            require('witness_name:' + str(cell), path.name == 'witness_cell_%d.csv' % cell)
            require('witness_sha:' + str(cell), digest(path) == record['witness_sha256'])
            witness = []
            with path.open(newline='') as f:
                reader = csv.reader(f)
                require('csv_header:' + str(cell), next(reader) == ['row', 'example_position', 'time', 'numerator', 'denominator'])
                for i, row in enumerate(reader):
                    if len(row) != 5 or [int(v) for v in row[:3]] != [i, i // 80, i % 80]:
                        raise ValueError('CSV order/width')
                    q = F(int(row[3]), int(row[4]))
                    if str(q.numerator) != row[3] or str(q.denominator) != row[4]:
                        raise ValueError('CSV noncanonical Fraction')
                    witness.append(q)
            require('csv_full_rows:' + str(cell), len(witness) == 2560)
            counts['csv_rows'] += len(witness)
            theta = [exact_record(q) for q in record['theta_exact']]
            require('theta_width:' + str(cell), len(theta) == 8)
            require('theta_float_identity:' + str(cell), theta == [F.from_float(v) for v in record['float_theta']])
            null = [F(0) for _ in range(8)]
            uy, n2, n1, upper, upper_inf = F(0), F(0), F(0), F(0), F(0)
            for i, u in enumerate(witness):
                row = [F.from_float(v) for v in values[(i * 4 + k) * 9:(i * 4 + k + 1) * 9]]
                require_bias = row[0] == 1
                if not require_bias:
                    raise ValueError('bias mismatch')
                x, y = row[:8], row[8]
                fitted = F(0)
                for j in range(8):
                    null[j] += x[j] * u
                    fitted += x[j] * theta[j]
                uy += u * y
                n2 += u * u
                n1 += abs(u)
                residual = y - fitted
                upper += residual * residual
                upper_inf = max(upper_inf, abs(residual))
            counts['exact_xtu_product_terms'] += 2560 * 8
            counts['exact_residual_product_terms'] += 2560 * 8
            for key in ['witness_dot_product_terms', 'witness_square_terms', 'witness_l1_terms', 'residual_square_terms']:
                counts[key] += 2560
            require('exact_null:' + str(cell), null == [F(0)] * 8 and null == [exact_record(q) for q in record['exact_left_null']])
            lower, lower_inf = (uy * uy / n2, abs(uy) / n1) if n2 else (F(0), F(0))
            fields = {'witness_dot_target': uy, 'witness_norm2_squared': n2, 'witness_norm1': n1,
                      'sse_lower': lower, 'sse_upper': upper, 'mse_lower': lower / 2560,
                      'mse_upper': upper / 2560, 'infinity_lower': lower_inf, 'infinity_upper': upper_inf}
            for field, value in fields.items():
                require(field + ':' + str(cell), value == exact_record(record[field]))
            require('bounds:' + str(cell), 0 <= lower <= upper and 0 <= lower_inf <= upper_inf)
            require('incompatibility:' + str(cell), (uy != 0) == record['exact_incompatibility'])
            require('achieved:' + str(cell), (upper == 0) == record['exact_achieved_fit'])
            ratio = lower / upper if upper else None
            require('ratio:' + str(cell), ratio == (exact_record(record['lower_upper_ratio']) if record['lower_upper_ratio'] is not None else None))
            cells.append({'cell_id': cell, **{k: encoded(v) for k, v in fields.items()},
                          'sse_gap': encoded(upper - lower), 'mse_gap': encoded((upper - lower) / 2560),
                          'relative_gap': encoded(1 - ratio) if ratio is not None else None,
                          'ratio': encoded(ratio) if ratio is not None else None,
                          'exact_lower_equals_upper': lower == upper, 'exact_positive_lower': lower > 0,
                          'negative_gain_columns': [j for j in [6, 7] if theta[j] < 0],
                          'witness_sha256': record['witness_sha256'], 'exact_null': [encoded(q) for q in null]})
        for path, pin in list(input_pins.items()):
            pinned(Path(path), pin['sha256'], pin['bytes'])
        require('no_numeric_solver_import', not any(k.split('.')[0] in {'numpy', 'scipy'} for k in sys.modules))
    except BaseException as error:
        errors.append({'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()})
    finally:
        signal.alarm(0)
    write(OUT / 'INPUT_PINS.json', input_pins)
    write(OUT / 'CHECKS.json', checks)
    result = {'passed': len(cells) == 4 and not errors and all(c['passed'] for c in checks),
              'cells': cells, 'counts': counts, 'errors': errors, 'checks': len(checks),
              'sampled_before_result_write_wall_seconds': time.perf_counter() - started,
              'sampled_before_result_write_cpu_seconds': time.process_time() - cpu_started,
              'scope': 'Independent exact saved-witness verification; no witness/solver/model rerun'}
    write(OUT / 'RESULT.json', result)
    manifest = [{'path': p.name, 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in sorted(OUT.iterdir()) if p.is_file()]
    write(OUT / 'OUTPUT_MANIFEST.json', {'files': manifest, 'excludes': ['OUTPUT_MANIFEST.json']})
    print(json.dumps({'passed': result['passed'], 'checks': len(checks), 'counts': counts,
          'cells': [{'cell_id': c['cell_id'], 'positive_lower': c['exact_positive_lower'],
                     'mse_lower': c['mse_lower']['binary64_approximation'],
                     'mse_gap': c['mse_gap']['binary64_approximation'],
                     'relative_gap': c['relative_gap']['binary64_approximation'],
                     'exact_equal': c['exact_lower_equals_upper'], 'negative_gain_columns': c['negative_gain_columns']}
                    for c in cells], 'errors': errors}), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
