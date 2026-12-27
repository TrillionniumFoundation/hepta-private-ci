"""Finite eta occupancy search, exact primal recovery and exact DP dual bounds.

SciPy only proposes primal supports and nonnegative multipliers. Every retained
policy is evaluated with Fraction, and each upper bound is recomputed by exact
backward induction. The source graph and the single TRAIN index are fixed.
"""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import sys
import time


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def dump(path, value):
    raw = wire(value)
    path.write_bytes(raw)
    return pin(raw)


def dist_metrics(joint):
    assert sum(joint.values(), F()) == 1
    mean = sum((r * p for (r, n), p in joint.items()), F())
    calls = sum((n * p for (r, n), p in joint.items()), F())
    risk = min(eta + 20 * sum((p * max(-r - eta, F()) for (r, n), p in joint.items()), F()) for eta in {-r for r, n in joint})
    return mean, risk, calls, mean - risk / 4 - calls / 100


def rollout(policy, nodes, by_node, order):
    flow = [F() for _ in nodes]
    flow[0] = F(1)
    joint, occupancy = defaultdict(F), {}
    for i in order:
        if not flow[i]:
            continue
        assert sum(policy[i].values(), F()) == 1
        for row in by_node[i]:
            mass = flow[i] * policy[i].get(row['action'], F())
            if not mass:
                continue
            occupancy[row['id']] = mass
            if 'terminal' in row:
                for reward, probability in row['terminal']:
                    joint[reward, nodes[i]['tick'] + 1] += mass * probability
            else:
                for child, probability in row['edges']:
                    flow[child] += mass * probability
    metrics = dist_metrics(joint)
    assert sum(occupancy.values(), F()) == metrics[2]
    return metrics, joint, flow, occupancy


def exact_upper(eta, multipliers, caps, by_node, order, objective=True):
    lm, lr, ln = multipliers
    assert min(multipliers) >= 0
    reward_weight = lm + (1 if objective else 0)
    risk_weight = lr + (F(1, 4) if objective else 0)
    call_weight = ln + (F(1, 100) if objective else 0)
    values = [F() for _ in by_node]
    for i in reversed(order):
        options = []
        for row in by_node[i]:
            if 'terminal' in row:
                value = sum((p * (reward_weight * r - 20 * risk_weight * max(-r - eta, F())) for r, p in row['terminal']), F())
            else:
                value = sum((p * values[child] for child, p in row['edges']), F())
            options.append(value - call_weight)
        values[i] = max(options)
    bound = values[0] - risk_weight * eta - lm * caps[0] + lr * caps[1] + ln * caps[2]
    return bound


def recover_support(x_float, eq_rows, rhs, budget_rows, budget_rhs, slack, sp):
    support = [i for i, value in enumerate(x_float) if value > 0]
    columns = {j: k for k, j in enumerate(support)}
    a, b = [], []
    for row, value in zip(eq_rows, rhs):
        reduced = {columns[j]: v for j, v in row.items() if j in columns and v}
        if reduced:
            a.append([sp.Rational(reduced.get(k, F()).numerator, reduced.get(k, F()).denominator) for k in range(len(support))])
            b.append(sp.Rational(value.numerator, value.denominator))
        elif value:
            return None, {'reason': 'support_drops_nonzero_flow_equation', 'support': len(support)}
    active = []
    for index, (row, value, residual) in enumerate(zip(budget_rows, budget_rhs, slack)):
        if abs(residual) <= 1e-7:
            active.append(index)
            a.append([sp.Rational(row[j].numerator, row[j].denominator) for j in support])
            b.append(sp.Rational(value.numerator, value.denominator))
    try:
        answer, parameters = sp.Matrix(a).gauss_jordan_solve(sp.Matrix(b))
    except ValueError:
        return None, {'reason': 'inconsistent_exact_active_system', 'support': len(support), 'active_budgets': active}
    if parameters.rows:
        return None, {'reason': 'exact_active_system_has_free_parameters', 'support': len(support), 'active_budgets': active}
    recovered = [F() for _ in x_float]
    for j, value in zip(support, answer):
        recovered[j] = F(int(value.p), int(value.q))
    if min(recovered) < 0:
        return None, {'reason': 'negative_recovered_occupancy', 'support': len(support), 'active_budgets': active}
    for row, value in zip(eq_rows, rhs):
        if sum((coefficient * recovered[j] for j, coefficient in row.items()), F()) != value:
            return None, {'reason': 'exact_flow_not_satisfied', 'support': len(support)}
    if any(sum((c * v for c, v in zip(row, recovered)), F()) > value for row, value in zip(budget_rows, budget_rhs)):
        return None, {'reason': 'exact_budget_not_satisfied', 'support': len(support), 'active_budgets': active}
    return recovered, {'reason': 'exact_nonnegative_occupancy_recovered', 'support': len(support), 'active_budgets': active}


