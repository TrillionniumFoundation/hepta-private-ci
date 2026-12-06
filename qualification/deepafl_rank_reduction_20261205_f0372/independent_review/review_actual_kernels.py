"""Explicit additional review of actual implementation on retained matrices.

Fresh output directory only. The source bytes executed here are snapshotted;
the original exploratory observations and negative are never overwritten.
"""

import argparse
import hashlib
import json
from pathlib import Path
import warnings

import mpmath as mp
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits


ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=ROOT / 'reviewed_kernels_initial.py')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    source = args.source.read_bytes()
    (args.output / 'source_snapshot.py').write_bytes(source)
    namespace = {}
    exec(compile(source, str(args.source), 'exec'), namespace)
    input_path = ROOT / 'recorded_repeat/exact_matrices.npz'
    with np.load(input_path, allow_pickle=False) as archive:
        arrays = {key: archive[key].copy() for key in archive.files}
    initial = [json.loads(line) for line in (ROOT / 'exploratory_initial.stdout.jsonl').read_text().splitlines()]
    reference = json.loads((ROOT / 'high_precision_result.json').read_text())['observations'][-1]
    with mp.workdps(120):
        optimum = mp.matrix([[mp.mpf(v) for v in row] for row in reference['reference_matrix_decimal']])
    rows, retained = [], {}
    with threadpool_limits(1):
        pools = threadpool_info()
        for original in initial:
            name = original['case']
            f, w, residual = (arrays[name + '_' + key] for key in ('F', 'W', 'R'))
            gamma = float(arrays[name + '_gamma'])
            row = {'case': name, 'arms': {}}
            for arm in ('dense', 'reduced'):
                try:
                    layer = namespace[arm + '_update'](f, residual, w, gamma)
                    omega = namespace['materialize'](layer)
                    retained[name + '_' + arm + '_omega'] = omega
                    retained[name + '_' + arm + '_delta'] = layer['delta']
                    row['arms'][arm] = {'returned': True,
                        'certificate': namespace['certificate'](f, residual, w, gamma, layer),
                        'omega_finite': bool(np.isfinite(omega).all()),
                        'delta_finite': bool(np.isfinite(layer['delta']).all())}
                    if name == 'tiny_gamma_rank_deficient':
                        with mp.workdps(120):
                            actual = mp.matrix([[mp.mpf(float(v)) for v in line] for line in omega])
                            row['arms'][arm]['high_precision_forward_relative_error'] = mp.nstr(
                                mp.norm(actual - optimum) / mp.norm(optimum), 40)
                except Exception as error:
                    row['arms'][arm] = {'returned': False, 'error_type': type(error).__name__, 'error': str(error)}
            if all(row['arms'][arm]['returned'] for arm in ('dense', 'reduced')):
                a, b = (retained[name + '_' + arm + '_omega'] for arm in ('dense', 'reduced'))
                row['full_reduced_relative'] = float(np.linalg.norm(a - b) / max(1., np.linalg.norm(b)))
            rows.append(row)
        overflow = []
        for magnitude in (1e154, 1e200):
            f = np.array([[magnitude]])
            w, residual = f.copy(), np.array([[1.]])
            for arm in ('dense', 'reduced'):
                row = {'magnitude': magnitude, 'arm': arm}
                with warnings.catch_warnings(record=True) as warning_rows:
                    warnings.simplefilter('always')
                    try:
                        layer = namespace[arm + '_update'](f, residual, w, 1.)
                        omega = namespace['materialize'](layer)
                        row.update(returned=True, omega_repr=repr(omega), delta_repr=repr(layer['delta']),
                                   all_outputs_finite=bool(np.isfinite(omega).all() and np.isfinite(layer['delta']).all()))
                    except Exception as error:
                        row.update(returned=False, error_type=type(error).__name__, error=str(error))
                    row['warnings'] = [str(warning.message) for warning in warning_rows]
                overflow.append(row)
    np.savez_compressed(args.output / 'actual_kernel_arrays.npz', **retained)
    report = {'schema': 'hepta.deepafl-rank-actual-kernel-independent-review-v1',
              'phase': 'Additional explicit implementation review after exploratory formula checks',
              'source_sha256': hashlib.sha256(source).hexdigest(),
              'source_path_after_sha256': hashlib.sha256(args.source.read_bytes()).hexdigest(),
              'exact_matrices_sha256': hashlib.sha256(input_path.read_bytes()).hexdigest(),
              'cases': rows, 'finite_overflow_controls': overflow,
              'threadpools': pools, 'speed_benchmark': False,
              'held_out_data_accessed': False, 'equivalence_tolerance_applied': False,
              'interval_arithmetic_certificate': False}
    (args.output / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'source_sha256': report['source_sha256'], 'cases': len(rows),
                      'negative': next(row for row in rows if row['case'] == 'tiny_gamma_rank_deficient'),
                      'finite_overflow_controls': overflow}, indent=2))


if __name__ == '__main__':
    main()
