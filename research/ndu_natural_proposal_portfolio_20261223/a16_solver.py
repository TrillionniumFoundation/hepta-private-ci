"""Fixed-generator floor/count DP with rational probability flow and rigorous bounds."""
from fractions import Fraction as F

from a16_sources import postcheck_current as postcheck
from a16_model_types import (ACTIONS, ActorTable, Constraints, CountPolicy, ProposalFiniteModel,
                          canonical, need, sha)


def tables(model):
    need(type(model) is ProposalFiniteModel, 'An immutable complete finite model is required')
    return ({node.state_id: node for node in model.nodes},
            {(row.state_id, row.action): row for row in model.kernels},
            {row.key: row for row in model.terminals})


def original_policy(model):
    nodes, kernels, _terminal = tables(model)
    return CountPolicy(model.identity, tuple((sid, tuple(kernels[sid, action].original_units
                        for action in ACTIONS)) for sid in sorted(nodes)))


def project(model, policy):
    """Physical occupancy: aggregate by public child before applying its posterior."""
    policy.validate_for(model)
    nodes, kernels, terminal = tables(model)
    choices = dict(policy.rows)
    reached = {sid: F(0) for sid in nodes}
    for sid, mass in model.roots:
        reached[sid] += mass
    masses = {key: F(0) for key in terminal}
    occupancy = []
    for node in sorted(model.nodes, key=lambda v: (-v.remaining, v.state_id)):
        sid = node.state_id
        need(reached[sid] > 0, 'Every public history remains reachable under the positive floor')
        for action, units in zip(ACTIONS, choices[sid]):
            mass = reached[sid]*F(units, 16)
            occupancy.append((sid, action, mass))
            for atom in kernels[sid, action].atoms:
                contribution = mass*atom.mass
                if atom.terminal is not None:
                    masses[atom.terminal] += contribution
                else:
                    reached[atom.successor] += contribution
    need(sum(masses.values()) == 1 and all(v > 0 for v in masses.values()),
         'Complete positive physical terminal law, without risk tilting')
    quality = tuple(sum(masses[key]*terminal[key].quality[i] for key in masses) for i in range(4))
    depths = tuple(sum((mass for key, mass in masses.items() if terminal[key].depth == i), F(0)) for i in range(3))
    metric = dict(failure_mass=sum((mass for key, mass in masses.items() if not terminal[key].completed), F(0)),
        modal_means=quality,
        joint_quality=sum(masses[key]*(terminal[key].reward+terminal[key].fee) for key in masses),
        fee=sum(masses[key]*terminal[key].fee for key in masses),
        reward=sum(masses[key]*terminal[key].reward for key in masses),
        depth_masses=depths, explicit_stop_mass=depths[0]+depths[1],
        phase_compute_in_fee=False)
    return dict(occupancy=tuple(occupancy), state_mass=tuple(sorted(reached.items())),
                terminal_mass=tuple(sorted(masses.items())), metrics=metric)


def verify_original_projection(model):
    result = project(model, original_policy(model))
    need(dict(result['terminal_mass']) == dict(model.original_projection),
         'Original count policy recovers every exact original source-leaf probability')
    return dict(original_terminal_count=len(model.terminals), exact_original_projection_equal=True,
                empirical_or_iid_observations_created=False)


def scalar_dp(model, terminal_values, minimize):
    """Exact rational unconstrained DP for failure or a single modal expectation."""
    nodes, kernels, terminal = tables(model)
    need(type(minimize) is bool and set(terminal_values) == set(terminal)
         and all(type(value) is F for value in terminal_values.values()),
         'One exact linear metric on every complete terminal')
    values, rows = {}, []
    for node in sorted(model.nodes, key=lambda v: (v.remaining, v.state_id)):
        q = tuple(sum(atom.mass*(terminal_values[atom.terminal] if atom.terminal is not None
                                else values[atom.successor])
                      for atom in kernels[node.state_id, action].atoms) for action in ACTIONS)
        selected = min(range(5), key=lambda i: (q[i] if minimize else -q[i], i))
        counts = tuple(12 if i == selected else 1 for i in range(5))
        values[node.state_id] = (sum(q)+11*q[selected])/16
        rows.append((node.state_id, counts))
    policy = CountPolicy(model.identity, tuple(sorted(rows)))
    optimum = sum(mass*values[sid] for sid, mass in model.roots)
    projected = project(model, policy)
    need(sum(mass*terminal_values[key] for key, mass in projected['terminal_mass']) == optimum,
         'Independently forward-projected rational DP value')
    return dict(optimum=optimum, policy=policy, values=tuple(sorted(values.items())))