def run(args):
    cpu, wall = time.process_time(), time.monotonic()
    args.output.mkdir(parents=True, exist_ok=False)
    graph_raw, baseline_raw = args.graph.read_bytes(), args.baseline.read_bytes()
    assert pin(graph_raw)['sha256'] == '8a13139dc52488b466ed451598828fdc3f8babfcbf11e7da8f80eabefd2f6ed7'
    assert pin(baseline_raw)['sha256'] == '204014e1f72a43037712a58a09568ffff8ed0e127380c43c23b218f7231a0e71'
    graph = json.loads(gzip.decompress(graph_raw))
    record = next(r for r in json.loads(gzip.decompress(baseline_raw)) if r['world'] == '0000')
    baseline_joint = {(F(r['reward']), r['calls']): F(r['mass']) for r in record['parent']}
    caps = dist_metrics(baseline_joint)
    helper_path = Path(__file__).with_name('exact_finite_cvar_reference.py')
    spec = importlib.util.spec_from_file_location('exact_graph_reference', helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    nodes, physical, by_node, thresholds, order = helper.exact_graph(graph)
    flat = sorted((a for rows in by_node for a in rows), key=lambda a: a['id'])
    assert [a['id'] for a in flat] == list(range(len(flat)))
    protocol = {'schema': 'hepta.wsp.fixed-train-component-occupancy-protocol.v2',
                'graph': pin(graph_raw), 'baseline': pin(baseline_raw), 'source': pin(Path(__file__).read_bytes()),
                'graph_helper': pin(helper_path.read_bytes()), 'fixed_TRAIN_index': 0,
                'objective': 'E[R]-CVaR_0.95(-R)/4-E[N]/100',
                'constraints': 'mean>=parent; CVaR<=parent; task calls<=parent',
                'enumeration': 'all 237 complete terminal loss thresholds',
                'floating_LP_role': 'propose a support and nonnegative Lagrange multipliers',
                'exact_validation': 'rational active-system recovery, exact flow and budgets, exact policy PMF',
                'upper_bound': 'exact Fraction dynamic programming for every proposed nonnegative multiplier',
                'infeasible_LP_validation': 'phase-I multipliers with strictly negative exact maximum weighted feasibility surplus',
                'fallback_upper_bound': 'exact unconstrained fixed-eta DP if infeasibility not established',
                'strict_margin_retry': False,
                'no_new_Actor_world_holdout_or_weight_update': True}
    protocol_pin = dump(args.output / 'PROTOCOL.public.json', protocol)
    import numpy as np
    import scipy
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix, csc_matrix, hstack
    import sympy as sp
    eq_rows = [defaultdict(F) for _ in nodes]
    rhs = [F() for _ in nodes]
    rhs[0] = F(1)
    means = [F() for _ in flat]
    for node, rows in enumerate(by_node):
        for row in rows:
            j = row['id']
            eq_rows[node][j] += 1
            if 'edges' in row:
                for child, probability in row['edges']:
                    eq_rows[child][j] -= probability
            else:
                means[j] = sum((p * r for r, p in row['terminal']), F())
    rr, cc, vv = [], [], []
    for i, row in enumerate(eq_rows):
        for j, value in row.items():
            if value:
                rr.append(i); cc.append(j); vv.append(float(value))
    aeq = coo_matrix((vv, (rr, cc)), shape=(len(nodes), len(flat))).tocsc()
    beq = np.asarray([float(x) for x in rhs])
    calls = [F(1) for _ in flat]
    grid, candidates = [], []
    solve_count = phase_count = 0
    best_float = None
    for eta in thresholds:
        hinge = [sum((p * max(-r - eta, F()) for r, p in a['terminal']), F()) if 'terminal' in a else F() for a in flat]
        rows = [[-m for m in means], [20 * h for h in hinge], calls]
        bounds = [-caps[0], caps[1] - eta, caps[2]]
        aub = csc_matrix(np.asarray([[float(v) for v in row] for row in rows]))
        bub = np.asarray([float(v) for v in bounds])
        objective = np.asarray([float(-m + 5 * h + F(1, 100)) for m, h in zip(means, hinge)])
        result = linprog(objective, A_ub=aub, b_ub=bub, A_eq=aeq, b_eq=beq, bounds=(0, None), method='highs')
        solve_count += 1
        row_out = {'eta': str(eta), 'status': int(result.status), 'message': result.message}
        if result.success:
            multipliers = [max(F(), F(float(-v))) for v in result.ineqlin.marginals]
            upper = exact_upper(eta, multipliers, caps, by_node, order)
            approx_j = -float(result.fun) - float(eta / 4)
            row_out.update({'numeric_objective': approx_j, 'multipliers': [str(v) for v in multipliers], 'exact_upper': str(upper)})
            if best_float is None or approx_j > best_float[0]:
                best_float = (approx_j, eta)
            recovered, why = recover_support(result.x, eq_rows, rhs, rows, bounds, result.ineqlin.residual, sp)
            row_out['exact_primal_recovery'] = why
            if recovered is not None:
                policy = []
                for actions in by_node:
                    total = sum((recovered[a['id']] for a in actions), F())
                    policy.append({a['action']: recovered[a['id']] / total for a in actions if recovered[a['id']]} if total else {actions[0]['action']: F(1)})
                metrics, joint, flow, occupied = rollout(policy, nodes, by_node, order)
                assert all(occupied.get(j, F()) == value for j, value in enumerate(recovered))
                assert metrics[0] >= caps[0] and metrics[1] <= caps[1] and metrics[2] <= caps[2]
                fixed_threshold_risk = eta + 20 * sum((p * max(-r - eta, F()) for (r, n), p in joint.items()), F())
                fixed_threshold_objective = metrics[0] - fixed_threshold_risk / 4 - metrics[2] / 100
                assert fixed_threshold_objective <= upper
                row_out['exact_fixed_threshold_objective'] = str(fixed_threshold_objective)
                row_out['exact_feasible_J'] = str(metrics[3])
                candidates.append((metrics[3], eta, policy, metrics, joint, flow, recovered, why))
        else:
            pa = hstack([aub, csc_matrix(-np.ones((3, 1)))]).tocsc()
            pe = hstack([aeq, csc_matrix((len(nodes), 1))]).tocsc()
            phase = linprog(np.r_[np.zeros(len(flat)), 1.], A_ub=pa, b_ub=bub, A_eq=pe, b_eq=beq, bounds=(0, None), method='highs')
            phase_count += 1
            if phase.success:
                multipliers = [max(F(), F(float(-v))) for v in phase.ineqlin.marginals]
                surplus = exact_upper(eta, multipliers, caps, by_node, order, objective=False)
                row_out.update({'phase_I_numeric_optimum': float(phase.fun), 'phase_I_multipliers': [str(v) for v in multipliers],
                                'exact_feasibility_surplus_upper': str(surplus), 'exact_infeasibility_proven': surplus < 0})
            else:
                row_out.update({'phase_I_status': int(phase.status), 'exact_infeasibility_proven': False})
            if not row_out['exact_infeasibility_proven']:
                row_out['exact_upper'] = str(exact_upper(eta, [F(), F(), F()], caps, by_node, order))
        grid.append(row_out)
        with (args.output / 'GRID_PROGRESS.private.jsonl').open('ab') as handle:
            handle.write(wire(row_out))
            handle.flush()
    # The primary path requires an exact recovered feasible policy. A numerical
    # result alone is deliberately not exported as a feasible repair.
    assert candidates, 'NO_EXACT_PRIMAL_RECOVERED'
    best = max(candidates, key=lambda x: (x[0], -x[1]))
    value, eta, policy, metrics, joint, flow, recovered, why = best
    global_upper = max(F(row['exact_upper']) for row in grid if 'exact_upper' in row)
    assert global_upper >= value
    delta = {'mean_improvement': metrics[0] - caps[0], 'CVaR_reduction': caps[1] - metrics[1],
             'task_calls_saved': caps[2] - metrics[2], 'J_improvement': value - caps[3]}
    stochastic = [i for i, probabilities in enumerate(policy) if flow[i] and len(probabilities) > 1]
    private = {'grid': grid, 'selected_eta': str(eta), 'selected_policy': [{str(k): str(v) for k, v in p.items()} for p in policy],
               'selected_occupancy': [str(v) for v in recovered], 'selected_flow': [str(v) for v in flow],
               'selected_joint': [{'reward': str(r), 'calls': n, 'mass': str(p)} for (r, n), p in sorted(joint.items())],
               'reached_randomized_nodes': stochastic, 'exact_recovery': why}
    private_raw = gzip.compress(wire(private), mtime=0)
    (args.output / 'OCCUPANCY_REFERENCE.private.json.gz').write_bytes(private_raw)
    result = {'schema': 'hepta.wsp.fixed-train-component-occupancy-reference.v2', 'passed': True,
              'protocol': protocol_pin, 'private_evidence': pin(private_raw), 'fixed_TRAIN_index': 0,
              'physical_states': len(physical), 'exact_fee_states': len(nodes), 'state_actions': len(flat), 'thresholds': len(thresholds),
              'main_LP_solves': solve_count, 'phase_I_LP_solves': phase_count,
              'exact_feasible_policies_recovered': len(candidates),
              'exact_infeasible_thresholds': sum(r.get('exact_infeasibility_proven', False) for r in grid),
              'unknown_infeasibility_thresholds': sum(r['status'] != 0 and not r.get('exact_infeasibility_proven', False) for r in grid),
              'parent': {k: str(v) for k, v in zip(('mean', 'CVaR95_loss', 'calls', 'J'), caps)},
              'selected': {k: str(v) for k, v in zip(('mean', 'CVaR95_loss', 'calls', 'J'), metrics)},
              'selected_display': {k: float(v) for k, v in zip(('mean', 'CVaR95_loss', 'calls', 'J'), metrics)},
              'improvements': {k: str(v) for k, v in delta.items()}, 'improvements_display': {k: float(v) for k, v in delta.items()},
              'selected_eta': str(eta), 'exact_global_upper': str(global_upper), 'exact_global_upper_display': float(global_upper),
              'exact_global_gap': str(global_upper - value), 'exact_global_gap_display': float(global_upper - value),
              'all_component_constraints_pass_exactly': True, 'exact_global_optimality': global_upper == value,
              'reached_randomized_states': len(stochastic), 'positive_reach_states': sum(v > 0 for v in flow),
              'new_Actor_calls': 0, 'new_worlds': 0, 'new_holdout': False, 'model_updates': 0,
              'external_population_validity': False, 'neural_realizability_proven': False, 'deployment_eligible': False,
              'policy_scope': 'randomized observable finite state/history plus exact-fee policies on fixed TRAIN0000 own law',
              'numeric_profile': {'python': sys.version, 'numpy': np.__version__, 'scipy': scipy.__version__, 'sympy': sp.__version__},
              'CPU_seconds': time.process_time() - cpu, 'wall_seconds': time.monotonic() - wall}
    result_pin = dump(args.output / 'RESULT.public.json', result)
    print(json.dumps({'passed': True, 'selected': result['selected_display'], 'improvements': result['improvements_display'],
                      'gap': float(global_upper - value), 'exact_feasible_policies': len(candidates),
                      'exact_infeasible': result['exact_infeasible_thresholds'], 'unknown_infeasible': result['unknown_infeasibility_thresholds'],
                      'randomized_states': len(stochastic), 'CPU_seconds': result['CPU_seconds'], 'result': result_pin}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--graph', type=Path, required=True)
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    arguments = p.parse_args()
    c0, w0 = time.process_time(), time.monotonic()
    try:
        run(arguments)
    except BaseException as exc:
        if arguments.output.exists():
            dump(arguments.output / 'FAILURE.private.json', {'type': type(exc).__name__, 'message': str(exc)})
        raise
    finally:
        if arguments.output.exists():
            dump(arguments.output / 'PROCESS_COST.public.json', {'CPU_seconds': time.process_time()-c0, 'wall_seconds': time.monotonic()-w0, 'includes_failed_work': True})
