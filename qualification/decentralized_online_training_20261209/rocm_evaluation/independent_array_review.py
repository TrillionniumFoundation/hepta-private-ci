#!/usr/bin/env python3
"""Recompute collected qualification arrays without importing the producer.

This reader makes no model, native, optimizer or network calls. It verifies the
raw parent chunk identities, reconstructs the ten groups, then evaluates the
four frozen shifts with 100-digit Decimal log/exp arithmetic. This is an
independent numerical check, not an outward-rounded mathematical certificate
or authentication of the evidence issuer. It never authorizes new execution.
"""
import argparse
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import time

import numpy as np


LOCK_SHA = 'a5cbde7c07a95871059aba1d08484fcf4160c8375299d658adc4b55d3cc238ae'
ARMS = ('pure_KL', 'minnorm_numeric', 'minnorm_95_pureKL_05', 'margin_preservation')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_json(path):
    def pairs(items):
        result = {}
        for name, value in items:
            need(name not in result, 'Duplicate JSON field')
            result[name] = value
        return result

    def invalid(value):
        raise ValueError('Nonfinite JSON value: ' + value)

    return json.loads(Path(path).read_bytes(), object_pairs_hook=pairs, parse_constant=invalid)


def pin(path, record):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), 'Regular file required')
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    need(len(data) == record['bytes'] and digest == record['sha256'], 'Evidence identity: ' + str(path))
    return digest


def relative(root, value):
    p = Path(value)
    need(type(value) is str and value and not p.is_absolute() and '..' not in p.parts
         and str(p) == value and '\\' not in value, 'Canonical relative path')
    path = root / p
    need(path.resolve().is_relative_to(root.resolve()), 'Path contained in evidence root')
    return path


def load_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        result = {name: archive[name].copy() for name in archive.files}
    need(all(v.dtype.kind in 'fiu' and np.isfinite(v).all() for v in result.values()),
         'Finite numeric arrays only')
    return result


def d(value):
    return Decimal.from_float(float(value))


def decimal_lse(values):
    high = max(values)
    return high + sum(((value - high).exp() for value in values), Decimal(0)).ln()


def decimal_kl(groups, shift):
    # Compute a direct normalizer difference after removing an exact common
    # gauge. No Taylor expansion, clipping, or producer metric code is used.
    values = [d(v) for v in groups]
    delta = [d(v) - d(shift[-1]) for v in shift]
    logz = decimal_lse(values)
    p = [(v - logz).exp() for v in values]
    return decimal_lse([v + s for v, s in zip(values, delta)]) - logz - sum(
        (probability * s for probability, s in zip(p, delta)), Decimal(0))


def metrics(groups, shifts, target_indices):
    with localcontext() as context:
        context.prec = 100
        odds = []
        for i, target in enumerate(target_indices):
            row = [d(v) + d(s) for v, s in zip(groups[i], shifts[i])]
            odds.append(row[target] - decimal_lse(row[:target] + row[target + 1:]))
        kl = [decimal_kl(g, s) for g, s in zip(groups[112:], shifts[112:])]
        mean_kl = sum(kl, Decimal(0)) / Decimal(len(kl))
        minimum = min(odds)
        guard = max(abs(d(v)) for v in shifts[64:112].flat)
        need(min(kl) > Decimal('-1e-80'), 'KL negative beyond Decimal rounding floor')
        gates = {'target_gate': minimum >= Decimal('2'),
                 'calibration_gate': mean_kl <= Decimal('0.001'),
                 'guard_gate': guard <= Decimal('0.000001')}
        return {'minimum_target_logodds': str(minimum), 'calibration_mean_kl': str(mean_kl),
                'calibration_min_kl': str(min(kl)), 'calibration_max_kl': str(max(kl)),
                'maximum_guard_shift': str(guard), 'target_logodds': [str(x) for x in odds],
                'calibration_kl': [str(x) for x in kl], **gates,
                'all_three_gates': all(gates.values())}


def close(actual, expected, absolute, relative_tolerance=0):
    return abs(actual - expected) <= absolute + relative_tolerance * abs(expected)


