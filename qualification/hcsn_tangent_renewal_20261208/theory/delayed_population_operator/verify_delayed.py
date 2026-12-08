"""Predeclared local checks of the complete positive-delay state/gradient map."""
import argparse
import time

import numpy as np

import delayed_finite_volume as op
from experiment import (DIRECTORY, PROTOCOL, make_case, add_parameters,
                        boundary_trajectory, save_receipt, source_identity)


def maximum_state_difference(a, b):
    return max(float(np.max(np.abs(getattr(a, name)-getattr(b, name))))
               for name in ('active', 'refractory', 'coordinate', 'flux_history'))


def validation():
    started = time.perf_counter()
    grid, initial, learner, teacher, steps, initial_info = make_case()
    g = grid.population
    rng = np.random.default_rng(PROTOCOL['validation']['random_seed'])
    tangent = op.State(.04*initial.active*rng.normal(size=initial.active.shape),
                       .04*initial.refractory*rng.normal(size=initial.refractory.shape),
                       .05*rng.normal(size=initial.coordinate.shape),
                       .04*initial.flux_history*rng.normal(size=initial.flux_history.shape))
    dp = op.ParameterTangent(.03*rng.normal(size=teacher.diffusion.shape),
                             .04*rng.normal(size=teacher.controller_time.shape),
                             .05*rng.normal(size=teacher.baseline.shape),
                             .05*rng.normal(size=teacher.weights.shape),
                             .05*rng.normal(size=teacher.boundary_weights.shape))
    forcing = np.zeros((steps, teacher.units))
    forcing_direction = .03*rng.normal(size=forcing.shape)
    final_bar = op.State(rng.normal(size=initial.active.shape),
                        rng.normal(size=initial.refractory.shape),
                        rng.normal(size=initial.coordinate.shape),
                        rng.normal(size=initial.flux_history.shape))
    emissions_bar = rng.normal(size=(steps, teacher.units))
    local_bars = []
    for n in range(steps):
        bar = op.State.zeros_like(initial)
        if n % 11 == 0:
            bar.coordinate = .2*rng.normal(size=bar.coordinate.shape)
            bar.flux_history = .1*rng.normal(size=bar.flux_history.shape)
            bar.active = .1*rng.normal(size=bar.active.shape)
        local_bars.append(bar)

    current, direction = initial, tangent
    emissions, emission_directions, tape = [], [], []
    local_direction = 0.
    for n in range(steps):
        current, emitted, direction, de, cache = op.step_jvp(
            current, direction, teacher, dp, grid, forcing[n], forcing_direction[n])
        emissions.append(emitted)
        emission_directions.append(de)
        tape.append(cache)
        local_direction += op.dot_state(local_bars[n], direction)
    emissions = np.asarray(emissions)
    emission_directions = np.asarray(emission_directions)
    forward_direction = (op.dot_state(final_bar, direction)
                         + np.sum(emissions_bar*emission_directions)+local_direction)
    state_bar, parameter_bar, forcing_bar = op.rollout_vjp(
        tape, grid, final_bar, emissions_bar, local_bars)
    reverse_direction = (op.dot_state(state_bar, tangent)
                         + op.fv.dot_parameters(parameter_bar, dp)
                         + np.sum(forcing_bar*forcing_direction))
    duality_relative = abs(forward_direction-reverse_direction)/max(1., abs(forward_direction))

    def evaluate_scalar(start_state, parameters, inputs):
        final, emitted, local_tape = op.rollout(start_state, parameters, grid, steps,
                                               inputs, retain_tape=True)
        scalar = op.dot_state(final_bar, final)+np.sum(emissions_bar*emitted)
        scalar += sum(op.dot_state(bar, c.new) for bar, c in zip(local_bars, local_tape))
        return scalar, final, emitted

    finite_differences = []
    for epsilon in PROTOCOL['validation']['joint_directional_fd_steps']:
        plus = evaluate_scalar(op.add_states(initial, tangent, epsilon),
                               add_parameters(teacher, dp, epsilon),
                               forcing+epsilon*forcing_direction)
        minus = evaluate_scalar(op.add_states(initial, tangent, -epsilon),
                                add_parameters(teacher, dp, -epsilon),
                                forcing-epsilon*forcing_direction)
        central = (plus[0]-minus[0])/(2*epsilon)
        central_state = op.add_states(plus[1], minus[1], -1.)
        for name in ('active', 'refractory', 'coordinate', 'flux_history'):
            setattr(central_state, name, getattr(central_state, name)/(2*epsilon))
        finite_differences.append({
            'epsilon': epsilon, 'central_scalar': float(central),
            'analytic_scalar': float(forward_direction),
            'scalar_absolute_error': float(abs(central-forward_direction)),
            'all_final_state_components_max_error': maximum_state_difference(central_state, direction),
            'emissions_max_error': float(np.max(np.abs(
                (plus[2]-minus[2])/(2*epsilon)-emission_directions)))})

    states = [initial, *[c.new for c in tape]]
    mass_error = max(float(np.max(np.abs(state.mass()-1.))) for state in states)
    minimum_mass = min(float(min(state.active.min(), state.refractory.min())) for state in states)
    boundaries = np.vstack([op.fv.boundary_from_coordinate(state.coordinate, g)[0]
                            for state in states])
    guard_gap = float(min(np.min(boundaries-g.lower_guard), np.min(g.upper_guard-boundaries)))

    # Causal interface perturbation. History is fixed, not retuned to the new p0.
    causal_direction = op.State.zeros_like(initial)
    causal_direction.active[0, 0] = 1.
    causal_direction.active[0, 1] = -1.
    amplitude = float(initial.active[0, 0]*.1)
    perturbed = op.add_states(initial, causal_direction, amplitude)
    exact_state, altered_state, causal_tangent = initial, perturbed, causal_direction
    causal_records = []
    zero_dp = op.ParameterTangent.zeros(teacher)
    for n in range(grid.transmission_steps+1):
        exact_state, _, causal_tangent, _, _ = op.step_jvp(
            exact_state, causal_tangent, teacher, zero_dp, grid)
        altered_state, _, _ = op.step(altered_state, teacher, grid)
        b_exact, mobility = op.fv.boundary_from_coordinate(exact_state.coordinate, g)
        b_altered, _ = op.fv.boundary_from_coordinate(altered_state.coordinate, g)
        causal_records.append({'update': n+1,
            'boundary_max_difference': float(np.max(np.abs(b_altered-b_exact))),
            'boundary_jvp_max_absolute': float(np.max(np.abs(mobility*causal_tangent.coordinate)))})

    stationary = []
    fixed_boundary = np.asarray(PROTOCOL['parameters']['initial_boundary'])
    for delay_steps in (1, grid.transmission_steps):
        fixed_grid = op.Grid(g, delay_steps)
        core, information = op.fv.stationary_state(fixed_boundary, teacher, g)
        fixed_p = op.Parameters(teacher.diffusion, teacher.controller_time,
                                information['controller_baseline'], teacher.weights,
                                teacher.boundary_weights)
        fixed_initial = op.State(core.active, core.refractory, core.coordinate,
                                 np.repeat(information['rate'][:, None], delay_steps, axis=1))
        final, emitted, _ = op.rollout(fixed_initial, fixed_p, fixed_grid, steps)
        stationary.append({'K': delay_steps,
            'state_max_change': maximum_state_difference(final, fixed_initial),
            'emitted_rate_max_change': float(np.max(np.abs(emitted/g.dt-information['rate']))),
            'rate': information['rate'].tolist()})

    # K=1 exercises overlapping shift/insertion and oldest-slot adjoints.
    one_grid = op.Grid(g, 1)
    one_state = op.State(initial.active, initial.refractory, initial.coordinate,
                         initial.flux_history[:, :1])
    one_tangent = op.State(tangent.active, tangent.refractory, tangent.coordinate,
                           tangent.flux_history[:, :1])
    one_bar = op.State(final_bar.active, final_bar.refractory, final_bar.coordinate,
                       final_bar.flux_history[:, :1])
    _, _, one_direction, one_emission_direction, one_cache = op.step_jvp(
        one_state, one_tangent, teacher, dp, one_grid, forcing[0], forcing_direction[0])
    one_old_bar, one_p_bar, one_f_bar = op.step_vjp(one_cache, one_grid, one_bar, emissions_bar[0])
    one_lhs = op.dot_state(one_bar, one_direction)+np.dot(emissions_bar[0], one_emission_direction)
    one_rhs = (op.dot_state(one_old_bar, one_tangent)+op.fv.dot_parameters(one_p_bar, dp)
               +np.dot(one_f_bar, forcing_direction[0]))

    reference_unchanged = source_identity(['verify_delayed.py'])
    gates = {
        'mass_conservation': mass_error < PROTOCOL['validation']['mass_absolute_gate'],
        'nonnegative_active_and_refractory_mass': minimum_mass >= 0,
        'strict_open_guard': guard_gap > 0,
        'joint_central_finite_difference': all(max(row['scalar_absolute_error'],
            row['all_final_state_components_max_error'], row['emissions_max_error'])
            < PROTOCOL['validation']['joint_fd_absolute_gate'] for row in finite_differences),
        'joint_jvp_vjp': duality_relative < PROTOCOL['validation']['jvp_vjp_relative_gate'],
        'K1_jvp_vjp': abs(one_lhs-one_rhs)/max(1., abs(one_lhs)) < 2e-10,
        'strict_zero_boundary_effect_through_K_updates': all(
            row['boundary_max_difference'] == 0. and row['boundary_jvp_max_absolute'] == 0.
            for row in causal_records[:-1]),
        'boundary_effect_appears_at_update_K_plus_one': (
            causal_records[-1]['boundary_max_difference'] > 0.
            and causal_records[-1]['boundary_jvp_max_absolute'] > 0.),
        'same_discrete_fixed_point_for_positive_transmission_delays': all(
            max(row['state_max_change'], row['emitted_rate_max_change']) < 2e-11
            for row in stationary),
        'more_than_two_refractory_and_ten_transmission_periods': (
            steps*g.dt/g.delay > 2 and steps*g.dt/grid.transmission_delay > 10)}
    return {'scope': PROTOCOL['scope'], 'gates': {key: bool(value) for key, value in gates.items()},
            'all_gates_passed': bool(all(gates.values())),
            'initial_mass': initial.mass().tolist(),
            'initial_continuum_rate': initial_info['rate'].tolist(),
            'initial_numerical_flux': initial_info['initial_flux'].tolist(),
            'fixed_baseline': learner.baseline.tolist(),
            'horizon': steps*g.dt, 'refractory_periods': steps*g.dt/g.delay,
            'transmission_periods': steps*g.dt/grid.transmission_delay,
            'mass_max_absolute_error': mass_error, 'minimum_active_or_age_mass': minimum_mass,
            'minimum_guard_gap': guard_gap,
            'joint_gradient': {'forward': float(forward_direction), 'reverse': float(reverse_direction),
                               'relative_duality_error': float(duality_relative),
                               'finite_differences': finite_differences,
                               'covers': ['initial active mass', 'initial age mass', 'initial q',
                                          'initial delayed history', 'D', 'tau', 'baseline',
                                          'all W entries', 'all B entries', 'all forcing times',
                                          'post-step states/history', 'emitted mass']},
            'K1_duality_absolute_error': float(abs(one_lhs-one_rhs)),
            'causal_test': {'perturbation_amplitude': amplitude, 'updates': causal_records,
                'scope': 'History-state interface perturbation, not a claim of continuum initial-corner compatibility for the perturbed state.'},
            'discrete_stationary_checks': stationary,
            'source_sha256': reference_unchanged, 'wall_seconds': time.perf_counter()-started}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(DIRECTORY/'VALIDATION.json'))
    arguments = parser.parse_args()
    result = validation()
    save_receipt(arguments.output, result)
    print({'all_gates_passed': result['all_gates_passed'], 'gates': result['gates'],
           'wall_seconds': result['wall_seconds']})
