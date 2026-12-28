"""Bounded independent KKT and constructed archived-matrix control checks.

Only aggregate errors and hashes leave this runner. The archived matrices stay
private. Constructing a four-state linear model is not a replay of nonlinear
field4 training, and this script never loads a language model or cloud client.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import platform
import time
import unittest

import numpy as np

from observed_riccati import observed_riccati


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def byte_hash(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def compare(actual, expected, atol, rtol):
    if actual.shape != expected.shape or not np.isfinite(actual).all() or not np.isfinite(expected).all():
        raise ArithmeticError("nonfinite or incompatible comparison")
    error = np.abs(actual - expected)
    scaled = error / (atol + rtol * np.abs(expected))
    return {"shape": list(actual.shape), "maximum_absolute_error": float(error.max(initial=0)),
            "maximum_tolerance_fraction": float(scaled.max(initial=0)),
            "passed": bool(np.all(scaled <= 1))}


def kkt_value(fs, ds, cs, es, ts, hs, weights):
    """Solve one global constrained quadratic program for every initial state.

Variables retain all states x[1:n] and all actions. Dynamics are equality
constraints; no local Riccati recursion or field Gram solve is used here.
    """
    n, r, _ = fs.shape
    if n == 0:
        return es[0].T @ es[0], -es[0].T @ ts[0], float(ts[0] @ ts[0] / 2), None, None
    m = ds.shape[2]
    width = n * (r + m)
    hessian, gradient = np.zeros((width, width)), np.zeros(width)
    equality = np.zeros((n*r, width))
    affine, initial_map = cs.reshape(-1).copy(), np.zeros((n*r, r))
    target_constant = hs[0] * float(ts[0] @ ts[0]) / 2
    for k in range(n):
        xnext, action, eq = slice(k*r, (k+1)*r), slice(n*r+k*m, n*r+(k+1)*m), slice(k*r, (k+1)*r)
        weight = hs[k+1] if k+1 < n else 1.
        hessian[xnext, xnext] = weight * es[k+1].T @ es[k+1]
        gradient[xnext] = -weight * es[k+1].T @ ts[k+1]
        hessian[action, action] = hs[k] * weights[k] * np.eye(m)
        target_constant += weight * float(ts[k+1] @ ts[k+1]) / 2
        equality[eq, xnext] = np.eye(r)
        equality[eq, action] = -ds[k]
        if k:
            equality[eq, slice((k-1)*r, k*r)] = -fs[k]
        else:
            initial_map[eq] = fs[k]
    system = np.block([[hessian, equality.T], [equality, np.zeros((n*r, n*r))]])
    rhs = np.vstack((np.column_stack((np.zeros((width, r)), -gradient)),
                     np.column_stack((initial_map, affine))))
    primal = np.linalg.solve(system, rhs)[:width]
    response, offset = primal[:, :r], primal[:, r]
    p = hs[0] * es[0].T @ es[0] + response.T @ hessian @ response
    ell = -hs[0] * es[0].T @ ts[0] + response.T @ (hessian @ offset + gradient)
    constant = target_constant + float(offset @ hessian @ offset) / 2 + float(gradient @ offset)
    first_action = slice(n*r, n*r+m)
    return p, ell, constant, -response[first_action], offset[first_action]


def synthetic_checks(protocol):
    records = []
    atol, rtol = protocol['comparison']['atol'], protocol['comparison']['rtol']
    for item in protocol['synthetic_cases']:
        n, r, m, p = item['n'], item['r'], item['m'], item['p']
        rng = np.random.default_rng(item['seed'])
        fs = .8*np.eye(r)[None] + .1*rng.normal(size=(n, r, r))
        ds, cs = .15*rng.normal(size=(n, r, m)), .1*rng.normal(size=(n, r))
        if item.get('rank_one_action'):
            ds[:, 1:, :] = 0
        es, ts = rng.normal(size=(n+1, p, r)), .3*rng.normal(size=(n+1, p))
        hs, weights = .03+.02*rng.random(n), .3+.3*rng.random(n)
        parts = [np.array_split(d, min(1+k % 3, m), axis=1) for k, d in enumerate(ds)]
        out = observed_riccati(fs, parts, np.zeros_like(fs), hs, weights, es, ts, cs)
        comparisons, independent_values = {}, []
        for k in range(n+1):
            expected = kkt_value(fs[k:], ds[k:], cs[k:], es[k:], ts[k:], hs[k:], weights[k:])
            independent_values.append(expected)
            for name, oracle in zip(('P', 'ell', 'constant', 'K', 'v'), expected):
                if oracle is not None:
                    comparisons[f'{name}_{k}'] = compare(np.asarray(out[name][k]), np.asarray(oracle), atol, rtol)
        record = {'seed': item['seed'], 'dimensions': [n, r, m, p],
                  'tail_kkt_comparisons': comparisons,
                  'passed': all(x['passed'] for x in comparisons.values())}
        if item.get('complete_noise_tree'):
            factors = .02*rng.normal(size=(n, r, r))
            covariance = factors @ factors.transpose(0, 2, 1)
            noisy = observed_riccati(fs, parts, covariance, hs, weights, es, ts, cs)
            initial = rng.normal(size=r)
            def visit(k, state):
                if k == n:
                    return float(np.sum((es[k] @ state-ts[k])**2) / 2)
                u = -noisy['K'][k] @ state + noisy['v'][k]
                stage = hs[k] * (np.sum((es[k] @ state-ts[k])**2) + weights[k]*(u@u)) / 2
                mean = fs[k] @ state + cs[k] + ds[k] @ u
                noises = np.concatenate((np.sqrt(r)*factors[k].T, -np.sqrt(r)*factors[k].T))
                return stage + sum(visit(k+1, mean+noise) for noise in noises) / (2*r)
            exact_tree = visit(0, initial)
            kkt_expected = (initial @ independent_values[0][0] @ initial / 2
                            + independent_values[0][1] @ initial + independent_values[0][2]
                            + sum(np.trace(independent_values[k+1][0] @ covariance[k])/2 for k in range(n)))
            reported = initial @ noisy['P'][0] @ initial / 2 + noisy['ell'][0] @ initial + noisy['constant'][0]
            record['noise_tree'] = {'branches_per_stage': 2*r, 'leaves': (2*r)**n,
                                    'against_tree': compare(np.asarray(reported), np.asarray(exact_tree), atol, rtol),
                                    'against_tail_kkt_covariance_sum': compare(np.asarray(reported), np.asarray(kkt_expected), atol, rtol)}
            record['passed'] &= all(x['passed'] for x in [record['noise_tree']['against_tree'], record['noise_tree']['against_tail_kkt_covariance_sum']])
        records.append(record)
    return records


def reconstruct_inputs(document):
    decoded, checked = {}, 0
    for name, dataset in document['datasets'].items():
        decoded[name] = {}
        for part in ('reference', 'policy'):
            arrays = {}
            for key, item in dataset[part]['arrays'].items():
                value = np.asarray(item['values'], dtype=item['dtype'])
                if list(value.shape) != item['shape'] or byte_hash(value) != item['c_order_bytes_sha256']:
                    raise ArithmeticError('original array bytes did not round trip')
                arrays[key] = value
                checked += 1
            decoded[name][part] = arrays
    return decoded, checked


def constructed_archive_checks(protocol, document, original, momentum):
    decoded, verified_arrays = reconstruct_inputs(document)
    n, h, lam, rho = original['horizon'], original['step'], original['effort_weight'], original['momentum']
    target = np.asarray(original['target'])
    e = np.c_[np.eye(2), np.zeros((2, 2))]
    records = []
    for name in protocol['datasets']:
        ref = decoded[name]['reference']
        f2, j, q2 = ref['F'], ref['J'], ref['Q']
        if f2.shape != (n, 2, 2) or j.shape != (n+1, 2, 116) or q2.shape != (n, 2, 2):
            raise ArithmeticError('archived dimensions differ from frozen protocol')
        fs = np.array([momentum.augment(f2[k], j[k], j[k+1], rho) for k in range(n)])
        ds = np.array([np.vstack((h*j[k+1], np.zeros((2, 116)))) for k in range(n)])
        qs = np.array([np.block([[q, q], [q, q]]) for q in q2])
        es = np.repeat(e[None], n+1, axis=0)
        for scenario in protocol['target_scenarios']:
            delta = np.asarray(scenario['terminal_delta'])
            targets = target[None] + np.arange(n+1)[:, None]/n*delta[None]
            oracle = momentum.riccati(fs, ds, qs, h, lam, targets, observed=e)
            for owners in protocol['owner_counts']:
                out = observed_riccati(fs, [np.array_split(d, owners, axis=1) for d in ds],
                                      qs, h, lam, es, targets)
                components = {key: compare(out[key], oracle[key], **protocol['comparison'])
                              for key in ('P', 'ell', 'constant', 'K', 'v')}
                records.append({'dataset': name, 'target_scenario': scenario['name'], 'owners': owners,
                    'state_dimension': 4, 'action_dimension': 116, 'horizon': n,
                    'constructed_array_sha256': {key: byte_hash(value) for key, value in
                        [('F4', fs), ('D4', ds), ('Q4', qs), ('E', es), ('targets', targets)]},
                    'components': components,
                    'maximum_relative_gradient': max(max(x['relative_gradient_per_rhs']) for x in out['diagnostics']),
                    'maximum_relative_action_error_bound': max(max(x['relative_action_error_bound_per_rhs']) for x in out['diagnostics']),
                    'maximum_reduced_dimension': max(x['retained_rank'] for x in out['diagnostics']),
                    'all_original_action_checks_accepted': all(x['accepted'] for x in out['diagnostics']),
                    'passed': all(x['passed'] for x in components.values())})
    return records, verified_arrays


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('protocol', 'arrays', 'original-protocol', 'momentum-core', 'output'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    protocol = json.loads(Path(args.protocol).read_text())
    root = Path(__file__).resolve().parent
    paths = {'runner': Path(__file__), 'adapter': root/'observed_riccati.py',
             'tests': root/'test_observed_riccati.py', 'immutable_field_solver': root/'field_spd.py',
             'momentum_core': Path(args.momentum_core), 'arrays': Path(args.arrays),
             'original_protocol': Path(args.original_protocol)}
    for role, path in paths.items():
        if file_hash(path) != protocol['expected_sha256'][role]:
            raise ArithmeticError('source or input hash changed: '+role)
    started = time.perf_counter()
    result = {'schema': 'hepta.observed-riccati-independent-review.v1',
              'protocol_sha256': file_hash(args.protocol), 'source_sha256': protocol['expected_sha256'],
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'environment': {'python': platform.python_version(), 'numpy': np.__version__,
                              'system': platform.system(), 'machine': platform.machine()},
              'scope': protocol['scope'], 'passed': False}
    spec = importlib.util.spec_from_file_location('frozen_momentum_core', args.momentum_core)
    momentum = importlib.util.module_from_spec(spec); spec.loader.exec_module(momentum)
    log = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(root), pattern='test_observed_riccati.py')
    checked = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    result['unit_tests'] = {'tests': checked.testsRun, 'failures': len(checked.failures),
                            'errors': len(checked.errors), 'log': log.getvalue()}
    try:
        result['synthetic_kkt'] = synthetic_checks(protocol)
        document, original = json.loads(Path(args.arrays).read_text()), json.loads(Path(args.original_protocol).read_text())
        result['source_repository'], result['source_commit'] = document['source_repository'], document['source_commit']
        result['constructed_archive'], result['verified_input_arrays'] = constructed_archive_checks(protocol, document, original, momentum)
        result['passed'] = (checked.wasSuccessful() and all(x['passed'] for x in result['synthetic_kkt'])
                            and all(x['passed'] for x in result['constructed_archive']))
    except Exception as exc:
        result['failure'] = {'type': type(exc).__name__, 'message': str(exc)[:240]}
    result['elapsed_seconds'] = time.perf_counter()-started
    result['source_and_input_hashes_unchanged'] = all(file_hash(path) == protocol['expected_sha256'][role] for role, path in paths.items())
    result['passed'] &= result['source_and_input_hashes_unchanged']
    with Path(args.output).open('x') as target:
        json.dump(result, target, indent=2, allow_nan=False); target.write('\n')
    print(json.dumps({'passed': result['passed'], 'unit_tests': checked.testsRun,
                      'synthetic_cases': len(result.get('synthetic_kkt', [])),
                      'constructed_archive_comparisons': len(result.get('constructed_archive', [])),
                      'elapsed_seconds': result['elapsed_seconds'], 'failure': result.get('failure')}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
