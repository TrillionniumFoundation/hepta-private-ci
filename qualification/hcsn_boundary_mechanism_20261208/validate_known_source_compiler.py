"""Reproduce the declared known-source inverse grid and source-omission witness.

Sources and boundary values are specified before the teacher resolvent. No
source is manufactured by applying a candidate generator to target fields.
"""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy

from known_source_compiler import BirthDeath, compile_known_sources, forward_probe


ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe_record(probe):
    return {
        'discount': probe.discount,
        'boundary': list(probe.boundary),
        'values': probe.values.tolist(),
        'source': probe.source.tolist(),
        'topology': probe.topology,
        'field_unit': probe.field_unit,
        'source_unit': probe.source_unit,
        'time_unit': probe.time_unit,
        'field_scale': probe.field_scale,
    }


def run_case(topology, n, discounts):
    x = np.arange(1, n + 1) / (n + 1)
    index = np.arange(1, n + 1)
    left = 1 + .2 * np.sin(.4 * index) + .1 * x
    right = 1.1 + .15 * np.cos(.7 * index)
    if topology == 'reflecting_upper':
        right[-1] = 0.
    teacher = BirthDeath(left, right, topology)
    sources = (1 + .3 * x, x - .45)
    boundaries = ((.3, 0.), (-.2, .6 if topology == 'absorbing_both' else 0.))
    start = time.perf_counter()
    first = forward_probe(teacher, discounts[0], sources[0], boundaries[0],
                          field_unit='currency')
    second = forward_probe(teacher, discounts[1], sources[1], boundaries[1],
                           field_unit='signal')
    teacher_seconds = time.perf_counter() - start
    start = time.perf_counter()
    compiled = compile_known_sources(first, second)
    inverse_and_verification_seconds = time.perf_counter() - start
    rate_error = float(max(np.max(np.abs(compiled.model.left - left)),
                           np.max(np.abs(compiled.model.right - right))))
    positive_mask = right > 0
    rate_relative_error = float(max(np.max(np.abs(compiled.model.left / left - 1)),
        np.max(np.abs(compiled.model.right[positive_mask] / right[positive_mask] - 1))))
    # Independent, unseen reward and discount: this is operator-law validation,
    # not a held-out downstream perception or language task.
    holdout_source = .1 * np.cos(2 * x) - .05
    holdout_boundary = (.17, -.23 if topology == 'absorbing_both' else 0.)
    holdout_teacher = forward_probe(teacher, .37, holdout_source, holdout_boundary)
    holdout_compiled = forward_probe(compiled.model, .37, holdout_source, holdout_boundary)
    holdout_error = float(np.max(np.abs(holdout_teacher.values - holdout_compiled.values)))
    if rate_relative_error > 1e-9 or holdout_error > 1e-9:
        raise AssertionError('declared operator recovery accuracy was not met')
    return {
        'topology': topology,
        'active_sites': n,
        'discounts': list(discounts),
        'teacher_left': left.tolist(),
        'teacher_right': right.tolist(),
        'probes': [probe_record(first), probe_record(second)],
        'compiled_left': compiled.model.left.tolist(),
        'compiled_right': compiled.model.right.tolist(),
        'rate_max_abs_error': rate_error,
        'rate_max_relative_error': rate_relative_error,
        'row_condition_numbers': list(compiled.row_condition_numbers),
        'row_smallest_singular_values': list(compiled.row_smallest_singular_values),
        'equation_scaled_max_abs': compiled.equation_scaled_max_abs,
        'equation_backward_error': compiled.equation_backward_error,
        'independent_banded_forward_scaled_max_abs': compiled.forward_field_scaled_max_abs,
        'holdout_probe': probe_record(holdout_teacher),
        'holdout_compiled_values': holdout_compiled.values.tolist(),
        'holdout_max_abs_error': holdout_error,
        'teacher_forward_seconds': teacher_seconds,
        'inverse_with_forward_validation_seconds': inverse_and_verification_seconds,
        'accepted': True,
    }