def necessary_bounds(model, constraints):
    need(type(constraints) is Constraints, 'Explicit immutable completion and quality contract')
    terminal = {v.key: v for v in model.terminals}
    failures = []
    minimum_failure = scalar_dp(model, {k: F(int(not v.completed)) for k, v in terminal.items()}, True)
    if constraints.failure_budget is not None and minimum_failure['optimum'] > constraints.failure_budget:
        failures.append(dict(kind='failure_budget_below_exact_minimum',
                             bound=minimum_failure['optimum'], requested=constraints.failure_budget))
    modal = []
    for i, lower in enumerate(constraints.modal_lower):
        if lower is None:
            modal.append(None)
            continue
        maximum = scalar_dp(model, {k: v.quality[i] for k, v in terminal.items()}, False)
        modal.append(maximum)
        if maximum['optimum'] < lower:
            failures.append(dict(kind='modal_lower_above_exact_maximum', mode=ACTIONS[i],
                                 bound=maximum['optimum'], requested=lower))
    return dict(minimum_failure=minimum_failure, individual_modal_maxima=tuple(modal),
        infeasibility_witnesses=tuple(failures),
        bad_terminal_keys=tuple(sorted(k for k, v in terminal.items() if not v.completed)),
        bounds_exact_for_both_floor_and_count16=True,
        simultaneous_constraint_feasibility_proved_by_individual_bounds=False)


def check_constraints(metrics, constraints):
    failures = []
    if constraints.failure_budget is not None and metrics['failure_mass'] > constraints.failure_budget:
        failures.append('failure_budget')
    for i, lower in enumerate(constraints.modal_lower):
        if lower is not None and metrics['modal_means'][i] < lower:
            failures.append('modal_'+ACTIONS[i])
    return dict(feasible=not failures, failed_constraints=tuple(failures),
        failure_slack=None if constraints.failure_budget is None
            else constraints.failure_budget-metrics['failure_mass'],
        modal_slack=tuple(None if lower is None else metrics['modal_means'][i]-lower
                         for i, lower in enumerate(constraints.modal_lower)))


def coefficient_intervals(model, modules):
    postcheck(modules)
    interval = modules['interval']
    cache, result = {}, []
    for terminal in model.terminals:
        reward = terminal.reward
        if reward not in cache:
            lo, hi = interval.exp_negative(F(1)+reward)
            cache[reward] = (F(lo, interval.GRID), F(hi, interval.GRID))
        lo, hi = cache[reward]
        need(F(1, 8) <= lo <= hi <= 1, 'Verified fixed shifted-exponential/log domain')
        result.append((terminal.key, lo, hi))
    return tuple(sorted(result))


def interval_dp(model, coefficients):
    """Lower envelope bounds the optimum; upper envelope evaluates one common policy."""
    nodes, kernels, terminal = tables(model)
    need(type(coefficients) is tuple and len(coefficients) == len(terminal)
         and all(type(row) is tuple and len(row) == 3 and row[0] in terminal
                 and type(row[1]) is F and type(row[2]) is F and F(1, 8) <= row[1] <= row[2] <= 1
                 for row in coefficients)
         and len({row[0] for row in coefficients}) == len(terminal), 'Complete positive rational coefficient boxes')
    coeff = {key: (lo, hi) for key, lo, hi in coefficients}
    lower, upper, rows, proof = {}, {}, [], []
    for node in sorted(model.nodes, key=lambda v: (v.remaining, v.state_id)):
        qlo, qhi = [], []
        for action in ACTIONS:
            row = kernels[node.state_id, action]
            qlo.append(sum(atom.mass*(coeff[atom.terminal][0] if atom.terminal is not None
                                     else lower[atom.successor]) for atom in row.atoms))
            qhi.append(sum(atom.mass*(coeff[atom.terminal][1] if atom.terminal is not None
                                     else upper[atom.successor]) for atom in row.atoms))
        selected = min(range(5), key=lambda i: (qhi[i], i))
        counts = tuple(12 if i == selected else 1 for i in range(5))
        lower[node.state_id] = (sum(qlo)+11*min(qlo))/16
        upper[node.state_id] = (sum(qhi)+11*qhi[selected])/16
        rows.append((node.state_id, counts))
        proof.append(dict(state_id=node.state_id, action_lower=tuple(qlo), action_upper=tuple(qhi),
            selected_action=ACTIONS[selected], selected_counts=counts,
            selected_strictly_separated=all(qhi[selected] < qlo[i] for i in range(5) if i != selected),
            optimal_moment_lower=lower[node.state_id], selected_policy_moment_upper=upper[node.state_id]))
    policy = CountPolicy(model.identity, tuple(sorted(rows)))
    root_lower = sum(mass*lower[sid] for sid, mass in model.roots)
    root_upper = sum(mass*upper[sid] for sid, mass in model.roots)
    projected = project(model, policy)
    policy_lower = sum(mass*coeff[key][0] for key, mass in projected['terminal_mass'])
    policy_upper = sum(mass*coeff[key][1] for key, mass in projected['terminal_mass'])
    need(root_lower <= policy_lower <= policy_upper == root_upper,
         'Backward bounds agree with independent forward physical projection')
    return dict(policy=policy, projection=projected, coefficient_intervals=coefficients,
        node_proofs=tuple(proof), optimal_shifted_moment_lower=root_lower,
        selected_shifted_moment_lower=policy_lower, selected_shifted_moment_upper=policy_upper,
        exact_unconstrained_policy_optimality_proved=all(row['selected_strictly_separated'] for row in proof))