def review(evidence, package, inventory_path, expected_manifest_sha256):
    began = time.perf_counter()
    evidence, package = Path(evidence).resolve(), Path(package).resolve()
    lock_path = package / 'EXECUTION_LOCK.json'
    need(hashlib.sha256(lock_path.read_bytes()).hexdigest() == LOCK_SHA, 'Original qualified source lock')
    lock = read_json(lock_path)
    contexts_path = relative(package, lock['roles']['contexts'])
    training_path = relative(package, lock['roles']['training'])
    pin(contexts_path, lock['files'][lock['roles']['contexts']])
    pin(training_path, lock['files'][lock['roles']['training']])
    contexts = read_json(contexts_path)
    training = load_arrays(training_path)
    singleton_ids = training['singleton_ids'].astype(np.int64)
    need(singleton_ids.shape == (9,) and len(set(singleton_ids)) == 9, 'Nine distinct singleton groups')
    need(np.all(singleton_ids >= 0) and np.all(singleton_ids < 50304), 'Singleton vocabulary bounds')
    id_to_group = {int(token): i for i, token in enumerate(singleton_ids)}
    targets = [id_to_group[int(token)] for token in contexts['target_token_ids']]
    need(len(targets) == 64 and len(contexts['contexts']) == 176, 'Original context extent')

    inventory_path = Path(inventory_path).resolve()
    inventory_raw = inventory_path.read_bytes()
    need(len(expected_manifest_sha256) == 64
         and hashlib.sha256(inventory_raw).hexdigest() == expected_manifest_sha256,
         'Externally pinned complete evidence inventory')
    inventory = read_json(inventory_path)
    files = {r['path']: r for r in inventory['files']}
    need(len(files) == len(inventory['files']), 'Unique evidence inventory')
    # Files below are direct scientific output files, already extracted by the
    # complete archive reader. Their exact identities are checked again here.
    for name in ('PORTABILITY_RESULT.json', 'PARENT_OUTPUT_MANIFEST.json', 'TRAINING_PORTABILITY_ARRAYS.npz'):
        pin(relative(evidence, name), files[name])
    report = read_json(evidence / 'PORTABILITY_RESULT.json')
    parent = read_json(evidence / 'PARENT_OUTPUT_MANIFEST.json')
    arrays = load_arrays(evidence / 'TRAINING_PORTABILITY_ARRAYS.npz')
    need(parent['contexts'] == contexts['contexts'] and parent['parent_forward_completions'] == 176,
         'Exact original parent contexts')
    need(arrays['new_groups'].shape == (176, 10) and arrays['new_shifts'].shape == (176, 4, 10)
         and arrays['new_hidden'].shape == (176, 512), 'Original recorded dimensions')

    groups = np.empty((176, 10), dtype=np.float64)
    hidden = np.empty((176, 512), dtype=np.float32)
    other = np.ones(50304, dtype=bool)
    other[singleton_ids] = False
    seen = []
    verified_chunks = []
    for record in parent['chunks']:
        path = relative(evidence, record['path'])
        pin(path, record)
        pin(path, files[record['path']])
        chunk = load_arrays(path)
        indices = chunk['row_indices'].tolist()
        need(indices == record['rows'] and 1 <= len(indices) <= 32, 'Parent chunk row inventory')
        need(chunk['logits'].dtype == np.dtype('float32') and chunk['logits'].shape == (len(indices), 50304),
             'Exact original FP32 logits')
        need(chunk['hidden'].dtype == np.dtype('float32') and chunk['hidden'].shape == (len(indices), 512),
             'Exact original FP32 hidden vectors')
        for offset, row in enumerate(indices):
            need(type(row) is int and 0 <= row < 176 and row not in seen, 'Each original context once')
            values = chunk['logits'][offset].astype(np.float64)
            rest = values[other]
            maximum = float(np.max(rest))
            groups[row, :9] = values[singleton_ids]
            groups[row, 9] = maximum + np.log(np.sum(np.exp(rest - maximum), dtype=np.float64))
            hidden[row] = chunk['hidden'][offset]
            seen.append(row)
        verified_chunks.append({'path': record['path'], 'sha256': record['sha256'], 'rows': indices})
    need(sorted(seen) == list(range(176)), 'All 176 original contexts exactly once')
    group_error = float(np.max(np.abs(groups - arrays['new_groups'])))
    need(group_error <= 2e-12, 'Independently grouped full vocabulary disagrees')
    need(arrays['new_hidden'].dtype == np.dtype('float32')
         and hidden.tobytes(order='C') == arrays['new_hidden'].tobytes(order='C'),
         'Actual raw parent hidden vector dtype/bytes disagree')
    all_metrics, discrepancies = {}, []
    for a, arm in enumerate(ARMS):
        # Use independently reconstructed groups from raw full logits.
        computed = metrics(groups, arrays['new_shifts'][:, a], targets)
        saved = report['rocm_training_candidate_metrics'][arm]
        for name in ('minimum_target_logodds', 'calibration_mean_kl', 'calibration_min_kl',
                     'calibration_max_kl', 'maximum_guard_shift'):
            if not close(float(computed[name]), float(saved[name]), 3e-12, 1e-10):
                discrepancies.append({'arm': arm, 'metric': name, 'computed': computed[name], 'saved': saved[name]})
        need(len(saved['target_logodds']) == 64, 'Full target log-odds vector')
        need(all(close(float(x), float(y), 3e-12, 1e-10)
                 for x, y in zip(computed['target_logodds'], saved['target_logodds'])), 'All target log-odds match')
        for name in ('target_gate', 'calibration_gate', 'guard_gate'):
            need(type(saved[name]) is bool and saved[name] == computed[name], 'Independent gate contradicts report')
        all_metrics[arm] = computed
    need(not discrepancies, 'Independent metrics contradict report: ' + json.dumps(discrepancies))
    return {'schema': 'hepta-rocm-176-independent-array-and-decimal-review-v1',
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'qualified_input_lock_sha256': LOCK_SHA, 'raw_parent_chunks': verified_chunks,
            'complete_evidence_manifest_sha256': expected_manifest_sha256,
            'raw_parent_contexts': 176, 'raw_parent_logit_values': 176 * 50304,
            'raw_parent_hidden_bit_identical_to_collected_arrays': True,
            'independent_group_max_abs_difference': group_error,
            'decimal_precision': 100, 'native_shift_arrays_independently_reexecuted': False,
            'source_metric_code_imported': False, 'outward_rounded_certificate': False,
            'issuer_authenticated': False, 'model_calls': 0, 'native_calls': 0,
            'fresh_holdout_outputs_opened': False, 'semantic_execution_authorized': False,
            'metrics': all_metrics, 'all_reported_gates_independently_confirmed': True,
            'required_three_arms_pass': all(v['all_three_gates'] for a, v in all_metrics.items() if a != 'minnorm_numeric'),
            'all_four_candidates_retained': True, 'elapsed_seconds': time.perf_counter() - began}


