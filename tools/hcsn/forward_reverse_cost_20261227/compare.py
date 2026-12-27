"""Frozen-task forward/reverse gradient and projected-GD cost comparison."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import time

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
PARENT = BASE / 'forward_tangent_edit_20261227'
sys.path.insert(0, str(PARENT))
import tangent
from tangent import MovingImplicit, check_problem, checked, frozen, json_value, problem
from fixed_upper import FixedUpperModel
from moving import MovingPhase
from geometry import MarginRiskGeometry

COUNTERS = ('rollouts', 'step_calls', 'completed_steps', 'failed_steps',
    'successful_step_root_evaluations', 'local_jacobians', 'tangent_steps',
    'tangent_columns', 'vjp_calls', 'gradient_evaluations', 'loss_evaluations',
    'candidate_replays', 'retained_replays', 'projections', 'svd_calls')


@dataclass
class Work:
    roles: dict = field(default_factory=dict)

    def add(self, role, **increments):
        row = self.roles.setdefault(role, dict.fromkeys(COUNTERS, 0))
        for name, value in increments.items():
            if name not in COUNTERS or not isinstance(value, int) or value < 0:
                raise ValueError('nonnegative integer work increment required')
            row[name] += value

    def totals(self, prefix=''):
        return {name: sum(row[name] for role, row in self.roles.items() if role.startswith(prefix))
                for name in COUNTERS}


class Meter:
    """Independent counters at the frozen method entry points; no source edits."""
    def __init__(self):
        self.role = 'unscoped'
        self.roles = {}

    def add(self, name, value=1):
        row = self.roles.setdefault(self.role, {})
        row[name] = row.get(name, 0) + value

    @contextmanager
    def scope(self, role):
        old = self.role
        self.role = role
        try:
            yield
        finally:
            self.role = old

    def __enter__(self):
        self.originals = (MovingImplicit.step, MovingImplicit.pullback, MovingPhase.channels,
            tangent.local_jacobians, FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap)
        step, pullback, channels, local, cost, excess = self.originals

        def counted_step(operator, *args, **kwargs):
            self.add('step_calls')
            try:
                result = step(operator, *args, **kwargs)
            except Exception:
                self.add('failed_steps')
                raise
            self.add('completed_steps')
            self.add('successful_step_root_evaluations', result.function_evaluations)
            return result

        def counted_pullback(operator, *args, **kwargs):
            if not self.role.startswith('reverse/'):
                raise AssertionError('pullback outside the reverse route')
            self.add('vjp_calls')
            return pullback(operator, *args, **kwargs)

        def counted_channels(operator, *args, **kwargs):
            self.add('channel_calls')
            return channels(operator, *args, **kwargs)

        def counted_local(*args, **kwargs):
            if not self.role.startswith('forward/'):
                raise AssertionError('forward Jacobian outside the forward route')
            self.add('local_jacobians')
            return local(*args, **kwargs)

        def counted_cost(operator, *args, **kwargs):
            self.add('cost_inverse_calls')
            return cost(operator, *args, **kwargs)

        def counted_excess(operator, *args, **kwargs):
            self.add('cost_excess_evaluations')
            return excess(operator, *args, **kwargs)

        MovingImplicit.step, MovingImplicit.pullback = counted_step, counted_pullback
        MovingPhase.channels, tangent.local_jacobians = counted_channels, counted_local
        FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap = counted_cost, counted_excess
        return self

    def __exit__(self, *args):
        (MovingImplicit.step, MovingImplicit.pullback, MovingPhase.channels,
         tangent.local_jacobians, FixedUpperModel.solve_cost,
         FixedUpperModel.cost_excess_from_gap) = self.originals

    def totals(self, prefix=''):
        names = set().union(*(row.keys() for row in self.roles.values()))
        return {name: sum(row.get(name, 0) for role, row in self.roles.items() if role.startswith(prefix))
                for name in sorted(names)}


def rollout(task, theta, work, meter, role, *, candidate=False, retained=False):
    start = time.perf_counter()
    check_problem(task)
    theta = checked(theta, (3, 2), 'six shared parameters')
    work.add(role, rollouts=1, candidate_replays=int(candidate), retained_replays=int(retained))
    state, states, predictions, steps, rows, raw_values = task.initial, [task.initial], [], [], [], []
    with meter.scope(role):
        for item in task.inputs:
            row = np.r_[item, 1.]
            raw = row @ theta
            control = task.operator.raw_control(raw)
            work.add(role, step_calls=1)
            try:
                step = task.operator.step(state, control)
            except Exception:
                work.add(role, failed_steps=1)
                raise
            work.add(role, completed_steps=1,
                     successful_step_root_evaluations=int(step.function_evaluations))
            state = step.after
            states.append(state)
            predictions.append(step.observation.value[[2, 1]] @ task.head[:2] + task.head[2])
            steps.append(step)
            rows.append(row)
            raw_values.append(raw)
    predictions = checked(predictions, task.goals.shape, 'actual predictions')
    residual = predictions - task.goals
    loss = float(np.sum(residual * residual))
    if not math.isfinite(loss):
        raise ArithmeticError('finite actual SSE required')
    work.add(role, loss_evaluations=1)
    check_problem(task)
    return dict(states=frozen(states), predictions=predictions, residual=frozen(residual),
        loss=loss, steps=tuple(steps), rows=frozen(rows), raw=frozen(raw_values),
        forward_seconds=time.perf_counter() - start)


def evaluate(route, task, theta, work, meter, role):
    if route not in ('forward', 'reverse') or not role.startswith(route + '/'):
        raise ValueError('declared derivative route required')
    start = time.perf_counter()
    actual = rollout(task, theta, work, meter, role + '/forward')
    work.add(role, gradient_evaluations=1)
    derivative_start = time.perf_counter()
    gradient = np.zeros((3, 2))
    with meter.scope(role + '/derivative'):
        if route == 'forward':
            sensitivity = np.zeros((3, 6))
            for step, row, raw, residual in zip(actual['steps'], actual['rows'], actual['raw'], actual['residual']):
                a, b, observation, _ = tangent.local_jacobians(task.operator, step.after, raw)
                sensitivity = a @ sensitivity + b @ np.kron(row, np.eye(2))
                output_jacobian = task.head[:2].T @ observation @ sensitivity
                gradient += (output_jacobian.T @ (2 * residual)).reshape(3, 2)
                work.add(role + '/derivative', local_jacobians=1, tangent_steps=1, tangent_columns=6)
        else:
            state_bar = np.zeros(3)
            lo, hi = task.operator.phase.boundary_box
            for step, row, raw, residual in reversed(tuple(zip(
                    actual['steps'], actual['rows'], actual['raw'], actual['residual']))):
                pair_bar = task.head[:2] @ (2 * residual)
                output_bar = np.array([0., pair_bar[1], pair_bar[0], 0.])
                back = task.operator.pullback(step, terminal=state_bar, output=output_bar)
                exponential = math.exp(-abs(float(raw[1])))
                target_slope = (hi - lo) * exponential / (1 + exponential)**2
                raw_bar = np.array([back['control'][0], back['control'][1] * target_slope])
                gradient += np.outer(row, raw_bar)
                state_bar = back['state']
                work.add(role + '/derivative', vjp_calls=1)
    derivative_seconds = time.perf_counter() - derivative_start
    gradient = checked(gradient, (3, 2), 'SSE gradient')
    return dict(actual=actual, gradient=gradient, total_seconds=time.perf_counter() - start,
                forward_seconds=actual['forward_seconds'], derivative_seconds=derivative_seconds)


def optimize(route, task, theta, q, protocol, work, meter):
    start = time.perf_counter()
    options = protocol['optimization']
    theta = checked(theta, (3, 2), 'initial parameters')
    retained_task = problem(task.operator, np.zeros((16, 2)), task.initial, task.head,
        np.zeros((16, task.goals.shape[1])), retained_design=task.retained_design)
    retained_before = rollout(retained_task, theta, work, meter, route + '/train/retained_before', retained=True)
    weights, losses, history, gradients = [theta], [], [], []
    for iteration in range(options['update_budget']):
        baseline = evaluate(route, task, theta, work, meter, route + '/train/gradient/' + str(iteration))
        before = baseline['actual']['loss']
        gradient = baseline['gradient'].ravel()
        direction = -q @ (q.T @ gradient)
        work.add(route + '/train/linear_algebra', projections=1)
        slope = float(gradient @ direction)
        if not np.isfinite(direction).all() or not math.isfinite(slope):
            raise ArithmeticError('finite projected gradient required')
        row = dict(iteration=iteration, loss_before=before, loss_after=before,
            gradient=baseline['gradient'], direction=frozen(direction.reshape(3, 2)),
            slope=slope, accepted=False, trials=[], gradient_seconds=baseline['total_seconds'])
        losses.append(before)
        gradients.append(baseline['gradient'])
        required = max(options['min_improvement'], 64*np.finfo(float).eps*max(1., before))
        if slope < 0:
            for attempt in range(options['max_halvings'] + 1):
                alpha = options['initial_alpha'] * 2. ** (-attempt)
                candidate = theta + alpha * direction.reshape(3, 2)
                try:
                    actual = rollout(task, candidate, work, meter,
                        route + '/train/candidate/' + str(iteration), candidate=True)
                except (ValueError, ArithmeticError) as error:
                    row['trials'].append(dict(alpha=alpha, accepted=False, error=str(error)))
                    continue
                accepted = (actual['loss'] <= before + options['armijo']*alpha*slope
                            and before - actual['loss'] > required)
                row['trials'].append(dict(alpha=alpha, accepted=bool(accepted), loss=actual['loss']))
                if accepted:
                    theta = frozen(candidate)
                    row.update(accepted=True, alpha=alpha, loss_after=actual['loss'])
                    break
        history.append(row)
        if not row['accepted']:
            break
        weights.append(theta)
    final = rollout(task, theta, work, meter, route + '/train/final')
    retained_after = rollout(retained_task, theta, work, meter, route + '/train/retained_after', retained=True)
    losses.append(final['loss'])
    return dict(theta=theta, weights=frozen(weights), losses=frozen(losses), gradients=frozen(gradients),
        history=history, final=final, retained_before=retained_before, retained_after=retained_after,
        retained_drift=float(np.max(np.abs(retained_before['states'] - retained_after['states']))),
        elapsed_seconds=time.perf_counter() - start)


def scaled_error(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return None
    return float(np.max(np.abs(a - b), initial=0.) / max(1., np.max(np.abs(a), initial=0.),
                                                          np.max(np.abs(b), initial=0.)))


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def qualify(destination):
    start = time.perf_counter()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    parent_path, arrays_path = BASE / protocol['parent_qualification'], BASE / protocol['parent_arrays']
    if (file_hash(parent_path) != protocol['parent_qualification_sha256']
            or file_hash(arrays_path) != protocol['parent_arrays_sha256']):
        raise ValueError('frozen parent evidence changed')
    parent = json.loads(parent_path.read_text())
    if not parent['passed'] or not all(parent['checks'].values()):
        raise ValueError('passing frozen parent qualification required')
    bindings = dict(parent['source_identities'])
    for name, expected in bindings.items():
        if file_hash(BASE / name) != expected:
            raise ValueError('changed parent source: ' + name)
    for path in (Path(__file__).resolve(), HERE / 'PROTOCOL.json', parent_path, arrays_path):
        bindings[str(path.relative_to(BASE))] = file_hash(path)
    module_paths = {cls.__name__: str(Path(inspect.getfile(cls)).resolve().relative_to(BASE))
                    for cls in (MovingImplicit, MovingPhase, MarginRiskGeometry, FixedUpperModel)}
    arrays = np.load(arrays_path, allow_pickle=False)
    inputs, goals, initial_theta = arrays['inputs'], arrays['goals'], arrays['initial_theta']
    parent_protocol = parent['protocol']
    work, checks, records, samples, fits = Work(), {}, [], {'forward': [], 'reverse': []}, {}
    checks['imported_modules_match_frozen_sources'] = module_paths == {
        'MovingImplicit': 'fixed_upper_moving_implicit_edit_20261222/implicit.py',
        'MovingPhase': 'fixed_upper_moving_phase_20261222/moving.py',
        'MarginRiskGeometry': 'fixed_upper_geometry_20261222/geometry.py',
        'FixedUpperModel': 'fixed_upper_cost_20261222/fixed_upper.py'}
    with Meter() as meter:
        with meter.scope('common/model_setup'):
            setup_start = time.perf_counter()
            operator = MovingImplicit()
            setup_seconds = time.perf_counter() - setup_start
        task = problem(operator, inputs, parent_protocol['initial_state'], parent_protocol['head_rows'], goals,
                       retained_design=parent_protocol['retained_design'])
        q, q_info = tangent.nullspace(task, work, 'common/nullspace')
        checks['frozen_task_dimensions'] = inputs.shape == (64, 2) and goals.shape == (64, 2) and initial_theta.shape == (3, 2)
        checks['same_four_dimensional_retained_subspace'] = q_info['free_parameters'] == 4 and np.array_equal(
            task.retained_design @ initial_theta, np.asarray(parent_protocol['retained_design']) @ initial_theta)
        checks['orthonormal_retained_nullspace'] = (np.max(abs(q.T @ q - np.eye(4))) < 1e-14
            and np.max(abs(np.kron(task.retained_design, np.eye(2)) @ q)) == 0.)
        warmups = {}
        for route in ('forward', 'reverse'):
            for index in range(protocol['warmup_evaluations_per_route']):
                warmups[route] = evaluate(route, task, initial_theta, work, meter, route + '/warmup/' + str(index))
        gradient_errors, prediction_errors = [], []
        for index in range(protocol['timed_gradient_pairs']):
            order = ('forward', 'reverse') if index % 2 == 0 else ('reverse', 'forward')
            pair = {}
            for route in order:
                pair[route] = evaluate(route, task, initial_theta, work, meter, route + '/timed/' + str(index))
                sample = {name: pair[route][name] for name in ('total_seconds', 'forward_seconds', 'derivative_seconds')}
                sample.update(pair=index, route=route, loss=pair[route]['actual']['loss'], gradient=pair[route]['gradient'])
                records.append(sample)
                samples[route].append(sample)
            gradient_errors.append(scaled_error(pair['forward']['gradient'], pair['reverse']['gradient']))
            prediction_errors.append(scaled_error(pair['forward']['actual']['predictions'], pair['reverse']['actual']['predictions']))
        checks['same_baseline_predictions'] = max(prediction_errors) == 0.
        checks['baseline_matches_frozen_parent'] = np.array_equal(warmups['forward']['actual']['predictions'], arrays['initial_predictions'])
        checks['same_SSE_gradients'] = max(gradient_errors) < protocol['gradient_scaled_tolerance']
        for route in protocol['optimization']['route_order']:
            fits[route] = optimize(route, task, initial_theta, q, protocol, work, meter)
        differences = {name: scaled_error(fits['forward'][name], fits['reverse'][name])
                       for name in ('weights', 'losses', 'gradients')}
        differences['directions'] = scaled_error([row['direction'] for row in fits['forward']['history']],
                                                [row['direction'] for row in fits['reverse']['history']])
        differences['final_states'] = scaled_error(fits['forward']['final']['states'], fits['reverse']['final']['states'])
        differences['final_predictions'] = scaled_error(fits['forward']['final']['predictions'], fits['reverse']['final']['predictions'])
        checks['same_optimization_trajectory'] = all(value is not None and value < protocol['trajectory_scaled_tolerance']
                                                    for value in differences.values())
        def decisions(fit):
            return [(row['accepted'], [(trial['alpha'], trial['accepted']) for trial in row['trials']]) for row in fit['history']]
        checks['same_Armijo_decisions'] = decisions(fits['forward']) == decisions(fits['reverse'])
        trial_losses = {route: [trial.get('loss', None) for row in fit['history'] for trial in row['trials']]
                        for route, fit in fits.items()}
        trial_error = (scaled_error(trial_losses['forward'], trial_losses['reverse'])
                       if all(value is not None for values in trial_losses.values() for value in values) else None)
        differences['all_trial_losses'] = trial_error
        checks['same_all_candidate_losses'] = trial_error is not None and trial_error < protocol['trajectory_scaled_tolerance']
        checks['fixed_three_updates_executed'] = all(len(fit['history']) == 3 and all(row['accepted'] for row in fit['history']) for fit in fits.values())
        checks['all_accepted_actual_losses_decrease'] = all(row['loss_after'] < row['loss_before']
            for fit in fits.values() for row in fit['history'] if row['accepted'])
        checks['retained_trajectories_unchanged'] = all(fit['retained_drift'] == 0. for fit in fits.values())
        checks['retained_intercepts_unchanged'] = all(np.array_equal(fit['theta'][-1], initial_theta[-1]) for fit in fits.values())
        counted = ('step_calls', 'completed_steps', 'failed_steps', 'successful_step_root_evaluations', 'local_jacobians', 'vjp_calls')
        checks['independent_ledger_matches_every_role'] = all(
            work.roles.get(role, {}).get(name, 0) == meter.roles.get(role, {}).get(name, 0)
            for role in set(work.roles) | set(meter.roles) for name in counted)
        totals, observed = work.totals(), meter.totals()
        checks['no_failed_steps_with_unknown_internal_roots'] = totals['failed_steps'] == 0
        checks['channel_calls_accounted'] = observed.get('channel_calls', 0) == (
            totals['successful_step_root_evaluations'] + 3*totals['completed_steps'] + totals['local_jacobians'])
        checks['separate_derivative_routes'] = (work.totals('forward/')['vjp_calls'] == 0
            and work.totals('reverse/')['local_jacobians'] == 0
            and work.totals('forward/')['tangent_columns'] == 6*work.totals('forward/')['local_jacobians'])
        checks['setup_inversions_counted'] = observed.get('cost_inverse_calls') == 4 and observed.get('cost_excess_evaluations', 0) > 0
    checks['sources_unchanged_after_run'] = all(file_hash(BASE / name) == expected for name, expected in bindings.items())
    timing = {}
    for route in ('forward', 'reverse'):
        timing[route] = {name: dict(median=statistics.median(row[name] for row in samples[route]),
            minimum=min(row[name] for row in samples[route]), maximum=max(row[name] for row in samples[route]))
            for name in ('total_seconds', 'forward_seconds', 'derivative_seconds')}
    threadpools = []
    try:
        from threadpoolctl import threadpool_info
        threadpools = [{key: value for key, value in row.items() if key != 'filepath'} for row in threadpool_info()]
    except ImportError:
        pass
    clock = time.get_clock_info('perf_counter')
    np.savez_compressed(destination / 'TRAJECTORIES.npz', inputs=inputs, goals=goals, q=q,
        initial_theta=initial_theta, forward_weights=fits['forward']['weights'], reverse_weights=fits['reverse']['weights'],
        forward_losses=fits['forward']['losses'], reverse_losses=fits['reverse']['losses'],
        forward_gradients=fits['forward']['gradients'], reverse_gradients=fits['reverse']['gradients'],
        forward_states=fits['forward']['final']['states'], reverse_states=fits['reverse']['final']['states'],
        forward_predictions=fits['forward']['final']['predictions'], reverse_predictions=fits['reverse']['final']['predictions'],
        retained_before=fits['forward']['retained_before']['states'],
        retained_after_forward=fits['forward']['retained_after']['states'], retained_after_reverse=fits['reverse']['retained_after']['states'])
    result = dict(schema='hepta.hcsn.forward-reverse-cost.qualification.v1', passed=all(checks.values()),
        checks={name: bool(value) for name, value in checks.items()}, protocol=protocol,
        source_identities=bindings, imported_module_paths=module_paths,
        task_identity=task.identity, operator=operator.configuration(), retained_subspace=q_info,
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
            system=platform.system(), release=platform.release(), machine=platform.machine(),
            processor=platform.processor(), visible_cpu_count=os.cpu_count(), threadpools=threadpools,
            timer=dict(implementation=clock.implementation, monotonic=clock.monotonic, resolution=clock.resolution),
            scope='Existing local CPU, shared host, one process; no dedicated-core or frequency control'),
        gradient_scaled_errors=gradient_errors, trajectory_scaled_errors=differences,
        gradient_samples=records, warmup_samples={route: {name: value[name] for name in
            ('total_seconds', 'forward_seconds', 'derivative_seconds')} for route, value in warmups.items()},
        timing=dict(samples_per_route=protocol['timed_gradient_pairs'], summaries=timing,
            forward_over_reverse_median_total=timing['forward']['total_seconds']['median']/timing['reverse']['total_seconds']['median'],
            forward_over_reverse_median_derivative=timing['forward']['derivative_seconds']['median']/timing['reverse']['derivative_seconds']['median']),
        optimization={route: {name: fit[name] for name in ('theta', 'weights', 'losses', 'history', 'retained_drift', 'elapsed_seconds')}
                      for route, fit in fits.items()},
        work=dict(model_setup_seconds=setup_seconds, all_roles=work.roles, totals=totals,
            independent_roles=meter.roles, independent_totals=observed,
            per_route={route: work.totals(route + '/') for route in ('forward', 'reverse')},
            training_per_route={route: work.totals(route + '/train/') for route in ('forward', 'reverse')},
            root_accounting=dict(total_step_root_count_complete=totals['failed_steps'] == 0,
                unknown_failed_step_root_evaluations=0 if totals['failed_steps'] == 0 else None)),
        scope=dict(real_dataset_examples=0, task_count=1, sample_pairs=5, parameter_coordinates=6,
            free_coordinates=4, time_steps=64, common_full_step_tape=True,
            excludes=['intrinsic forward/reverse complexity bound', 'memory advantage', 'gradient-free training',
                'large-model or multimodal speed advantage', 'statistical performance claim']),
        elapsed_seconds=time.perf_counter() - start)
    result = json_value(result)
    (destination / 'QUALIFICATION.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(passed=result['passed'], checks=len(checks), timing=result['timing'],
        gradient_errors=gradient_errors, trajectory_errors=differences,
        loss_paths={route: fit['losses'].tolist() for route, fit in fits.items()}, work=totals,
        elapsed_seconds=result['elapsed_seconds'])))
    if not result['passed']:
        raise AssertionError('failed checks: ' + ', '.join(name for name, value in checks.items() if not value))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    qualify(parser.parse_args().out)
