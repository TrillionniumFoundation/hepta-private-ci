"""Deterministic stability qualification; no datasets, fitting, or GPU work."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np
import mpmath as mp
from contraction import (DirectTargetPhase, assess, bounded_rows, cascade_bound,
    channel_bounds, endpoint, field_intervals, interval, json_value,
    validate_configuration, run_validated, upper as rational_upper)
from network import MovingNetwork

HERE = Path(__file__).resolve().parent
BASE = HERE.parent


def qualify(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    source_paths = [HERE/'contraction.py', HERE/'qualify.py', HERE/'THEORY.md',
        BASE/'fixed_upper_cost_20261222/fixed_upper.py',
        BASE/'fixed_upper_moving_phase_20261222/moving.py',
        BASE/'fixed_upper_geometry_20261222/geometry.py',
        BASE/'fixed_upper_moving_network_20261222/direct_target.py',
        BASE/'fixed_upper_moving_network_20261222/network.py']
    identities = {str(p.relative_to(BASE)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in source_paths}
    original = DirectTargetPhase()
    stable = replace(original, risk_weight=1.)
    report, original_report = assess(stable), assess(original)
    assert report['continuous_full_pass'] and report['full_cell_pass']
    assert not original_report['continuous_pass'] and not original_report['rk4_pass']
    assert channel_bounds(stable, 120) == report['bounds']
    metric = np.asarray(report['metric'], dtype=float)
    transform = np.linalg.cholesky(metric).T
    inverse_transform = np.linalg.inv(transform)
    boundary_weight = float(report['boundary_weight'])
    qcell = float(report['cell_factor'])
    def norm(delta):
        return float(np.linalg.norm(transform@np.asarray(delta)[:2])+boundary_weight*abs(delta[2]))
    def jacobian(phase, step):
        return np.stack([phase.pullback(step, terminal=np.eye(3)[i])['state'] for i in range(3)])
    def operator_upper(jac):
        first = np.linalg.norm(transform@jac[:2, :2]@inverse_transform, 2)
        second = np.linalg.norm(transform@jac[:2, 2])/boundary_weight+abs(jac[2, 2])
        return float(max(first, second))
    lower, upper = stable.boundary_box
    controls = np.array([[.4+1.6*np.sin(.07*n),
        lower+(upper-lower)*(1+np.sin(.11*n))/2] for n in range(128)])
    initial_a, initial_b = np.array([-1., .3, lower]), np.array([2., -.1, upper])
    first, second = stable.run(initial_a, controls), stable.run(initial_b, controls)
    differences = np.array([norm(x-y) for x, y in zip(first.states, second.states)])
    step_ratios = differences[1:]/differences[:-1]
    product_jacobian = np.eye(3)
    operator_bounds = []
    for step in first.steps:
        jac = jacobian(stable, step)
        operator_bounds.append(operator_upper(jac))
        product_jacobian = jac@product_jacobian
    seed = np.array([.7, -.2, .3])
    pullback = stable.vjp(first, terminal=seed)['initial']
    chain_error = float(np.max(np.abs(pullback-product_jacobian.T@seed)))
    finite = np.empty((3, 3))
    center = np.array([-.2, .1, (lower+upper)/2])
    for index in range(3):
        displacement = np.eye(3)[index]*2e-6
        plus = stable.run(center+displacement, controls).states[-1]
        minus = stable.run(center-displacement, controls).states[-1]
        finite[:, index] = (plus-minus)/4e-6
    center_sequence = stable.run(center, controls)
    analytic = np.stack([stable.vjp(center_sequence, terminal=np.eye(3)[i])['initial']
                         for i in range(3)])
    fd_error = float(np.max(np.abs(finite-analytic)))
    assert max(step_ratios) <= qcell+2e-12
    assert max(operator_bounds) <= qcell+2e-12
    assert operator_upper(product_jacobian) <= qcell**len(controls)+2e-12
    assert chain_error < 2e-12 and fd_error < 2e-7
    fields = field_intervals(original, -.5, 0.)
    a = (-interval(original.damping)-interval(original.restoring)*fields['call_x']
         -interval(original.risk_weight)*fields['risk_x'])
    trace = a-interval(original.epsilon)*interval(original.gamma)
    determinant = interval(original.epsilon)*(1-interval(original.gamma)*a)
    assert endpoint(trace, 0) > 0 and endpoint(determinant, 0) > 0
    old_jac = original.continuous_state_jacobian([0., 0., -.5])
    call, risk, *_ = original.channels(0., -.5)
    unstable_original = dict(state=[0., 0., -.5], drive=float(call+original.risk_weight*risk),
        trace_interval=str(trace), determinant_interval=str(determinant),
        maximum_real_eigenvalue=float(np.max(np.linalg.eigvals(old_jac).real)))
    # Continuous contraction does not imply contraction of the large RK4 step.
    coarse = replace(stable, dt=12., substeps=2)
    old_guard = MovingNetwork(phase=coarse).configuration()['linear_step']['spectral_radius']
    state = np.array([1.5, 1.5, -.3])
    call, risk, *_ = coarse.channels(state[0], state[2])
    drive = coarse.damping*state[0]+coarse.restoring*call+coarse.risk_weight*risk+state[1]
    step = coarse.step(state, [drive, state[2]])
    discrete = jacobian(coarse, step)
    radius = float(np.max(np.abs(np.linalg.eigvals(discrete))))
    fields = field_intervals(coarse, -.3, 1.5)
    a = -interval(coarse.damping)-fields['call_x']-fields['risk_x']
    tr = a-interval(coarse.epsilon)*interval(coarse.gamma)
    det = interval(coarse.epsilon)*(1-interval(coarse.gamma)*a)
    lam = (tr-mp.iv.sqrt(tr*tr-4*det))/2
    z = 6*lam
    multiplier = (1+z+z*z/2+z**3/6+z**4/24)**2
    assert endpoint(multiplier, 0) > 1 and old_guard < 1 and radius > 1
    coarse_report = assess(coarse)
    assert coarse_report['continuous_full_pass'] and not coarse_report['rk4_pass']
    coarse_witness = dict(state=state.tolist(), drive=float(drive),
        equilibrium_rounding_residual=float(np.max(np.abs(step.after-state))),
        continuous_eigenvalues=np.linalg.eigvals(coarse.continuous_state_jacobian(state)).real.tolist(),
        old_linear_decomposition_radius=old_guard, actual_discrete_radius=radius,
        unstable_exact_equilibrium_multiplier_interval=str(multiplier))
    rng = np.random.default_rng(20261227)
    net = MovingNetwork(phase=stable)
    parameters = dict(U=[], V=[], bias=[], offset=[])
    for width in net.message_sizes:
        parameters['U'].append(bounded_rows(rng.normal(size=(2, width))))
        parameters['V'].append(bounded_rows(rng.normal(size=(2, width))))
        parameters['bias'].append(np.array([.7, .9]))
        parameters['offset'].append(np.array([.1, -.2]))
    budget = cascade_bound(stable, report, parameters)
    receipt = validate_configuration(net, parameters)
    assert budget['passed'] and receipt['factor'] == budget['factor']
    excessive = {key: ([1000*x for x in values] if key in ('U', 'V') else values)
                 for key, values in parameters.items()}
    rejected_budget = cascade_bound(stable, report, excessive)
    assert not rejected_budget['passed']
    a_states = tuple(np.array([[-.6, .2, lower], [.5, -.1, upper]]) for _ in net.sizes)
    b_states = tuple(np.array([[.8, -.3, upper], [1.9, .2, lower]]) for _ in net.sizes)
    inputs = np.array([[np.sin(.13*n), np.cos(.09*n)] for n in range(64)])
    seq_a = run_validated(net, parameters, receipt, a_states, inputs)
    seq_b = run_validated(net, parameters, receipt, b_states, inputs)
    network_distances = np.array([max(norm(seq_a.states[l][n, c]-seq_b.states[l][n, c])
        for l in range(2) for c in range(2)) for n in range(65)])
    network_ratios = network_distances[1:]/network_distances[:-1]
    assert max(network_ratios) <= float(budget['factor'])+2e-12
    rejections = []
    for name, action in (
        ('changed_parameters', lambda: run_validated(net, excessive, receipt, a_states, inputs)),
        ('excessive_budget', lambda: validate_configuration(net, excessive)),
        ('changed_clock', lambda: run_validated(MovingNetwork(phase=coarse), parameters,
                                               receipt, a_states, inputs)),
        ('coarse_step', lambda: validate_configuration(MovingNetwork(phase=coarse), parameters)),
        ('default_oscillator', lambda: validate_configuration(MovingNetwork(), parameters)),
        ('unrepresented_division', lambda: assess(replace(stable, substeps=3)))):
        try:
            action()
        except ValueError:
            rejections.append(name)
        else:
            raise AssertionError(f'{name} must reject')
    for name, value, side in (
        ('nan_interval_endpoint', mp.iv.mpf('nan'), 1),
        ('infinite_upper_endpoint', mp.iv.mpf([1, mp.inf]), 1),
        ('infinite_lower_endpoint', mp.iv.mpf([-mp.inf, -1]), 0)):
        try:
            rational_upper(value) if side == 1 else endpoint(value, side)
        except ArithmeticError:
            rejections.append(name)
        else:
            raise AssertionError(f'{name} must reject before rational conversion')
    np.savez_compressed(destination/'TRAJECTORIES.npz', controls=controls,
        first_states=first.states, second_states=second.states, distances=differences,
        operator_bounds=operator_bounds, product_jacobian=product_jacobian,
        finite_difference=finite, analytic_jacobian=analytic, network_inputs=inputs,
        network_first=np.asarray(seq_a.states), network_second=np.asarray(seq_b.states),
        network_distances=network_distances)
    result = dict(schema='hepta.hcsn.moving-contraction.v1', source_identities=identities,
        model=stable.configuration(), interval_backend=dict(name='mpmath.iv', version=mp.__version__,
            field_bound_precisions=[80, 120], matrix_arithmetic='exact Fraction'),
        environment=dict(python=platform.python_version(), numpy=np.__version__, platform=platform.platform()),
        stable=report, original=original_report, coarse=coarse_report,
        original_instability=unstable_original, coarse_instability=coarse_witness,
        actual=dict(cell_steps_per_trajectory=128, maximum_pair_step_ratio=float(max(step_ratios)),
            maximum_actual_jacobian_norm_bound=max(operator_bounds),
            initial_to_final_jacobian_norm_bound=operator_upper(product_jacobian),
            predicted_initial_to_final_bound=qcell**128, reverse_chain_error=chain_error,
            long_horizon_fd_error=fd_error, network_steps=64,
            network_maximum_pair_step_ratio=float(max(network_ratios))),
        network_budget=budget, large_weight_budget=rejected_budget, rejections=rejections,
        scope='conditional global incremental stability of a stable encoder subclass; no autonomous limit-cycle or task-quality claim',
        wall_seconds=time.perf_counter()-start, passed=True)
    result = json_value(result)
    (destination/'QUALIFICATION.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(passed=True, wall_seconds=result['wall_seconds'],
        cell_factor=qcell, network_factor=float(budget['factor']), fd_error=fd_error,
        original_maximum_real_eigenvalue=unstable_original['maximum_real_eigenvalue'],
        coarse_discrete_radius=radius)))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    qualify(parser.parse_args().out)
