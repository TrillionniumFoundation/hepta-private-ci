"""Read-only audit of saved Q24 solver outputs using exact rational arithmetic.

Floating values only select a possible active set. Every proof condition is then
checked with Fraction, independently of SciPy or the production proposal code.
This script neither invokes an optimizer nor calls the native Cell runtime.
"""

from copy import deepcopy
from datetime import datetime, timezone
from fractions import Fraction as F
from itertools import combinations
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

ROOT = Path('/workspace/scratch/4379076ac21a')
OUT = ROOT / 'delivery_release/action_edit_review'
PAIR = ROOT / 'feedback_action_paired_solvers_v1'
SOURCE = ROOT / 'hepta_action_edit_work/qualification/decentralized-cell-learning-20261209-4379/action_edit'
Q = 1 << 24
BOUND = 8 * Q


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rat(x):
    return F.from_float(float(x))


def encode(x):
    if isinstance(x, F):
        return {'numerator': str(x.numerator), 'denominator': str(x.denominator),
                'float_for_display_only': float(x)}
    if isinstance(x, dict):
        return {str(k): encode(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [encode(v) for v in x]
    return x


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def nearest_even(x):
    q, r = divmod(x.numerator, x.denominator)
    return q + int(2 * r > x.denominator or (2 * r == x.denominator and q % 2 != 0))


def trunc0(n, d):
    return (abs(n) // d) * (-1 if n < 0 else 1)


def forward(head, features):
    """Independent checked accumulation; no import from either solver implementation."""
    width, actions = head['input_width'], head['action_width']
    assert len(features) == width
    assert all(type(v) is int and -BOUND <= v <= BOUND for v in features)
    assert len(head['weights_q24']) == (actions + 2) * width
    assert len(head['bias_q24']) == actions + 2
    assert all(type(v) is int and -BOUND <= v <= BOUND
               for v in head['weights_q24'] + head['bias_q24'])
    accs, scores = [], []
    for row in range(actions + 2):
        acc = head['bias_q24'][row] * Q
        for k, feature in enumerate(features):
            product = head['weights_q24'][row * width + k] * feature
            assert -(1 << 127) <= product < (1 << 127)
            acc += product
            assert -(1 << 127) <= acc < (1 << 127)
        score = trunc0(acc, Q)
        assert -BOUND <= score <= BOUND
        accs.append(acc)
        scores.append(score)
    assert scores[-1] >= 0
    winners = [i for i in range(actions) if scores[i] == max(scores[:actions])]
    abstain = scores[-1] > head['abstain_threshold_q24']
    return {'accumulators': accs, 'action_logits_q24': scores[:actions],
            'value_q24': scores[actions], 'uncertainty_q24': scores[actions+1],
            'abstain': abstain, 'unique_action': winners[0] if len(winners) == 1 and not abstain else None}


def build_exact(request):
    """Re-derive both the sufficient real problem and a necessary native relaxation."""
    head = request['parent']
    width, actions = head['input_width'], head['action_width']
    indices = [width if item['kind'] == 'bias' else item['index'] for item in request['plan']['mask']]
    assert indices == sorted(set(indices))
    count = len(indices)
    n = actions * count + 1
    rows = [('guard', x) for x in request['guards']] + [('target', x) for x in request['targets']]
    parent = {r['request_id']: forward(head, r['features_q24']) for _, r in rows}
    a, b, necessary_b, labels = [], [], [], []

    def add(coef, rhs, necessary, label):
        a.append(coef)
        b.append(rhs)
        necessary_b.append(necessary)
        labels.append(label)

    bounds = []
    for action in range(actions):
        for index in indices:
            old = head['bias_q24'][action] if index == width else head['weights_q24'][action * width + index]
            bounds.append((F(-8) - F(old, Q), F(8) - F(old, Q)))
    bounds.append((F(0), F(16)))
    for role, row in rows:
        before = parent[row['request_id']]
        assert not before['abstain']
        target = before['unique_action'] if role == 'guard' else row['action_index']
        assert target is not None
        margin = 1 if role == 'guard' else row['minimum_margin_q24']
        phi = [F(1) if i == width else F(row['features_q24'][i], Q) for i in indices]
        rounding = sum(map(abs, phi), F(0)) / (2 * Q)
        offsets = [F(v, Q * Q) for v in before['accumulators'][:actions]]
        for other in range(actions):
            if other == target:
                continue
            coef = [F(0)] * n
            coef[target * count:(target + 1) * count] = [-p for p in phi]
            coef[other * count:(other + 1) * count] = phi
            required = F(margin + 2, Q) + 2 * rounding
            # For integer accumulators U,V, trunc0(U/Q)-trunc0(V/Q)>=m
            # implies U-V >= (m-1)*Q+1. This necessary condition is weaker
            # than the quantization-safe sufficient margin, never stronger.
            necessary_gap = F((margin - 1) * Q + 1, Q * Q)
            add(coef, offsets[target] - offsets[other] - required,
                offsets[target] - offsets[other] - necessary_gap,
                {'kind': 'winner_margin', 'role': role, 'request_id': row['request_id'],
                 'target': target, 'other': other, 'margin_q24': margin})
        for action in range(actions):
            coef = [F(0)] * n
            coef[action * count:(action + 1) * count] = phi
            limit = 8 - rounding - F(1, Q)
            # Exact integer preimage of the legal native score range [-8Q,8Q].
            native_limit = F((BOUND + 1) * Q - 1, Q * Q)
            add(coef, limit - offsets[action], native_limit - offsets[action],
                {'kind': 'score_upper', 'role': role, 'request_id': row['request_id'], 'action': action})
            add([-c for c in coef], limit + offsets[action], native_limit + offsets[action],
                {'kind': 'score_lower', 'role': role, 'request_id': row['request_id'], 'action': action})
            if role == 'guard':
                tolerance = row['maximum_logit_change_q24']
                budget = F(tolerance, Q) - rounding - F(2, Q)
                assert budget >= 0
                parent_score = before['action_logits_q24'][action]
                lo = max(-BOUND, parent_score - tolerance)
                hi = min(BOUND, parent_score + tolerance)
                # Exact preimage of an inclusive integer score interval under trunc0.
                acc_lo = lo * Q if lo > 0 else (lo - 1) * Q + 1
                acc_hi = hi * Q if hi < 0 else (hi + 1) * Q - 1
                add(coef, budget, F(acc_hi, Q * Q) - offsets[action],
                    {'kind': 'guard_drift_upper', 'role': role, 'request_id': row['request_id'], 'action': action})
                add([-c for c in coef], budget, offsets[action] - F(acc_lo, Q * Q),
                    {'kind': 'guard_drift_lower', 'role': role, 'request_id': row['request_id'], 'action': action})
    epigraph_start = len(a)
    for k in range(n - 1):
        coef = [F(0)] * n
        coef[k], coef[-1] = F(1), F(-1)
        add(coef, F(0), F(0), {'kind': 'epigraph_positive', 'parameter_index': k})
        coef = [F(0)] * n
        coef[k], coef[-1] = F(-1), F(-1)
        add(coef, F(0), F(0), {'kind': 'epigraph_negative', 'parameter_index': k})
    c = [F(0)] * n
    c[-1] = F(1)
    assert all(relaxed >= strict for strict, relaxed in zip(b, necessary_b))
    return dict(a=a, b=b, necessary_b=necessary_b, bounds=bounds, c=c,
                labels=labels, parent=parent, rows=rows, count=count, actions=actions,
                indices=indices, epigraph_start=epigraph_start)


def solve_square(a, b):
    n = len(b)
    assert all(len(row) == n for row in a)
    aug = [list(row) + [rhs] for row, rhs in zip(a, b)]
    for col in range(n):
        pivot = next((i for i in range(col, n) if aug[i][col]), None)
        if pivot is None:
            return None
        aug[col], aug[pivot] = aug[pivot], aug[col]
        scale = aug[col][col]
        aug[col] = [v / scale for v in aug[col]]
        for row in range(n):
            if row != col and aug[row][col]:
                scale = aug[row][col]
                aug[row] = [u - scale * v for u, v in zip(aug[row], aug[col])]
    return [row[-1] for row in aug]


def feasible(problem, x, rhs):
    slack = [v - dot(row, x) for row, v in zip(problem['a'], rhs)]
    bound_slack = [min(v - lo, hi - v) for v, (lo, hi) in zip(x, problem['bounds'])]
    return min(slack) >= 0 and min(bound_slack) >= 0, slack, bound_slack


def primal_dual_witness(problem, raw_x):
    a, b, c, bounds = (problem[k] for k in ('a', 'b', 'c', 'bounds'))
    n = len(c)
    # Only candidate selection uses floating point. Proof is independent of these cutoffs.
    saturated = {j: (1 if raw_x[j] >= 0 else -1) for j in range(n - 1)
                 if abs(abs(raw_x[j]) - raw_x[-1]) <= 1e-10}
    free = [j for j in range(n - 1) if j not in saturated]
    reduced = [[row[j] for j in free] + [row[-1] + sum(row[j] * s for j, s in saturated.items())]
               for row in a]
    candidate_rows = [i for i in range(problem['epigraph_start'])
                      if abs(float(dot(a[i], [rat(x) for x in raw_x]) - b[i])) <= 1e-9]
    assert len(free) <= 6 and len(candidate_rows) <= 24
    for active in combinations(candidate_rows, len(free) + 1):
        reduced_a = [reduced[i] for i in active]
        primal_reduced = solve_square(reduced_a, [b[i] for i in active])
        if primal_reduced is None:
            continue
        x = [F(0)] * n
        for k, j in enumerate(free):
            x[j] = primal_reduced[k]
        x[-1] = primal_reduced[-1]
        for j, sign in saturated.items():
            x[j] = sign * x[-1]
        ok, slack, bound_slack = feasible(problem, x, b)
        if not ok:
            continue
        reduced_cost = [F(0)] * len(free) + [F(-1)]
        y_active = solve_square(list(map(list, zip(*reduced_a))), reduced_cost)
        if y_active is None or min(y_active) < 0:
            continue
        y = [F(0)] * len(a)
        for i, value in zip(active, y_active):
            y[i] = value
        for j, sign in saturated.items():
            value = -sign * sum(y[i] * a[i][j] for i in active)
            i = problem['epigraph_start'] + 2 * j + (0 if sign > 0 else 1)
            y[i] = value
        if min(y) < 0:
            continue
        stationarity = [c[j] + sum(y[i] * a[i][j] for i in range(len(a))) for j in range(n)]
        if any(stationarity):
            continue
        primal_objective, dual_objective = dot(c, x), -dot(b, y)
        assert primal_objective == dual_objective
        assert all(v * s == 0 for v, s in zip(y, slack))
        relaxed_reduced = solve_square(reduced_a, [problem['necessary_b'][i] for i in active])
        relaxed_x = [F(0)] * n
        for k, j in enumerate(free):
            relaxed_x[j] = relaxed_reduced[k]
        relaxed_x[-1] = relaxed_reduced[-1]
        for j, sign in saturated.items():
            relaxed_x[j] = sign * relaxed_x[-1]
        relaxed_ok, relaxed_slack, relaxed_bound_slack = feasible(problem, relaxed_x, problem['necessary_b'])
        lower_native = -dot(problem['necessary_b'], y)
        if relaxed_ok:
            assert lower_native == dot(c, relaxed_x)
        return {'proof_method': 'Exact Fraction primal feasibility, nonnegative dual, exact stationarity, equal objectives.',
                'floating_point_used_only_for_active_set_candidates': True,
                'active_non_epigraph_rows': list(active), 'active_row_meanings': [problem['labels'][i] for i in active],
                'free_parameter_indices': free, 'saturated_parameter_count': len(saturated),
                'primal': x, 'dual_nonzero': [{'row': i, 'multiplier': v} for i, v in enumerate(y) if v],
                'objective_exact': primal_objective, 'minimum_primal_slack': min(slack),
                'minimum_bound_slack': min(bound_slack), 'stationarity_exactly_zero': True,
                'duality_gap_exactly_zero': True,
                'necessary_relaxation': {'lower_bound_exact': lower_native,
                    'same_dual_applies': True, 'same_basis_primal_is_feasible': relaxed_ok,
                    'relaxation_optimum_proved': relaxed_ok,
                    'primal': relaxed_x if relaxed_ok else None,
                    'minimum_primal_slack': min(relaxed_slack),
                    'minimum_bound_slack': min(relaxed_bound_slack),
                    'minimum_native_integer_linf_q24': -((-lower_native * Q).numerator // (-lower_native * Q).denominator)}}
    raise AssertionError('No exact primal/dual witness found from the saved floating active set')


def assess_trial(problem, request, trial):
    x = [rat(v) for v in trial['raw_solution']]
    a, b, bounds, c = (problem[k] for k in ('a', 'b', 'bounds', 'c'))
    residuals = [dot(row, x) - rhs for row, rhs in zip(a, b)]
    max_violation = max(F(0), *residuals)
    box_violation = max([F(0)] + [lo - v for v, (lo, hi) in zip(x, bounds)]
                        + [v - hi for v, (lo, hi) in zip(x, bounds)])
    count, actions = problem['count'], problem['actions']
    updates = [[nearest_even(x[act * count + k] * Q) for k in range(count)] for act in range(actions)]
    assert updates == trial['updates_q24']
    candidate = deepcopy(request['parent'])
    width = candidate['input_width']
    for act in range(actions):
        for k, index in enumerate(problem['indices']):
            if index == width:
                candidate['bias_q24'][act] += updates[act][k]
            else:
                candidate['weights_q24'][act * width + index] += updates[act][k]
    assert candidate['bias_q24'][actions:] == request['parent']['bias_q24'][actions:]
    assert candidate['weights_q24'][actions * width:] == request['parent']['weights_q24'][actions * width:]
    assert candidate['abstain_threshold_q24'] == request['parent']['abstain_threshold_q24']
    observations = []
    stored = {r['request_id']: r for r in trial['integer_assessment']['readouts']}
    for role, row in problem['rows']:
        before = problem['parent'][row['request_id']]
        after = forward(candidate, row['features_q24'])
        unchanged = all(before[k] == after[k] for k in ('value_q24', 'uncertainty_q24', 'abstain'))
        drift = max(abs(u - v) for u, v in zip(after['action_logits_q24'], before['action_logits_q24']))
        target = before['unique_action'] if role == 'guard' else row['action_index']
        gap = min(after['action_logits_q24'][target] - after['action_logits_q24'][j]
                  for j in range(actions) if j != target)
        accepted = unchanged and not after['abstain'] and after['unique_action'] == target
        accepted &= drift <= row['maximum_logit_change_q24'] if role == 'guard' else gap >= row['minimum_margin_q24']
        recorded = stored[row['request_id']]
        assert after['action_logits_q24'] == recorded['action_logits_q24']
        assert after['unique_action'] == recorded['action']
        if role == 'guard':
            assert drift == recorded['maximum_logit_change_q24']
        else:
            assert gap == recorded['target_gap_q24']
        assert accepted
        observations.append({'request_id': row['request_id'], 'role': role,
                             'action_logits_q24': after['action_logits_q24'],
                             'unique_action': after['unique_action'], 'gap_q24': gap,
                             'maximum_logit_change_q24': drift,
                             'value_q24': after['value_q24'], 'uncertainty_q24': after['uncertainty_q24'],
                             'abstain': after['abstain'], 'auxiliary_numerics_unchanged': unchanged,
                             'passed': accepted})
    max_delta = max(abs(v) for row in updates for v in row)
    assert max_delta == trial['integer_assessment']['maximum_integer_delta']
    objective = dot(c, x)
    assert objective == rat(trial['raw_objective'])
    assert max_violation <= F(1, 100_000_000) and box_violation <= F(1, 100_000_000)
    return {'method': trial['method'], 'pair': trial['pair'], 'position': trial['position'],
            'exact_binary64_objective': objective, 'exact_primal_max_violation': max_violation,
            'exact_bounds_max_violation': box_violation, 'stored_float_primal_max_violation': trial['raw_primal_max_violation'],
            'quantization_matches_all_64_deltas': True, 'quantized_linf_q24': max_delta,
            'quantized_linf_real': F(max_delta, Q), 'all_16_reference_rows_passed': True,
            'readouts': observations}


def main():
    inputs = [ROOT / 'feedback_action_proposal_v1/REQUEST.json',
              ROOT / 'feedback_action_proposal_v1/PROPOSAL_RESULT.json',
              ROOT / 'feedback_action_gradient_v1/RESULT.json',
              ROOT / 'feedback_action_gradient_v1/PROTOCOL.json']
    inputs += [PAIR / n for n in ('PROTOCOL.json', 'RESULT.json', 'PROBLEM.npz',
                                  'RUN_00.json', 'RUN_01.json', 'RUN_02.json', 'RUN_03.json',
                                  'HIGHS_REQUEST.json', 'SLSQP_REQUEST.json')]
    inputs += [SOURCE / n for n in ('q24_policy_lp.py', 'gradient_feedback_baseline.py',
                                    'paired_solver_comparison.py', 'frozen_sources/q24_policy_lp_v1.py')]
    freeze = OUT / 'frozen_inputs'
    freeze.mkdir(exist_ok=False)
    manifest = []
    for i, source in enumerate(inputs):
        target = freeze / ('%02d_' % i + source.name)
        shutil.copyfile(source, target)
        manifest.append({'original_path': str(source), 'snapshot_path': str(target),
                         'bytes': target.stat().st_size, 'sha256': sha(target)})
    def read(i):
        return json.loads(Path(manifest[i]['snapshot_path']).read_text())
    request, protocol, saved_result = read(0), read(4), read(5)
    assert sha(Path(manifest[0]['snapshot_path'])) == protocol['request_sha256']
    assert sha(Path(manifest[6]['snapshot_path'])) == protocol['problem_npz_sha256']
    assert sha(Path(manifest[4]['snapshot_path'])) == saved_result['protocol_sha256']
    for item in manifest[13:]:
        assert item['sha256'] == protocol['source_sha256'][Path(item['original_path']).name]
    problem = build_exact(request)
    with np.load(manifest[6]['snapshot_path'], allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    expected = {'a_ub': problem['a'], 'b_ub': problem['b'], 'bounds': problem['bounds'], 'objective': problem['c']}
    identity = {}
    for key, rational_values in expected.items():
        array = arrays[key]
        assert hashlib.sha256(np.asarray(array, dtype='<f8').tobytes(order='C')).hexdigest() == protocol['matrix_bytes_sha256'][key]
        exact = np.asarray(rational_values, dtype=object)
        assert exact.shape == array.shape
        mismatches = sum(v != rat(f) for v, f in zip(exact.flat, array.flat))
        identity[key] = {'elements': int(array.size), 'exact_rational_mismatches': mismatches}
        assert not mismatches
    trials = [read(i) for i in range(7, 11)]
    recomputed = [assess_trial(problem, request, trial) for trial in trials]
    witness = primal_dual_witness(problem, trials[0]['raw_solution'])
    for row in recomputed:
        row['raw_objective_minus_exact_lp_optimum'] = row['exact_binary64_objective'] - witness['objective_exact']
    best = min(r['quantized_linf_q24'] for r in recomputed)
    lower = witness['necessary_relaxation']['minimum_native_integer_linf_q24']
    assert lower <= best
    result = {'schema': 'hepta-q24-independent-exact-review-v1',
              'recorded_at_utc': datetime.now(timezone.utc).isoformat(),
              'status': 'PASS_WITH_EXPLICIT_OPTIMALITY_BOUNDARIES',
              'script_sha256': sha(__file__), 'source_manifest': manifest,
              'independent_rational_problem_identity': identity,
              'trial_recomputations': recomputed,
              'exact_sufficient_lp_primal_dual_witness': witness,
              'integer_optimum_interval_q24': [lower, best],
              'remaining_integer_optimality_gap_q24': best - lower,
              'exact_native_integer_optimality_proved': lower == best,
              'new_optimizer_calls': 0, 'new_model_calls': 0, 'new_backward_calls': 0,
              'new_native_runtime_calls': 0, 'independent_integer_reference_evaluations': 80,
              'fresh_generalization_evidence': False,
              'scope': 'The exact supplied 16 feature vectors, two actions, 32-coordinate mask, parent head, and declared guard/target contracts. Native artifact identity/replay remains a separate gate.'}
    path = OUT / 'INDEPENDENT_EXACT_REVIEW.json'
    with path.open('x') as stream:
        json.dump(encode(result), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'status': result['status'], 'report': str(path), 'report_sha256': sha(path),
                      'exact_lp_optimum': encode(witness['objective_exact']),
                      'integer_optimum_interval_q24': result['integer_optimum_interval_q24'],
                      'remaining_integer_optimality_gap_q24': result['remaining_integer_optimality_gap_q24'],
                      'new_optimizer_calls': 0, 'new_native_runtime_calls': 0}, ensure_ascii=False))


if __name__ == '__main__':
    main()
