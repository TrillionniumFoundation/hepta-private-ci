"""Exact weak-duality check with one NNLS witness proposal; no model fitting."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
from fractions import Fraction as F


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), F(0))


def lower_bound(A, b, y, M):
    assert len(A) == len(b) == len(y) and all(x >= 0 for x in y)
    assert M > 0 and A and all(len(row) == len(A[0]) for row in A)
    s = [sum((row[j]*v for row, v in zip(A, y) if v), F(0)) for j in range(len(A[0]))]
    excess = [max(F(0), abs(x)-1) for x in s]
    nominal = -dot(b, y)
    residual_cost = M*sum(excess, F(0))
    return nominal-residual_cost, s, nominal, residual_cost


def feasible(A, b, d, M, K):
    return all(dot(row, d) <= rhs for row, rhs in zip(A, b)) and max(map(abs, d)) <= M and sum(map(abs, d), F(0)) <= K


def controls():
    A, b = [[F(-1)]], [F(-2)]
    assert lower_bound(A, b, [F(1)], F(3))[0] == 2
    assert lower_bound(A, b, [F(2)], F(3))[0] == 1
    assert lower_bound(A, b, [F(2)], F(3))[2] == 4
    assert lower_bound(A, b, [F(2)], F(3))[3] == 3
    assert lower_bound(A, b, [F(0)], F(3))[0] == 0
    A2, b2 = [[F(-1), F(-1)]], [F(-1)]
    assert lower_bound(A2, b2, [F(1)], F(2))[0] == 1
    assert feasible(A2, b2, [F(3,5), F(2,5)], F(2), F(3))
    assert feasible(A2, b2, [F(1), F(1)], F(2), F(3))
    assert not feasible(A, b, [F(1)], F(3), F(128))
    assert not feasible(A, b, [F(4)], F(3), F(128))
    assert not feasible(A2, b2, [F(2), F(2)], F(2), F(3))
    try:
        lower_bound(A, b, [F(-1)], F(3))
    except AssertionError:
        pass
    else:
        raise AssertionError('negative multiplier admitted')
    return {'passed': True, 'exact_positive_checks': 8, 'negative_checks': 4}


def unpack(raw):
    assert len(raw) % 8 == 0
    values = struct.unpack('<'+'d'*(len(raw)//8), raw)
    assert all(math.isfinite(x) for x in values)
    return [F(x) for x in values]


def main():
    start, cpu = time.perf_counter(), time.process_time()
    root = Path(sys.argv[1])
    raw_plan = (root/'PLAN.json').read_bytes()
    assert sha(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    for name, digest in plan['sources'].items():
        assert sha((root/name).read_bytes()) == digest
    out = root/'output'
    out.mkdir()
    (out/'CONTROL_RESULT.json').write_bytes(encoded(controls()))
    (out/'STARTED.json').write_bytes(encoded({'plan_sha256': sha(raw_plan), 'started_ns': time.time_ns(), 'model_calls': 0}))
    if hasattr(os, 'sched_setaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if hasattr(os, 'nice') and os.nice(0) < 19:
        os.nice(19-os.nice(0))
    import numpy as np
    import scipy
    from scipy.optimize import nnls
    data = {}
    for name, pin in plan['inputs'].items():
        raw = Path(pin['path']).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], name
        data[name] = raw
    system = json.loads(data['LINEAR_SYSTEM.json'])
    assert system['equality_count'] == 0 and not system['geometric_rejections']
    assert F(system['margin']) == F(1,2**20) and F(system['internal_solver_margin']) == F(1,2**19)
    M, K = F(system['linf_budget']), F(system['l1_budget'])
    assert (M, K) == (F(16), F(128))
    original = unpack(bytes.fromhex(system['original_head_f64_le_hex']))
    candidate = unpack(data['PROPOSED_HEAD.f64le'])
    assert len(original) == len(candidate) == 49
    delta = [a-b for a, b in zip(candidate, original)]
    A, b, internal_b, metadata = [], [], [], []
    for index, domain in enumerate(system['domains']):
        h = unpack(bytes.fromhex(domain['hidden_f64_le_hex']))
        assert len(h) == 49 and h[-1] == 1
        old = dot(h, original)
        for kind, name, direction in [('action_lower', 'lower', -1), ('action_upper', 'upper', 1)]:
            if domain.get(name) is None:
                assert domain.get('solver_'+name) is None
                continue
            limit, inner = F(domain[name]), F(domain['solver_'+name])
            A.append([direction*x for x in h])
            b.append(direction*(limit-old))
            internal_b.append(direction*(inner-old))
            metadata.append({'domain_index': index, 'kind': kind, 'world': domain['world'], 'state_index': domain['index'], 'target_action': domain['target_action']})
    assert len(system['domains']) == 792 and len(A) == 1018
    assert len(system['inequality_rows']) == len(A)+99
    archive = np.load(io.BytesIO(data['LP_FLOAT_MATRICES.npz']), allow_pickle=False)
    assert archive['A_ub'].shape == (1117,98) and archive['A_eq'].shape == (0,98)
    for i, (row, bound, note) in enumerate(zip(A, internal_b, metadata)):
        stored = system['inequality_rows'][i]
        assert stored['kind'] == note['kind'] and stored['domain_index'] == note['domain_index']
        assert F(stored['exact_rhs']) == bound
        assert [F(float(x)) for x in archive['A_ub'][i,:49]] == row
        assert np.all(archive['A_ub'][i,49:] == 0)
        rounded = float(bound)
        if F(rounded) > bound:
            rounded = math.nextafter(rounded, -math.inf)
        assert struct.pack('<d', rounded) == struct.pack('<d', float(archive['b_ub'][i]))
    assert feasible(A, b, delta, M, K)
    upper = sum(map(abs, delta), F(0))
    support = [j for j, value in enumerate(delta) if value]
    assert len(support) == 12
    active = [i for i, (row, rhs) in enumerate(zip(A, internal_b)) if abs(rhs-dot(row,delta)) <= F(1,2**30)]
    assert active and len(active) <= 1018
    matrix = np.array([[float(A[i][j]) for i in active] for j in support], dtype=np.float64)
    target = np.array([-1.0 if delta[j]>0 else 1.0 for j in support])
    solve_start = time.perf_counter()
    multipliers, residual = nnls(matrix, target, maxiter=10000)
    solve_seconds = time.perf_counter()-solve_start
    assert np.isfinite(multipliers).all() and np.all(multipliers >= 0)
    y = [F(0)]*len(A)
    for index, value in zip(active, multipliers):
        y[index] = F(float(value))
    witness = {'schema': 'hepta.fit53-b49-l1-nonnegative-witness.v1', 'plan_sha256': sha(raw_plan),
               'multipliers': [{'constraint_index': i, 'value': str(value)} for i, value in enumerate(y) if value]}
    (out/'WITNESS.json').write_bytes(encoded(witness))
    reloaded = json.loads((out/'WITNESS.json').read_bytes())
    independent_y = [F(0)]*len(A)
    for item in reloaded['multipliers']:
        assert independent_y[item['constraint_index']] == 0 and F(item['value']) > 0
        independent_y[item['constraint_index']] = F(item['value'])
    lower, stationary, nominal, penalty = lower_bound(A, b, independent_y, M)
    gap = upper-lower
    assert gap >= 0
    inner_lower = lower_bound(A, internal_b, independent_y, M)[0]
    unchanged = all(sha(Path(pin['path']).read_bytes()) == pin['sha256'] for pin in plan['inputs'].values())
    assert unchanged
    selected = [{'constraint_index': i, **metadata[i], 'multiplier': str(value),
                 'primal_slack': str(b[i]-dot(A[i],delta)),
                 'internal_slack': str(internal_b[i]-dot(A[i],delta))}
                for i, value in enumerate(y) if value]
    result = {'schema': 'hepta.fit53-b49-exact-l1-gap.v1', 'passed': True,
        'plan_sha256': sha(raw_plan), 'candidate_sha256': plan['inputs']['PROPOSED_HEAD.f64le']['sha256'],
        'actual_candidate_feasible': True, 'states':792, 'action_constraints': len(A),
        'changed_coordinates':support, 'active_threshold':str(F(1,2**30)),
        'active_constraint_count':len(active), 'nnls_calls':1, 'nnls_seconds':solve_seconds,
        'nnls_stationarity_residual_display':float(residual), 'nonzero_witness_rows':selected,
        'lower_bound':str(lower), 'primal_upper_bound':str(upper), 'gap_upper_bound':str(gap),
        'lower_bound_display':float(lower), 'primal_upper_bound_display':float(upper),
        'gap_upper_bound_display':float(gap), 'relative_gap_display':float(gap/upper),
        'uncorrected_dual_objective':str(nominal), 'box_residual_penalty':str(penalty),
        'internal_2delta_lower_bound':str(inner_lower),
        'internal_2delta_primal_feasible':feasible(A,internal_b,delta,M,K),
        'sum_multipliers':str(sum(y,F(0))), 'maximum_abs_dual_coefficient':str(max(map(abs,stationary))),
        'useful_gap_target':str(F(1,1000)), 'meets_useful_gap_target':gap<=F(1,1000),
        'source_inputs_unchanged':unchanged, 'new_candidate_models':0, 'native_model_calls':0,
        'gradient_training_steps':0, 'candidate_lp_reruns':0,
        'scope':'minimum L1 in the original exact linear acceptance envelope and fixed box, not L0 or all neural policies',
        'numpy':np.__version__, 'scipy':scipy.__version__, 'python':sys.version,
        'wall_seconds':time.perf_counter()-start, 'cpu_seconds':time.process_time()-cpu}
    (out/'RESULT.json').write_bytes(encoded(result))
    print(json.dumps({k:result[k] for k in ['passed','lower_bound_display','primal_upper_bound_display','gap_upper_bound_display','relative_gap_display','active_constraint_count','meets_useful_gap_target','internal_2delta_primal_feasible','wall_seconds']}))
    print(json.dumps({'result_sha256':sha((out/'RESULT.json').read_bytes()),'witness_sha256':sha((out/'WITNESS.json').read_bytes())}))


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        path=Path(sys.argv[1])/'FAILURE.json'
        if not path.exists():
            path.write_bytes(encoded({'error':repr(error),'no_automatic_retry':True}))
        raise
