"""A fixed-dimensional 64-step synthetic training qualification, with full work counts."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

import tangent as tangent_module
from tangent import (MovingImplicit, Work, forward, json_value, local_jacobians,
                     nullspace, problem, source_manifest, train, update)
from fixed_upper import FixedUpperModel

HERE = Path(__file__).resolve().parent


def qualify(destination):
    start = time.perf_counter()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    setup = dict(cost_inverse_calls=0, cost_excess_evaluations=0)
    old_cost, old_excess = FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap
    def count_cost(self, *args, **kwargs):
        setup['cost_inverse_calls'] += 1
        return old_cost(self, *args, **kwargs)
    def count_excess(self, *args, **kwargs):
        setup['cost_excess_evaluations'] += 1
        return old_excess(self, *args, **kwargs)
    FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap = count_cost, count_excess
    try:
        operator = MovingImplicit()
    finally:
        FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap = old_cost, old_excess
    time_index = np.arange(1, protocol['time_steps'] + 1, dtype=float)
    inputs = np.column_stack((np.sin(.13*time_index), np.cos(.07*time_index)))
    goals = np.column_stack((.45 + .06*np.sin(.13*time_index) - .025*np.cos(.07*time_index),
                            .065 + .006*np.cos(.09*time_index)))
    task = problem(operator, inputs, protocol['initial_state'], protocol['head_rows'], goals,
                   retained_design=protocol['retained_design'])
    theta = np.asarray(protocol['initial_theta'])
    work, checks, rejections = Work(), {}, {}
    meter = dict(step_calls=0, completed_steps=0, successful_step_root_evaluations=0, pullback_calls=0)
    old_step, old_pullback = MovingImplicit.step, MovingImplicit.pullback
    def counted_step(self, *args, **kwargs):
        meter['step_calls'] += 1
        value = old_step(self, *args, **kwargs)
        meter['completed_steps'] += 1
        meter['successful_step_root_evaluations'] += value.function_evaluations
        return value
    def forbidden(*args, **kwargs):
        meter['pullback_calls'] += 1
        raise AssertionError('cell pullback is forbidden in the forward-tangent qualification')
    MovingImplicit.step, MovingImplicit.pullback = counted_step, forbidden
    try:
        training_start = time.perf_counter()
        fit = train(task, theta, work, iterations=protocol['iteration_budget'],
            damping=protocol['damping'], trust_radius=protocol['trust_radius'],
            armijo=protocol['armijo'], max_halvings=protocol['max_halvings'],
            min_improvement=protocol['min_improvement'])
        training_seconds = time.perf_counter() - training_start
        training_work = dict(roles=work.snapshot(), totals=work.totals(), root_accounting=work.root_accounting())
        initial, final = fit['initial'], fit['final']
        checks['fixed_dimension_long_horizon'] = inputs.shape == (64, 2) and theta.size == 6
        checks['actual_free_run_loss_decrease'] = final.loss < initial.loss - 1e-8
        checks['multiple_accepted_shared_updates'] = fit['accepted_updates'] >= 2
        accepted = [row for row in fit['history'] if row['accepted']]
        checks['all_accepted_updates_decrease'] = all(row['loss_after'] < row['loss_before'] for row in accepted)
        checks['four_free_parameters'] = all(row['free_parameters'] == 4 for row in fit['history'])
        checks['full_resolved_reduced_rank'] = all(row.get('jacobian_rank') == 4 for row in fit['history'])
        checks['finite_reduced_conditions'] = all(row.get('jacobian_condition') is not None
            and np.isfinite(row['jacobian_condition']) for row in fit['history'])
        checks['fixed_intercept_controls'] = np.array_equal(theta[-1], fit['theta'][-1])

        tangent = forward(task, fit['theta'], work, role='validation_tangent',
                          linearize=True, initial_tangents=True)
        checks['validation_replay_matches_final'] = np.array_equal(tangent.predictions, final.predictions)
        directions = dict(weights=np.cos(np.arange(6) + .2).reshape(3, 2),
                          initial=np.array([.7, -.3, .2]))
        h = protocol['finite_difference_step']
        finite, errors = {}, {}
        for route in ('weights', 'initial'):
            predictions = []
            for sign in (1., -1.):
                target = task if route == 'weights' else problem(operator, inputs,
                    task.initial + sign*h*directions[route], task.head, goals,
                    retained_design=task.retained_design)
                candidate = fit['theta'] + sign*h*directions[route] if route == 'weights' else fit['theta']
                predictions.append(forward(target, candidate, work, role='fd_' + route).predictions)
            finite[route] = (predictions[0] - predictions[1]) / (2*h)
            source = tangent.jacobian if route == 'weights' else tangent.initial_jacobian
            analytic = source @ directions[route].ravel()
            error = float(np.max(np.abs(finite[route] - analytic)) / max(1., np.max(np.abs(analytic))))
            errors[route] = error
            checks['finite_difference_' + route] = error < protocol['finite_difference_scaled_tolerance']

        # Independent diagnostic fault injection: remove one old-state coupling.
        faulty, values = directions['initial'].copy(), []
        for item, after in zip(inputs, tangent.states[1:]):
            raw = np.r_[item, 1.] @ fit['theta']
            a, _, observation, _ = local_jacobians(operator, after, raw)
            a[0, 1] = 0.
            faulty = a @ faulty
            values.append(task.head[:2].T @ observation @ faulty)
            work.add('faulted_tangent_validation', tangent_steps=1, tangent_columns=1, local_jacobians=1)
        faulty_error = float(np.max(np.abs(np.asarray(values) - finite['initial']))
                             / max(1., np.max(np.abs(finite['initial']))))
        checks['omitted_recovery_coupling_detected'] = faulty_error > 100 * protocol['finite_difference_scaled_tolerance']

        retained_task = problem(operator, np.zeros((16, 2)), task.initial, task.head,
                                np.zeros((16, 2)), retained_design=task.retained_design)
        retained_before = forward(retained_task, theta, work, role='retained_before')
        retained_after = forward(retained_task, fit['theta'], work, role='retained_after')
        drift = float(np.max(np.abs(retained_after.states - retained_before.states)))
        checks['retained_free_trajectory_unchanged'] = drift == 0.
        checks['retained_action_update_zero'] = np.max(abs(task.retained_design @ (fit['theta'] - theta))) == 0.

        changed = np.array(fit['theta'], copy=True)
        changed[0, 0] += .01
        nonfinite = np.array(fit['theta'], copy=True)
        nonfinite[0, 0] = np.nan
        before_rejections = meter['step_calls']
        for name, action in (
            ('stale_tangent', lambda: update(task, changed, tangent, work)),
            ('changed_task', lambda: update(problem(operator, inputs, task.initial, task.head, goals + .001,
                retained_design=task.retained_design), fit['theta'], tangent, work)),
            ('replaced_goals_stale_identity', lambda: update(replace(task, goals=task.goals + .001),
                fit['theta'], tangent, work)),
            ('replaced_inputs_stale_identity', lambda: update(replace(task, inputs=task.inputs + .001),
                fit['theta'], tangent, work)),
            ('replaced_initial_stale_identity', lambda: update(replace(task, initial=task.initial + np.array([.01, 0., 0.])),
                fit['theta'], tangent, work)),
            ('replaced_retained_stale_identity', lambda: update(replace(task, retained_design=task.retained_design + .001),
                fit['theta'], tangent, work)),
            ('nonfinite_unused_state_coordinate', lambda: local_jacobians(operator,
                [final.states[-1, 0], np.nan, final.states[-1, 2]], [0., 0.])),
            ('nonfinite_unused_raw_coordinate', lambda: local_jacobians(operator, final.states[-1], [np.nan, 0.])),
            ('modified_trace_loss', lambda: update(task, fit['theta'], replace(tangent, loss=tangent.loss + 1000.), work)),
            ('modified_trace_predictions', lambda: update(task, fit['theta'],
                replace(tangent, predictions=tangent.predictions + .01), work)),
            ('modified_trace_jacobian', lambda: update(task, fit['theta'],
                replace(tangent, jacobian=-tangent.jacobian), work)),
            ('nonfinite_weights', lambda: forward(task, nonfinite, work, role='invalid_weights')),
            ('nonfinite_goals', lambda: problem(operator, inputs, task.initial, task.head, np.full_like(goals, np.inf)))):
            try:
                action()
            except ValueError as error:
                rejections[name] = str(error)
                checks['reject_' + name] = True
            else:
                checks['reject_' + name] = False
        checks['invalid_requests_do_not_run_cells'] = meter['step_calls'] == before_rejections

        constant = problem(operator, inputs, task.initial, np.zeros_like(task.head), np.ones_like(goals),
                           retained_design=task.retained_design)
        no_tangent = forward(constant, theta, work, role='constant_head', linearize=True)
        no_step = update(constant, theta, no_tangent, work, role='constant_head')
        checks['no_descent_rejected'] = (not no_step['accepted'] and no_step['reason'] == 'no_descent'
            and not no_step['trials'] and np.array_equal(no_step['theta'], theta))
        # Construct an honestly bound but mathematically wrong linearization.
        # No modified Trace is manually re-signed to bypass the content guard.
        def wrong_observation(*args):
            a, b, observation, slope = local_jacobians(*args)
            return a, b, -observation, slope
        tangent_module.local_jacobians = wrong_observation
        try:
            wrong = forward(task, theta, work, role='wrong_sign_tangent', linearize=True)
        finally:
            tangent_module.local_jacobians = local_jacobians
        rejected = update(task, theta, wrong, work, trust_radius=.001, max_halvings=4, role='wrong_sign')
        checks['wrong_tangent_rejected_by_free_replay'] = (not rejected['accepted']
            and rejected['reason'] == 'no_acceptable_free_run_decrease'
            and all(row.get('actual_loss', 0) > initial.loss for row in rejected['trials'])
            and np.array_equal(rejected['theta'], theta))
        checks['no_pullback_calls'] = meter['pullback_calls'] == 0
        totals = work.totals()
        checks['independent_step_ledger_matches'] = all(totals[key] == meter[key]
            for key in ('step_calls', 'completed_steps', 'successful_step_root_evaluations'))
        checks['no_unmetered_failed_step_roots'] = totals['failed_steps'] == 0
        checks['training_columns_accounted'] = training_work['totals']['tangent_columns'] == 64*6*len(fit['history'])
        checks['nontrivial_model_setup_counted'] = setup['cost_inverse_calls'] == 4 and setup['cost_excess_evaluations'] > 0
    finally:
        MovingImplicit.step, MovingImplicit.pullback = old_step, old_pullback

    sources = dict(source_manifest())
    for name in ('qualify.py', 'PROTOCOL.json', 'THEORY.md', 'README.md'):
        path = HERE / name
        sources[str(path.relative_to(HERE.parent))] = hashlib.sha256(path.read_bytes()).hexdigest()
    np.savez_compressed(destination / 'TRAJECTORIES.npz', inputs=inputs, goals=goals,
        initial_theta=theta, final_theta=fit['theta'], initial_states=initial.states,
        final_states=final.states, initial_predictions=initial.predictions, final_predictions=final.predictions,
        weight_jacobian=tangent.jacobian, initial_jacobian=tangent.initial_jacobian,
        finite_weights=finite['weights'], finite_initial=finite['initial'],
        retained_before=retained_before.states, retained_after=retained_after.states)
    result = dict(schema='hepta.hcsn.forward-tangent.qualification.v1', passed=all(checks.values()),
        checks={key: bool(value) for key, value in checks.items()}, source_identities=sources,
        environment=dict(python=platform.python_version(), numpy=np.__version__),
        protocol=protocol, operator=operator.configuration(),
        actual=dict(loss_before=initial.loss, loss_after=final.loss, accepted_updates=fit['accepted_updates'],
            initial_theta=theta, final_theta=fit['theta'], retained_state_drift=drift,
            minimum_root_slope=tangent.minimum_root_slope, maximum_root_residual=tangent.maximum_root_residual),
        history=fit['history'], finite_difference_scaled_errors=errors, faulty_tangent_scaled_error=faulty_error,
        no_descent=dict(reason=no_step['reason'], rank=no_step['jacobian_rank']),
        wrong_tangent_free_replay=rejected, rejections=rejections,
        work=dict(model_setup=setup, training=training_work, all_roles=work.snapshot(), totals=work.totals(),
                  independent_meter=meter, root_accounting=work.root_accounting(), training_seconds=training_seconds,
                  scope='all cell-step calls, successful-step reported root evaluations, propagated tangent columns and explicit linear solves; failed-step internal roots unknown when present; no speed comparison'),
        scope=dict(real_dataset_examples=0, time_steps=64, residual_coordinates=128,
            parameter_coordinates=6, free_coordinates=4, fixed_input_dimensions=2,
            algorithm='analytic forward-mode sensitivities plus damped Gauss-Newton and true replay Armijo',
            retention='fixed-input action nullspace; retained free trajectory measured separately, not replayed in every update',
            adoption='stateless returned suggestion; no shared-store or persistent atomic admission',
            content_binding='Problem and Trace content digests catch stale or changed data; not authentication against forged Python objects',
            excludes=['gradient-free training', 'first forward-differentiation method', 'exact arbitrary trajectory realization',
                      'speed advantage', 'generalization advantage', 'deep or multimodal model result']),
        elapsed_seconds=time.perf_counter() - start)
    result = json_value(result)
    (destination / 'QUALIFICATION.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(passed=result['passed'], checks=len(checks), elapsed_seconds=result['elapsed_seconds'],
        actual=result['actual'], finite_differences=errors, work=work.totals())))
    if not result['passed']:
        raise AssertionError('failed checks: ' + ', '.join(key for key, value in checks.items() if not value))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    qualify(parser.parse_args().out)