def omission_witness():
    teacher = BirthDeath(np.array([2.]), np.array([3.]))
    first = forward_probe(teacher, .5, [-.2], (1., 0.))
    second = forward_probe(teacher, .5, [-.3], (0., 1.))
    correct = compile_known_sources(first, second)
    wrong = compile_known_sources(replace(first, source=np.zeros(1)),
                                   replace(second, source=np.zeros(1)))
    expected_wrong = np.array([.9, 1.35])
    np.testing.assert_allclose([wrong.model.left[0], wrong.model.right[0]], expected_wrong,
                               rtol=2e-14, atol=2e-14)
    return {
        'explanation': 'Omitting a known source can yield a different admissible clock, not merely a refusal.',
        'supplied_probes': [probe_record(first), probe_record(second)],
        'true_rates': [2., 3.],
        'correct_source_recovered_rates': [float(correct.model.left[0]), float(correct.model.right[0])],
        'omitted_source_recovered_rates': [float(wrong.model.left[0]), float(wrong.model.right[0])],
        'omitted_source_rate_relative_error': .55,
        'true_mean_first_exit_time': .2,
        'omitted_source_mean_first_exit_time': float(1 / (wrong.model.left[0] + wrong.model.right[0])),
        'wrong_model_forward_error_under_wrong_zero_source_contract': wrong.forward_field_scaled_max_abs,
    }


def main():
    cases = []
    failures = []
    # Fixed grid: three sizes, two discount pairs, both declared topologies.
    # Refusals are retained in the output, never silently discarded.
    for topology in ('absorbing_both', 'reflecting_upper'):
        for n in (3, 9, 21):
            for discounts in ((0., 0.), (.2, .7)):
                try:
                    cases.append(run_case(topology, n, discounts))
                except (ValueError, AssertionError) as error:
                    failures.append({'topology': topology, 'active_sites': n,
                                     'discounts': list(discounts), 'error': str(error)})
    source_files = ('known_source_compiler.py', 'test_known_source_compiler.py',
                    'validate_known_source_compiler.py', 'generator_compiler.py')
    report = {
        'scope': 'Conditional finite-generator inverse with supplied full fields and independently known running sources.',
        'not_demonstrated': ['source acquisition', 'financial price fitting', 'continuum SG exactness',
                            'original HCSN parameter-family membership', 'multimodal representation learning',
                            'end-to-end BP replacement or training speedup'],
        'teacher_construction': {
            'x': 'i/(n+1), i=1,...,n',
            'left': '1 + 0.2*sin(0.4*i) + 0.1*x',
            'right': '1.1 + 0.15*cos(0.7*i); final right=0 only at reflecting cap',
            'sources': ['1 + 0.3*x', 'x - 0.45'],
            'boundaries': ['(0.3,0)', '(-0.2,0.6) for absorbing; (-0.2,0) for reflecting'],
            'field_scales': [1., 1.],
            'time_unit': 'second',
            'forward_method': 'dense solve of (q*I-Q_AA)*f=s+boundary_injection',
            'inverse_validation_method': 'independent tridiagonal assembly and SciPy solve_banded',
        },
        'environment': {'python': platform.python_version(), 'numpy': np.__version__,
                        'scipy': scipy.__version__},
        'source_sha256': {name: digest(ROOT / name) for name in source_files},
        'cases': cases,
        'failures': failures,
        'source_omission_witness': omission_witness(),
        'summary': {
            'planned_cases': 12,
            'accepted_cases': len(cases),
            'failed_cases': len(failures),
            'maximum_rate_absolute_error': max(c['rate_max_abs_error'] for c in cases),
            'maximum_rate_relative_error': max(c['rate_max_relative_error'] for c in cases),
            'maximum_banded_forward_error': max(c['independent_banded_forward_scaled_max_abs'] for c in cases),
            'maximum_unseen_source_field_error': max(c['holdout_max_abs_error'] for c in cases),
            'maximum_row_condition_number': max(max(c['row_condition_numbers']) for c in cases),
        },
        'timing_note': 'Single local FP64 run includes forward validation; timings are diagnostics, not training comparisons.',
    }
    path = ROOT / 'known_source_results.json'
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    tracked = source_files + ('KNOWN_SOURCE_COMPILER.md', 'known_source_results.json')
    manifest = {
        'command': 'python qualification/hcsn_boundary_mechanism_20261208/validate_known_source_compiler.py',
        'unit_test_command': 'python -m unittest discover -s qualification/hcsn_boundary_mechanism_20261208 -p test_known_source_compiler.py -v',
        'sha256': {name: digest(ROOT / name) for name in tracked},
    }
    (ROOT / 'known_source_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(report['summary'], sort_keys=True))
    if failures:
        raise SystemExit('fixed-grid failures were retained in known_source_results.json')


if __name__ == '__main__':
    main()
