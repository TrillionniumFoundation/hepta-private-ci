"""One prespecified physically feasible target experiment; frozen optimizer reuse."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / 'forward_tangent_edit_20261227'))
from tangent import MovingImplicit, Work, forward, json_value, nullspace, problem, train
from moving import MovingPhase
from fixed_upper import FixedUpperModel


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Meter:
    """Independent accounting, with no unknown failed-root work recorded as zero."""
    keys = ('step_calls', 'completed_steps', 'failed_steps',
            'successful_step_root_evaluations', 'pullback_calls', 'channel_calls',
            'cost_inverse_calls', 'cost_excess_evaluations')

    def __init__(self, work, destination):
        self.role = 'setup'
        self.roles = defaultdict(lambda: dict.fromkeys(self.keys, 0))
        self.work, self.destination = work, destination

    def __enter__(self):
        self.originals = (MovingImplicit.step, MovingImplicit.pullback, MovingPhase.channels,
                          FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap)
        old_step, _, old_channels, old_cost, old_excess = self.originals
        def step(instance, *args, **kwargs):
            row = self.roles[self.role]
            row['step_calls'] += 1
            try:
                result = old_step(instance, *args, **kwargs)
            except Exception:
                row['failed_steps'] += 1
                raise
            row['completed_steps'] += 1
            row['successful_step_root_evaluations'] += int(result.function_evaluations)
            return result
        def pullback(*args, **kwargs):
            self.roles[self.role]['pullback_calls'] += 1
            raise AssertionError('No pullback is permitted in this forward-tangent experiment')
        def channels(instance, *args, **kwargs):
            self.roles[self.role]['channel_calls'] += 1
            return old_channels(instance, *args, **kwargs)
        def cost(instance, *args, **kwargs):
            self.roles[self.role]['cost_inverse_calls'] += 1
            return old_cost(instance, *args, **kwargs)
        def excess(instance, *args, **kwargs):
            self.roles[self.role]['cost_excess_evaluations'] += 1
            return old_excess(instance, *args, **kwargs)
        MovingImplicit.step, MovingImplicit.pullback = step, pullback
        MovingPhase.channels = channels
        FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap = cost, excess
        return self

    def __exit__(self, exception_type, exception, traceback_object):
        (MovingImplicit.step, MovingImplicit.pullback, MovingPhase.channels,
         FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap) = self.originals
        if exception_type is not None:
            partial = dict(roles=self.work.snapshot(), totals=self.work.totals(),
                root_accounting=self.work.root_accounting(), independent_roles=dict(self.roles),
                independent_totals=self.totals(), last_role=self.role)
            (self.destination / 'ABORTED_WORK.json').write_text(json.dumps(partial, indent=2)+'\n')

    def totals(self):
        return {key: sum(row[key] for row in self.roles.values()) for key in self.keys}


def construct_targets(operator, initial, inputs):
    """Explicit margin and held boundary, then causal inverse discrete dynamics."""
    phase, h = operator.phase, operator.h
    lo, hi = phase.boundary_box
    state = operator.state(initial)
    margin0 = float(state[0] - state[2])
    states, pairs, raw, targets, margins, reach, ranges = [state], [], [], [], [], [], []
    for t, item in enumerate(inputs, start=1):
        margin = margin0 + (-math.expm1(-t*h))*(.45+.06*item[0]-.025*item[1]-margin0)
        target = lo+(hi-lo)*(.5+.2*math.sin(.09*t))
        boundary = operator.boundary_endpoint(float(state[2]), target)
        x = boundary+margin
        recovery = (state[1]+h*phase.epsilon*x)/(1+h*phase.epsilon*phase.gamma)
        call, risk, *_ = phase.channels(float(x), boundary)
        drive = (x-state[0])/h+phase.damping*x+phase.restoring*call+phase.risk_weight*risk+recovery
        logit = math.log((target-lo)/(hi-target))
        endpoint_lo = operator.boundary_endpoint(float(state[2]), lo)
        endpoint_hi = operator.boundary_endpoint(float(state[2]), hi)
        reach.append([boundary-endpoint_lo, endpoint_hi-boundary])
        ranges.append([operator.geometry.at_margin(float(margin), lo).risk,
                       operator.geometry.at_margin(float(margin), hi).risk])
        state = operator.state([x, recovery, boundary])
        states.append(state)
        pairs.append([margin, risk])
        raw.append([drive, logit])
        targets.append(target)
        margins.append(margin)
    return {key: np.asarray(value, dtype=float) for key, value in dict(states=states,
        goals=pairs, raw=raw, targets=targets, margins=margins, reachability_gaps=reach,
        static_risk_bounds=ranges).items()}


def physical_replay(operator, initial, raw_controls, work):
    """Actual free recurrence: each solve consumes the preceding solved state."""
    role = 'physical_feasibility_replay'
    work.add(role, rollouts=1)
    state, states, predictions, residual = initial, [initial], [], 0.
    for raw in raw_controls:
        work.add(role, step_calls=1)
        try:
            step = operator.step(state, operator.raw_control(raw))
        except Exception:
            work.add(role, failed_steps=1)
            raise
        work.add(role, completed_steps=1, successful_step_root_evaluations=int(step.function_evaluations))
        state = step.after
        states.append(state)
        predictions.append(step.observation.value[[2, 1]])
        residual = max(residual, abs(step.root_residual), abs(step.recovery_residual),
                       abs(step.boundary_residual), float(np.max(np.abs(step.dynamic_residual))))
    return np.asarray(states), np.asarray(predictions), residual


def channel_losses(predictions, goals):
    values = np.sum((predictions-goals)**2, axis=0)
    return dict(margin=float(values[0]), Risk=float(values[1]), total=float(np.sum(values)))


def qualify(destination):
    start = time.perf_counter()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    parent_record, parent_arrays = (BASE / protocol[key] for key in ('parent_qualification', 'parent_arrays'))
    for path, key in ((parent_record, 'parent_qualification_sha256'), (parent_arrays, 'parent_arrays_sha256')):
        if file_hash(path) != protocol[key]:
            raise ValueError('Parent evidence changed: ' + str(path))
    parent = json.loads(parent_record.read_text())
    sources = dict(parent['source_identities'])
    if not all(file_hash(BASE / name) == digest for name, digest in sources.items()):
        raise ValueError('Frozen parent sources changed')
    for path in [HERE / name for name in ('run.py', 'PROTOCOL.json', 'THEORY.md', 'README.md')] + [parent_record, parent_arrays]:
        sources[str(path.relative_to(BASE))] = file_hash(path)
    with np.load(parent_arrays, allow_pickle=False) as arrays:
        inputs, theta = arrays['inputs'].copy(), arrays['initial_theta'].copy()
    checks, work = {}, Work()
    tolerance, count = protocol['numerical_tolerance'], protocol['time_steps']
    with Meter(work, destination) as meter:
        operator = MovingImplicit()
        initial = operator.state(protocol['initial_state'])
        meter.role = 'target_construction'
        planned = construct_targets(operator, initial, inputs)
        lo, hi = operator.phase.boundary_box
        goals = planned['goals']
        static_gaps = np.column_stack((goals[:, 1]-planned['static_risk_bounds'][:, 0],
                                      planned['static_risk_bounds'][:, 1]-goals[:, 1]))
        checks['targets_finite'] = all(np.isfinite(value).all() for value in planned.values())
        checks['prescribed_boundary_strict_interior'] = bool(np.all((planned['targets'] > lo) & (planned['targets'] < hi)))
        checks['every_endpoint_strictly_reachable'] = float(np.min(planned['reachability_gaps'])) > 0
        checks['every_target_inside_static_image'] = float(np.min(static_gaps)) > 0
        meter.role = 'physical_feasibility_replay'
        replay_states, replay_pairs, residual = physical_replay(operator, initial, planned['raw'], work)
        state_error = float(np.max(np.abs(replay_states-planned['states'])))
        pair_error = float(np.max(np.abs(replay_pairs-goals)))
        checks['actual_physical_free_replay_states'] = state_error <= tolerance
        checks['actual_physical_free_replay_outputs'] = pair_error <= tolerance
        checks['physical_replay_equation_residual'] = residual <= tolerance
        task = problem(operator, inputs, initial, protocol['head_rows'], goals,
                       retained_design=protocol['retained_design'])
        q, retained = nullspace(task, work, 'shared_range_diagnostic')
        design = np.column_stack((inputs, np.ones(count)))
        reduced = np.kron(design, np.eye(2)) @ q
        needed = (planned['raw']-design @ theta).ravel()
        work.add('shared_range_diagnostic', least_squares_solves=1)
        solution, _, rank, singular = np.linalg.lstsq(reduced, needed, rcond=None)
        control_residual = (needed-reduced @ solution).reshape(count, 2)
        normal = reduced.T @ control_residual.ravel()
        normal_scale = max(1., float(np.linalg.norm(reduced)*np.linalg.norm(control_residual)))
        shared = dict(retained_subspace=retained, design_shape=list(reduced.shape),
            design_rank=int(rank), design_singular_values=singular.tolist(),
            design_condition=float(singular[0]/singular[-1]) if rank == reduced.shape[1] else None,
            required_increment_l2=float(np.linalg.norm(needed)),
            raw_control_residual_l2=float(np.linalg.norm(control_residual)),
            raw_control_residual_max=float(np.max(np.abs(control_residual))),
            raw_residual_by_control_l2=np.linalg.norm(control_residual, axis=0).tolist(),
            scaled_normal_equation_residual=float(np.linalg.norm(normal)/normal_scale),
            diagnostic_solution_used_for_training=False,
            interpretation='Numerical distance of this unique required raw-control trajectory from the retained shared-control image; not an output-SSE lower bound or global optimum proof.')
        checks['shared_range_least_squares_resolved'] = shared['scaled_normal_equation_residual'] <= tolerance
        checks['same_initial_theta'] = np.array_equal(theta, np.asarray(protocol['initial_theta']))
        checks['same_fixed_dimension_budget'] = inputs.shape == (64, 2) and theta.size == 6 and q.shape == (6, 4)
        meter.role = 'training'
        before_work = work.totals()
        training_start = time.perf_counter()
        options = {key: value for key, value in protocol['optimization'].items() if key not in ('iteration_budget', 'reuse')}
        fit = train(task, theta, work, iterations=protocol['optimization']['iteration_budget'], **options)
        training_seconds = time.perf_counter()-training_start
        training_totals = {key: value-before_work[key] for key, value in work.totals().items()}
        before, after = fit['initial'], fit['final']
        before_loss, after_loss = channel_losses(before.predictions, goals), channel_losses(after.predictions, goals)
        checks['per_channel_sum_matches_actual_loss'] = max(abs(before_loss['total']-before.loss), abs(after_loss['total']-after.loss)) <= tolerance
        checks['accepted_updates_obey_decrease_gate'] = all(row['loss_after'] < row['loss_before'] for row in fit['history'] if row['accepted'])
        checks['final_actual_loss_does_not_increase'] = after.loss <= before.loss+tolerance
        checks['four_free_coordinates_throughout'] = all(row['free_parameters'] == 4 for row in fit['history'])
        checks['fixed_intercept_controls'] = np.array_equal(theta[-1], fit['theta'][-1])
        checks['full_training_column_accounting'] = training_totals['tangent_columns'] == count*6*len(fit['history'])
        retained_task = problem(operator, np.zeros((16, 2)), initial, task.head, np.zeros((16, 2)), retained_design=task.retained_design)
        meter.role = 'retention_replay'
        retained_before = forward(retained_task, theta, work, role='retained_before')
        retained_after = forward(retained_task, fit['theta'], work, role='retained_after')
        retention_drift = float(np.max(np.abs(retained_after.states-retained_before.states)))
        leakage = float(np.max(np.abs(task.retained_design @ (fit['theta']-theta))))
        checks['retained_action_exactly_unchanged'] = leakage == 0
        checks['retained_free_trajectory_exactly_unchanged'] = retention_drift == 0
        totals, independent = work.totals(), meter.totals()
        checks['independent_work_ledger_matches'] = all(totals[key] == independent[key] for key in ('step_calls', 'completed_steps', 'failed_steps', 'successful_step_root_evaluations'))
        checks['no_unknown_failed_step_roots'] = totals['failed_steps'] == 0
        checks['no_pullback_calls'] = independent['pullback_calls'] == 0
        checks['all_phase_channel_calls_accounted'] = independent['channel_calls'] == totals['successful_step_root_evaluations']+3*totals['completed_steps']+totals['local_jacobians']+count
        checks['model_setup_cost_accounted'] = independent['cost_inverse_calls'] == 4 and independent['cost_excess_evaluations'] > 0
    checks['source_identities_unchanged'] = all(file_hash(BASE / name) == digest for name, digest in sources.items())
    changes = {name: dict(before=before_loss[name], after=after_loss[name],
        difference=after_loss[name]-before_loss[name], improved=after_loss[name] < before_loss[name],
        worsened=after_loss[name] > before_loss[name]) for name in before_loss}
    np.savez_compressed(destination / 'TRAJECTORIES.npz', inputs=inputs, goals=goals,
        target_states=planned['states'], prescribed_target_boundaries=planned['targets'],
        prescribed_margins=planned['margins'], required_raw_controls=planned['raw'],
        static_risk_bounds=planned['static_risk_bounds'], physical_replay_states=replay_states,
        physical_replay_predictions=replay_pairs, shared_control_residual=control_residual,
        initial_theta=theta, final_theta=fit['theta'], initial_states=before.states,
        final_states=after.states, initial_predictions=before.predictions, final_predictions=after.predictions,
        retained_before=retained_before.states, retained_after=retained_after.states,
        actual_final_raw_controls=design @ fit['theta'])
    result = dict(schema='hepta.hcsn.feasible-target-control.qualification.v1', passed=all(checks.values()),
        pass_meaning='Protocol, reachability, replay and accounting checks; improvement of either channel is reported separately and is not required to retain this result.',
        checks={key: bool(value) for key, value in checks.items()}, source_identities=sources,
        environment=dict(python=platform.python_version(), numpy=np.__version__),
        protocol=protocol, operator=operator.configuration(), problem_identity=task.identity,
        physical_feasibility=dict(max_state_error=state_error, max_output_error=pair_error,
            max_equation_residual=residual, minimum_endpoint_reachability_gap=float(np.min(planned['reachability_gaps'])),
            minimum_static_image_gap=float(np.min(static_gaps)), minimum_target_boundary_gap=float(min(np.min(planned['targets']-lo), np.min(hi-planned['targets']))),
            required_raw_control_min=planned['raw'].min(axis=0).tolist(), required_raw_control_max=planned['raw'].max(axis=0).tolist()),
        shared_control_range=shared, channel_losses=changes, accepted_updates=fit['accepted_updates'],
        training_history=json_value(fit['history']), initial_theta=theta.tolist(), final_theta=fit['theta'].tolist(),
        retention=dict(zero_input_steps=16, state_drift=retention_drift, raw_action_leakage=leakage),
        training_work=dict(totals=training_totals, elapsed_seconds=training_seconds),
        complete_work=dict(roles=work.snapshot(), totals=totals, root_accounting=work.root_accounting(),
            independent_roles=dict(meter.roles), independent_totals=independent,
            analytic_target_channel_evaluations=count, geometry_endpoint_evaluations=2*count,
            elapsed_seconds=time.perf_counter()-start),
        artifacts=dict(trajectories_sha256=file_hash(destination / 'TRAJECTORIES.npz')),
        scope=['Synthetic adaptive follow-up with separately prespecified formulas; no real dataset.',
            'Physical per-time reachability and retained shared-control realizability are distinct.',
            'The unchanged optimizer uses analytic forward derivatives and damped Gauss-Newton; zero VJP does not mean zero gradient.',
            'Eight-step budget, actual free candidate replay, and separately measured retained trajectory; no speed or global optimum claim.',
            'All binary64 diagnostics include numerical root and rounding error; no new interval enclosure is asserted.'])
    (destination / 'QUALIFICATION.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    already_existed = args.out.exists()
    try:
        report = qualify(args.out)
    except Exception as error:
        if not already_existed and args.out.is_dir() and not (args.out / 'QUALIFICATION.json').exists():
            (args.out / 'FAILURE.json').write_text(json.dumps(dict(error=str(error), traceback=traceback.format_exc()), indent=2)+'\n')
        raise
    print(json.dumps(dict(passed=report['passed'], checks=len(report['checks']),
        channel_losses=report['channel_losses'], accepted_updates=report['accepted_updates'],
        shared_control_range=report['shared_control_range'], complete_work=report['complete_work']['totals']), indent=2))
