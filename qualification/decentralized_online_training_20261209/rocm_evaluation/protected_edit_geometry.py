#!/usr/bin/env python3
"""Exact rank certificates and numerical geometry of the fixed HCSN features.

Only the old, already-seen 176-row frozen training matrix is read. This does
not execute models, read any fresh holdout, alter a candidate, or change the
qualification protocol. Modular nonzero minors certify rational lower ranks;
SVD/nullspace/sensitivity results are explicitly numerical diagnostics.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time

os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np

LOCK_SHA = 'a5cbde7c07a95871059aba1d08484fcf4160c8375299d658adc4b55d3cc238ae'
PRIME = 1000000007


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def modular_image(matrix):
    # Every finite IEEE-754 number is an exact rational with a power-of-two
    # denominator. Since PRIME is odd, all denominators are invertible.
    result = np.empty(matrix.shape, dtype=np.int64)
    for i, row in enumerate(matrix):
        for j, value in enumerate(row):
            numerator, denominator = float(value).as_integer_ratio()
            result[i, j] = (numerator % PRIME) * pow(denominator % PRIME, -1, PRIME) % PRIME
    return result


def modular_pivots(matrix):
    a = matrix.copy()
    row_ids = list(range(len(a)))
    rank, columns = 0, []
    for column in range(a.shape[1]):
        options = np.flatnonzero(a[rank:, column])
        if not len(options):
            continue
        pivot = rank + int(options[0])
        if pivot != rank:
            a[[rank, pivot]] = a[[pivot, rank]]
            row_ids[rank], row_ids[pivot] = row_ids[pivot], row_ids[rank]
        a[rank, column:] = a[rank, column:] * pow(int(a[rank, column]), -1, PRIME) % PRIME
        if rank + 1 < len(a):
            # Each product is < PRIME^2 < 2^63; no int64 sum can overflow.
            a[rank + 1:, column:] = (a[rank + 1:, column:] -
                a[rank + 1:, column:column + 1] * a[rank, column:]) % PRIME
        columns.append(column)
        rank += 1
        if rank == min(a.shape):
            break
    return rank, row_ids[:rank], columns


def determinant_mod(matrix):
    a = matrix.copy()
    need(a.shape[0] == a.shape[1], 'Square minor')
    value = 1
    for column in range(len(a)):
        options = np.flatnonzero(a[column:, column])
        if not len(options):
            return 0
        pivot = column + int(options[0])
        if pivot != column:
            a[[column, pivot]] = a[[pivot, column]]
            value = (-value) % PRIME
        diagonal = int(a[column, column])
        value = value * diagonal % PRIME
        inverse = pow(diagonal, -1, PRIME)
        if column + 1 < len(a):
            multipliers = a[column + 1:, column:column + 1] * inverse % PRIME
            a[column + 1:, column:] = (a[column + 1:, column:] - multipliers * a[column, column:]) % PRIME
    return int(value)


def certificate(matrix):
    image = modular_image(matrix)
    rank, rows, columns = modular_pivots(image)
    determinant = determinant_mod(image[np.ix_(rows, columns)])
    need(determinant != 0, 'Nonzero rational-rank witness')
    upper = min(matrix.shape)
    return {'prime': PRIME, 'arithmetic': 'Exact IEEE-754 rational reduction modulo an odd prime',
            'shape': list(matrix.shape), 'rank_lower_bound': rank, 'dimension_upper_bound': upper,
            'exact_rational_rank': rank if rank == upper else None,
            'minor_row_indices': rows, 'minor_column_indices': columns,
            'minor_determinant_mod_prime': determinant,
            'not_a_probabilistic_rank_estimate': True}


def numerical(matrix):
    _, singular, vectors = np.linalg.svd(matrix, full_matrices=True)
    threshold = float(singular[0] * max(matrix.shape) * np.finfo(np.float64).eps)
    rank = int(np.count_nonzero(singular > threshold))
    return {'shape': list(matrix.shape), 'singular_values': singular.tolist(),
            'largest_singular_value': float(singular[0]), 'smallest_listed_singular_value': float(singular[-1]),
            'condition_number': float(singular[0] / singular[-1]),
            'standard_dimension_epsilon_rank': rank, 'standard_threshold': threshold,
            'relative_1e_8_rank': int(np.count_nonzero(singular > singular[0] * 1e-8)),
            'relative_1e_6_rank': int(np.count_nonzero(singular > singular[0] * 1e-6)),
            'outward_rounded_certificate': False}, vectors


def analyze(package):
    began = time.perf_counter()
    package = Path(package).resolve()
    lock_raw = (package / 'EXECUTION_LOCK.json').read_bytes()
    need(hashlib.sha256(lock_raw).hexdigest() == LOCK_SHA, 'Exact old qualification lock')
    lock = json.loads(lock_raw)
    name = lock['roles']['training']
    raw = (package / name).read_bytes()
    rec = lock['files'][name]
    need(len(raw) == rec['bytes'] and hashlib.sha256(raw).hexdigest() == rec['sha256'], 'Original training inputs')
    with np.load(package / name, allow_pickle=False) as a:
        features = np.concatenate([a['native_raw_features'], a['native_calibration_features']])
        standardized = np.concatenate([a['boundary_design'], a['calibration_design']])
        scales = a['feature_scales']
    need(features.shape == standardized.shape == (176, 144) and scales.shape == (144,), 'Fixed shape')
    need(np.isfinite(features).all() and np.isfinite(standardized).all()
         and np.isfinite(scales).all() and np.all(scales > 0), 'Finite positive-scaled old features')
    need(np.array_equal(features / scales, standardized), 'Original standardization relation')
    protected = np.concatenate([features[64:112], features[112:]])
    protected_standard = np.concatenate([standardized[64:112], standardized[112:]])
    certificates = {'all_old_rows_raw': certificate(features), 'protected_raw': certificate(protected)}
    need(certificates['all_old_rows_raw']['exact_rational_rank'] == 144
         and certificates['protected_raw']['exact_rational_rank'] == 112,
         'Actual full-rank witnesses; do not infer exact rank from SVD')
    diagnostics = {}
    for name, matrix in [('all_raw', features), ('protected_raw', protected),
                         ('all_standardized', standardized), ('protected_standardized', protected_standard)]:
        diagnostics[name], vectors = numerical(matrix)
    # The numerical standardized matrix is full row rank here, independently
    # of the exact raw matrix certificate. Null directions concern a real
    # linear readout, not a bit-exact FP32 native deployment claim.
    need(diagnostics['protected_standardized']['standard_dimension_epsilon_rank'] == 112, 'Numerical rank boundary')
    null = vectors[112:].T
    target_map = standardized[:64] @ null
    diagnostics['target_in_protected_nullspace'], _ = numerical(target_map)
    s = diagnostics['target_in_protected_nullspace']
    sensitivity = {
        'remaining_coefficient_directions_per_output_for_exact_zero_protected_raw_shift': 144 - 112,
        'protected_rows': 'Original guard rows 64:112 plus calibration rows 112:176',
        'additional_exact_rank_from_target_rows': 144 - 112,
        'numerical_null_basis_max_protected_residual': float(np.max(np.abs(protected_standard @ null))),
        'numerical_null_basis_orthogonality_max_error': float(np.max(np.abs(null.T @ null - np.eye(32)))),
        'minimum_coefficient_l2_per_unit_target_l2_lower_bound_numerical': 1 / s['largest_singular_value'],
        'weakest_supported_unit_target_l2_coefficient_norm_numerical': 1 / s['smallest_listed_singular_value'],
        'exact_zero_all_112_outputs_is_stronger_than_actual_qualification': True,
        'actual_gate_uses_guard_tolerance_and_calibration_mean_KL': True,
        'not_a_claim_that_only_32_future_examples_can_be_learned': True,
        'not_a_lower_bound_on_new_model_representation_capacity': True,
        'not_a_deployment_condition_number_certificate': True}
    return {'schema': 'hepta-frozen-feature-protected-edit-geometry-v1',
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'input_lock_sha256': LOCK_SHA, 'training_input_sha256': rec['sha256'],
            'certificates': certificates, 'numerical_diagnostics': diagnostics,
            'edit_geometry': sensitivity, 'model_calls': 0, 'native_calls': 0,
            'fresh_semantic_outputs_accessed': False, 'candidates_or_protocol_changed': False,
            'new_independent_training_or_evaluation_samples': 0,
            'elapsed_seconds': time.perf_counter() - began}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.package)
    with args.out.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'exact_ranks': {k: v['exact_rational_rank'] for k, v in result['certificates'].items()},
                      'edit_geometry': result['edit_geometry'], 'elapsed_seconds': result['elapsed_seconds']}, indent=2))


if __name__ == '__main__':
    main()