def ce_bounds(lower, upper, interval):
    need(type(lower) is F and type(upper) is F and F(1, 8) <= lower <= upper <= 1,
         'Verified shifted moment domain')
    lo = -F(1)+interval.negative_log(upper)[0]
    hi = -F(1)+interval.negative_log(lower)[1]
    need(lo <= hi, 'Exact outward CE enclosure')
    return (lo, hi)


def solve_floor_count(model, constraints, modules, *, required_ce_gap):
    """No neural optimization, constrained LP solving, sampling, or science replay."""
    need(type(required_ce_gap) is F and 0 < required_ce_gap <= 1, 'Prospective positive exact gap request')
    postcheck(modules)
    baseline = verify_original_projection(model)
    necessary = necessary_bounds(model, constraints)
    common = dict(schema='a16-proposal-fixed-generator-public-floor-count-result-v1', model_identity=model.identity,
        original_model_identity=model.original_model_identity, constraints=constraints,
        required_ce_gap=required_ce_gap, baseline=baseline, necessary_bounds=necessary,
        policy_class='free public-history positive integer counts / 16',
        continuous_floor_unconstrained_optimum_has_same_value=True,
        original_shared_neural_actor_realizability_proved=False,
        generator_or_actor_executed=False, general_recursive_NDU_solved=False,
        source_scope='in-memory mathematical adapter; outer original-artifact admission remains required')
    if necessary['infeasibility_witnesses']:
        postcheck(modules)
        return dict(common, status='exact_constraint_infeasible', policy=None,
                    infeasible_for_both_floor_and_count16=True)
    candidate = interval_dp(model, coefficient_intervals(model, modules))
    feasible = check_constraints(candidate['projection']['metrics'], constraints)
    ce = ce_bounds(candidate['selected_shifted_moment_lower'], candidate['selected_shifted_moment_upper'],
                   modules['interval'])
    optimum_upper = ce_bounds(candidate['optimal_shifted_moment_lower'],
                              candidate['selected_shifted_moment_upper'], modules['interval'])[1]
    gap = optimum_upper-ce[0]
    need(gap >= 0, 'Valid CE upper gap against the unconstrained global optimum')
    status = ('constrained_solver_required' if not feasible['feasible'] else
              'feasible_certified_gap' if gap <= required_ce_gap else 'fixed_precision_gap_unresolved')
    postcheck(modules)
    return dict(common, status=status, **candidate, constraint_check=feasible, selected_ce_interval=ce,
        unconstrained_optimal_ce_upper=optimum_upper, selected_ce_gap_upper=gap,
        feasible_candidate_is_within_gap_of_constrained_optimum=feasible['feasible'],
        failed_candidate_is_not_a_constraint_infeasibility_proof=not feasible['feasible'])


def public_actor_table(model, policy):
    policy.validate_for(model)
    rows = dict(policy.rows)
    return ActorTable(model.identity, tuple(sorted((node.public_inputs, rows[node.state_id])
                                                    for node in model.nodes)))


def verify_result(model, constraints, modules, result):
    """Same-source arithmetic recheck; not an independent implementation claim."""
    need(type(result) is dict and result.get('model_identity') == model.identity,
         'Result is bound to the complete model')
    replay = solve_floor_count(model, constraints, modules, required_ce_gap=result['required_ce_gap'])
    need(canonical(replay) == canonical(result), 'Every exact returned ledger/bound equals the fixed recipe')
    return dict(passed=True, result_sha256=sha(canonical(result)), same_source_arithmetic_recheck=True,
                neural_or_codec_reexecution=False, independent_solver_implementation=False)