def self_check():
    # Closed-form controls specifically cover tiny KL cancellation and common
    # gauge invariance; they make no scientific qualification claim.
    with localcontext() as context:
        context.prec = 100
        for value in (1e-14, 1e-6, 0.01, 1.0):
            x = d(value)
            expected = ((x.exp() + (-x).exp()) / 2).ln()
            actual = decimal_kl([0, 0], [value, -value])
            need(abs(actual - expected) < Decimal('1e-90'), 'Symmetric two-group KL identity')
        first = decimal_kl([0, 0], [1.0, -1.0])
        shifted = decimal_kl([0, 0], [1001.0, 999.0])
        need(first == shifted, 'Exactly representable common gauge invariance')
    return {'analytic_controls_passed': True, 'model_calls': 0, 'native_calls': 0,
            'real_evidence_checked': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--package', type=Path)
    parser.add_argument('--inventory', type=Path)
    parser.add_argument('--expected-manifest-sha256')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--self-check', action='store_true')
    args = parser.parse_args()
    if args.self_check:
        result = self_check()
    else:
        need(args.evidence is not None and args.package is not None and args.out is not None
             and args.inventory is not None and args.expected_manifest_sha256 is not None,
             'Exact collected evidence, frozen package, pinned inventory and create-only output required')
        result = review(args.evidence, args.package, args.inventory, args.expected_manifest_sha256)
    raw = json.dumps(result, indent=2, allow_nan=False) + '\n'
    if args.out:
        with args.out.open('x') as stream:
            stream.write(raw)
    print(json.dumps({k: v for k, v in result.items() if k not in ('metrics', 'raw_parent_chunks')}, indent=2))


if __name__ == '__main__':
    main()
