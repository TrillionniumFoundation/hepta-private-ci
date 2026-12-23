"""Prospective functional checks; no original natural data or scientific execution."""
from dataclasses import replace
from fractions import Fraction as F

from solver import (check_constraints, coefficient_intervals, interval_dp, original_policy,
                    project, public_actor_table, solve_floor_count, verify_original_projection)
from solver_adapter import from_posterior
from solver_fixture import count_vectors, one_step, two_step
from solver_lp import (count_policy_from_primal, export_occupation_lp, policy_primal,
                       verify_dual_lower, verify_farkas, verify_primal)
from solver_sources import POSTERIOR, load, source_words
from solver_types import ACTIONS, Constraints, CountPolicy, need

GAP = F(1, 1 << 32)
FREE = Constraints(None, (None,)*4)


def qualify(runner, modules):
    r = runner
    model = one_step()
    r.save('hand_models/one_step.json', model)

    def baseline():
        checked = verify_original_projection(model)
        result = project(model, original_policy(model))
        need(result['metrics']['failure_mass'] == 0 and len(result['terminal_mass']) == 5,
             'Hand graph complete physical terminal law')
        return dict(checked=checked, projected=result)
    r.check('complete_model_original_projection', baseline)

    vectors = tuple(count_vectors())
    costs = (F(1, 2), F(2, 3), F(3, 4), F(4, 5), F(7, 8))
    algebraic = tuple(sorted(('one-step:'+action, cost, cost) for action, cost in zip(ACTIONS, costs)))
    def exhaustive():
        values = tuple((counts, sum(F(k, 16)*c for k, c in zip(counts, costs))) for counts in vectors)
        need(len(vectors) == len(set(vectors)) == 1365, 'Every positive integer composition')
        value = interval_dp(model, algebraic)
        expected = (sum(costs)+11*min(costs))/16
        need(min(v for _counts, v in values) == expected
             and value['selected_shifted_moment_upper'] == expected,
             'Independent exhaustive one-stage rational objective matches the floor vertex')
        r.save('algebraic/all1365.json', dict(vectors=values, scope='Synthetic coefficient algebra, not exp of these rewards'))
        return dict(count=1365, expected=expected, result=value,
                    coefficient_enclosures_of_natural_rewards_claimed=False)
    r.check('all1365_exact_linear_count_optimum', exhaustive)

    free = solve_floor_count(model, FREE, modules, required_ce_gap=GAP)
    def strict():
        need(free['status'] == 'feasible_certified_gap'
             and free['policy'].rows[0][1] == (1, 1, 1, 1, 12)
             and free['exact_unconstrained_policy_optimality_proved']
             and free['selected_ce_gap_upper'] <= GAP, 'Unique best STOP and rigorous fixed-profile CE bound')
        return free
    r.check('strict_interval_DP_and_forward_CE', strict)

    def overlap():
        boxes = tuple((v.key, F(1, 2), F(3, 4)) for v in model.terminals)
        value = interval_dp(model, boxes)
        need(not value['exact_unconstrained_policy_optimality_proved']
             and not value['node_proofs'][0]['selected_strictly_separated'],
             'Overlapping declared boxes cannot prove a unique action')
        return dict(result=value, scope='Explicit synthetic interval algebra, not authenticated exp coefficients')
    r.check('interval_overlap_no_false_unique_action', overlap)

    two = two_step()
    r.save('hand_models/two_step.json', two)
    def two_level():
        value = solve_floor_count(two, FREE, modules, required_ce_gap=GAP)
        verify_original_projection(two)
        need(len(value['projection']['terminal_mass']) == 21
             and sum(p for _key, p in value['projection']['terminal_mass']) == 1
             and {a.mass for k in two.kernels for a in k.atoms} >= {F(1, 3), F(2, 3)},
             'Aggregate physical child mass, then condition; no kernel rounding')
        return value
    r.check('two_step_nondyadic_public_flow', two_level)

    bad = two_step(True)
    hard = Constraints(F(0), (None,)*4)
    infeasible = solve_floor_count(bad, hard, modules, required_ce_gap=GAP)
    def hard_case():
        need(infeasible['status'] == 'exact_constraint_infeasible'
             and infeasible['necessary_bounds']['minimum_failure']['optimum'] == F(1, 16),
             'Incomplete root cache with positive STOP is exactly infeasible')
        return infeasible
    r.check('positive_STOP_hard_completion_infeasible', hard_case)

    def chance():
        below = solve_floor_count(bad, Constraints(F(1, 32), (None,)*4), modules, required_ce_gap=GAP)
        bound = infeasible['necessary_bounds']['minimum_failure']
        metrics = project(bad, bound['policy'])['metrics']
        exact = check_constraints(metrics, Constraints(F(1, 16), (None,)*4))
        need(below['status'] == 'exact_constraint_infeasible' and exact['feasible'],
             'Exact minimum failure excludes smaller budget; its own witness attains equality')
        return dict(below=below, equality_witness=bound, exact_check=exact)
    r.check('chance_minimum_and_equality_witness', chance)

    def modal():
        value = solve_floor_count(model, Constraints(None, (F(1, 70), None, None, None)),
                                  modules, required_ce_gap=GAP)
        need(value['status'] == 'exact_constraint_infeasible'
             and value['necessary_bounds']['individual_modal_maxima'][0]['optimum'] == F(1, 84),
             'Unconstrained exact modal maximum is a necessary bound')
        return value
    r.check('individual_modal_upper_infeasibility', modal)

    constrained = Constraints(None, (F(1, 630), None, None, None))
    lp = export_occupation_lp(model, constrained, modules)
    probabilities = (F(1, 10), F(1, 16), F(1, 16), F(1, 16), F(57, 80))
    continuous = probabilities+tuple(p-F(1, 16) for p in probabilities)+(F(0),)
    grid_policy = CountPolicy(model.identity, ((model.nodes[0].state_id, (2, 1, 1, 1, 11)),))
    grid = policy_primal(model, lp, grid_policy)
    r.save('LP/problem.json', lp)
    r.save('LP/continuous_primal.json', continuous)
    r.save('LP/count_primal.json', grid)
    def grid_gap():
        candidate = solve_floor_count(model, constrained, modules, required_ce_gap=GAP)
        feasible = []
        for counts in vectors:
            if F(counts[0], 16*63) >= F(1, 630):
                lo = sum(F(k, 16)*c for k, c in zip(counts, lp.objective_lower[:5]))
                hi = sum(F(k, 16)*c for k, c in zip(counts, lp.objective_upper[:5]))
                feasible.append((counts, lo, hi))
        original = verify_primal(lp, continuous)
        need(candidate['status'] == 'constrained_solver_required'
             and original['objective_upper'] < min(lo for _counts, lo, _hi in feasible),
             'Feasible continuous policy strictly exceeds every feasible count table in CE')
        r.save('LP/all_feasible_count_objective_boxes.json', tuple(feasible))
        return dict(unconstrained_candidate=candidate, continuous=original,
                    grid_feasible_candidates=len(feasible), grid=verify_primal(lp, grid),
                    strict_continuous_better=True, real_quality_experiment=False)
    r.check('coupled_modal_constraint_has_count_gap', grid_gap)

    def rows():
        expected = [tuple((i, F(1)) for i in range(5))]
        for action in range(5):
            expected.append(tuple([(i, F(15, 16) if i == action else -F(1, 16)) for i in range(5)]
                                  +[(5+action, -F(1))]))
        expected.append(((0, F(1, 63)), (10, -F(1))))
        need(lp.matrix == tuple(expected) and lp.rhs == (F(1),)+(F(0),)*5+(F(1, 630),),
             'Independent hand-written occupancy/floor/modal standard form')
        return dict(exact_rows_match=True, continuous=verify_primal(lp, continuous),
                    count=verify_primal(lp, grid))
    r.check('handwritten_standard_form_primal', rows)

    lower = lp.objective_lower[:5]
    floor_dual = (F(0), lower[1]-lower[4], lower[2]-lower[4], lower[3]-lower[4], F(0))
    dual = (lower[4]+sum(floor_dual)/16,)+floor_dual+(63*(lower[0]-lower[4]),)
    def dual_case():
        checked = verify_dual_lower(lp, dual)
        need(checked['shifted_moment_lower'] == verify_primal(lp, continuous)['objective_lower'],
             'Exact matching rational primal/dual establishes lower-coefficient LP optimum')
        r.save('LP/lower_dual.json', dual)
        return checked
    r.check('exact_lower_dual_primal_match', dual_case)

    failure_model = one_step(True)
    failure_lp = export_occupation_lp(failure_model, hard, modules)
    farkas = (-F(1, 16), F(0), F(0), F(0), F(0), -F(1), F(1))
    def impossible():
        checked = verify_farkas(failure_lp, farkas)
        need(checked['contradiction'] == -F(1, 16), 'Hand-derived exact infeasibility witness')
        r.save('LP/infeasible_problem.json', failure_lp)
        r.save('LP/farkas.json', farkas)
        return checked
    r.check('Farkas_positive_floor_zero_failure', impossible)

    def tamper():
        changed = (continuous[0]+1,)+continuous[1:]
        return (
            r.reject('bad_primal', lambda: verify_primal(lp, changed)),
            r.reject('bad_dual', lambda: verify_dual_lower(lp, (F(100),)+(F(0),)*6)),
            r.reject('missing_action', lambda: replace(model, kernels=model.kernels[:-1])),
            r.reject('bad_Farkas', lambda: verify_farkas(failure_lp, tuple(-v for v in farkas))))
    r.check('tampered_certificates_and_action_coverage', tamper)

    def fractional():
        rejected = r.reject('fractional_not_count16', lambda: count_policy_from_primal(model, lp, continuous))
        extracted = count_policy_from_primal(model, lp, grid)
        need(extracted == grid_policy, 'Integer ratio extraction must preserve every occupancy/slack')
        return dict(rejected=rejected, grid_policy=extracted)
    r.check('no_silent_count16_rounding', fractional)

    def public():
        table = public_actor_table(model, free['policy'])
        need(table.choose_counts(model.nodes[0].public_inputs, model.identity) == (1, 1, 1, 1, 12),
             'Only the complete known public observation selects a row')
        return dict(table=table, negatives=(
            r.reject('unknown_public_history', lambda: table.choose_counts(b'unknown', model.identity)),
            r.reject('wrong_model', lambda: table.choose_counts(model.nodes[0].public_inputs, '0'*64))),
            private_rewards_or_targets_in_table=False)
    r.check('public_actor_only_and_unknown_rejection', public)

    def immutable():
        return (
            r.reject('mutable_nodes', lambda: replace(model, nodes=list(model.nodes))),
            r.reject('mutable_count_words', lambda: CountPolicy(model.identity,
                ((model.nodes[0].state_id, [1, 1, 1, 1, 12]),))),
            r.reject('wrong_model_policy', lambda: project(two, free['policy'])),
            r.reject('double_fee', lambda: replace(model.terminals[0],
                reward=model.terminals[0].reward-model.terminals[0].fee)))
    r.check('immutable_deep_types_model_and_fee', immutable)

    words = source_words()
    fixture = load('posterior_fixture', POSTERIOR/'posterior_fixture.py',
                   words['posterior/posterior_fixture.py'])
    laws, files, audit = fixture.synthetic_laws()
    for name, raw in sorted(files.items()):
        r.output.write('full_fixture/'+name, raw)
    r.output.write('full_fixture/MOCK_AUDIT.json', audit)
    posterior = modules['posterior_constructor'].build_posterior(laws)
    mapped = from_posterior(posterior, modules)
    r.save('full_fixture/POSTERIOR.private.json', posterior.to_private_record())
    r.save('full_fixture/SOLVER_MODEL.private.json', mapped)
    def full_adapter():
        base = verify_original_projection(mapped)
        result = solve_floor_count(mapped, Constraints(F(0), (None,)*4), modules, required_ce_gap=GAP)
        need(len(mapped.nodes) == 18 and len(mapped.kernels) == 90 and len(mapped.terminals) == 584
             and result['status'] == 'feasible_certified_gap'
             and all((mass*8192).denominator == 1 for _key, mass in result['projection']['terminal_mass']),
             'Complete synthetic source schema reaches full count-policy DP without rounding kernels')
        return dict(baseline=base, result=result, archive_checkpoint_runtime_full_audit_mocked=True,
                    all_source_data_synthetic=True, new_neural_quality_result=False)
    r.check('full8tree_a237_solver_bridge', full_adapter)

    def coverage():
        masses = {a.mass for row in mapped.kernels for a in row.atoms}
        need(F(1, 3) in masses and F(1, 6) in masses
             and sum(len(row.atoms) for row in mapped.kernels) == 648,
             'Complete non-dyadic conditional atoms remain exact')
        rows = list(mapped.original_projection)
        eps = F(1, 1 << 30)
        rows[0] = (rows[0][0], rows[0][1]+eps)
        rows[1] = (rows[1][0], rows[1][1]-eps)
        forged = replace(mapped, original_projection=tuple(rows))
        outcome = r.reject('changed_original_leaf_mass', lambda: verify_original_projection(forged))
        fixture.helper_postcheck()
        return dict(complete_atoms=648, complete_terminal_leaves=584, posterior_nonbinary=True,
                    negative=outcome)
    r.check('all584_nondyadic_and_original_projection_binding', coverage)
    return fixture
