"""Saved multilevel trajectories, transient amplification, and VJP checks."""
import argparse
from dataclasses import asdict, replace
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np

from scaled import (DirectTargetPhase, MovingNetwork, scaled_factors, state_norm,
                    validate_configuration, run_validated, vjp_validated, source_manifest)
from contraction import json_value, validate_configuration as unscaled_validate

HERE = Path(__file__).resolve().parent


def flatten(values):
    return np.concatenate([np.asarray(value).ravel() for value in values])


def unflatten(values, sizes):
    offsets = np.cumsum([0, *(3 * n for n in sizes)])
    return tuple(np.asarray(values[offsets[i]:offsets[i + 1]]).reshape(n, 3)
                 for i, n in enumerate(sizes))


def difference(a, b):
    return tuple(x - y for x, y in zip(a, b))


def jacobian(network, step):
    dimension = 3 * sum(network.sizes)
    return np.stack([flatten(network.pullback(step,
        terminal=unflatten(row, network.sizes))['before']) for row in np.eye(dimension)])


def operator_upper(matrix, bound, *, weighted):
    """Block-row upper bound for the actual saved Jacobian's induced norm."""
    transform = np.linalg.cholesky(np.asarray(bound.metric, dtype=float)).T
    inverse = np.linalg.inv(transform)
    s = float(bound.boundary_weight)
    weights = [float(bound.weights[l]) if weighted else 1.
               for l, count in enumerate(bound.sizes) for _ in range(count)]
    rows = []
    for i, wi in enumerate(weights):
        total = 0.
        for j, wj in enumerate(weights):
            block = matrix[3*i:3*i+3, 3*j:3*j+3]
            phase = (np.linalg.norm(transform @ block[:2, :2] @ inverse, 2)
                     + s * np.linalg.norm(block[2, :2] @ inverse))
            boundary = np.linalg.norm(transform @ block[:2, 2]) / s + abs(block[2, 2])
            total += wi / wj * max(phase, boundary)
        rows.append(total)
    return float(max(rows))


def build_case():
    phase = replace(DirectTargetPhase(), risk_weight=1.)
    network = MovingNetwork(sizes=(1, 1, 1, 1), input_size=1, phase=phase)
    boundary = -.5
    call, risk, *_ = phase.channels(0., boundary)
    drive = phase.restoring * call + phase.risk_weight * risk
    lo, hi = phase.boundary_box
    logit = math.log((boundary - lo) / (hi - boundary))
    message = np.array([-boundary, risk])
    parameters = {key: [] for key in ('U', 'V', 'bias', 'offset')}
    for layer in range(len(network.sizes)):
        u = np.array([[.25]]) if layer == 0 else np.array([[20., 0.]])
        v = np.array([[.15]]) if layer == 0 else np.array([[.02, -.01]])
        baseline = np.zeros(1) if layer == 0 else message
        parameters['U'].append(u)
        parameters['V'].append(v)
        parameters['bias'].append(np.array([drive - float((u @ baseline)[0])]))
        parameters['offset'].append(np.array([logit - float((v @ baseline)[0])]))
    initial = tuple(np.array([[0., 0., boundary]]) for _ in network.sizes)
    return network, parameters, initial


def qualify(destination):
    start = time.perf_counter()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    network, parameters, initial = build_case()
    bound = validate_configuration(network, parameters)
    checks = {}
    checks['scaled_passes_unscaled_fails'] = bound.factor < 1 < bound.original_factor
    checks['exact_weight_inequalities'] = all(c <= bound.eta for c in bound.scaled_coupling)
    zero = scaled_factors(bound.cell_factor, (F(0), F(0)))
    checks['zero_coupling_has_unit_weights'] = zero['weights'] == (F(1),) * 3
    checks['single_layer_factor_is_cell_factor'] = scaled_factors(bound.cell_factor, ())['factor'] == bound.cell_factor
    inputs = np.zeros((64, 1))
    displaced = tuple(np.array(value, copy=True) for value in initial)
    displaced[0][0, 0] += 1e-6
    baseline = run_validated(network, parameters, bound, initial, inputs)
    perturbed = run_validated(network, parameters, bound, displaced, inputs)
    weighted, original = [], []
    for index in range(len(inputs) + 1):
        delta = tuple(b[index] - a[index] for a, b in zip(baseline.states, perturbed.states))
        weighted.append(state_norm(delta, bound))
        original.append(state_norm(delta, bound, weighted=False))
    weighted, original = np.asarray(weighted), np.asarray(original)
    ratios = weighted[1:] / weighted[:-1]
    checks['all_weighted_steps_contract'] = bool(np.max(ratios) <= float(bound.factor) + 2e-10)
    checks['actual_original_norm_transient'] = bool(original[1] / original[0] > 1.5
                                                   and np.max(original / original[0]) > 100)
    steps = np.arange(len(weighted))
    checks['original_conversion_bound'] = bool(np.all(original / original[0]
        <= float(bound.condition) * float(bound.factor) ** steps + 1e-8))
    dimension = 3 * sum(network.sizes)
    product = np.eye(dimension)
    actual_step_bounds = []
    for step in baseline.steps:
        matrix = jacobian(network, step)
        actual_step_bounds.append(operator_upper(matrix, bound, weighted=True))
        product = matrix @ product
    product_bound = operator_upper(product, bound, weighted=True)
    checks['actual_jacobian_bounds'] = max(actual_step_bounds) <= float(bound.factor) + 2e-10
    checks['actual_product_bound'] = product_bound <= float(bound.factor) ** len(inputs) + 2e-10
    terminal = unflatten(np.sin(np.arange(dimension) + .3), network.sizes)
    reverse = vjp_validated(network, baseline, bound, terminal=terminal)
    chain = product.T @ flatten(terminal)
    chain_error = float(np.max(np.abs(chain - flatten(reverse['initial']))) / max(1., np.max(abs(chain))))
    dual_ratio = state_norm(reverse['initial'], bound, dual=True) / state_norm(terminal, bound, dual=True)
    checks['reverse_chain_agrees'] = chain_error < 1e-11
    checks['terminal_dual_norm_bound'] = dual_ratio <= float(bound.factor) ** len(inputs) + 2e-10

    # A separate 12-step finite-difference comparison exercises every route in
    # the actual VJP: initial state, held inputs, and U/V/bias/offset weights.
    short_inputs = np.zeros((12, 1))
    short = run_validated(network, parameters, bound, initial, short_inputs)
    output_seed = np.cos(np.arange(short.outputs.size)).reshape(short.outputs.shape)
    bars = vjp_validated(network, short, bound, terminal=terminal, outputs=output_seed)
    rng = np.random.default_rng(20261228)
    state_direction = unflatten(rng.normal(size=dimension), network.sizes)
    input_direction = rng.normal(size=short_inputs.shape)
    parameter_direction = {key: tuple(rng.normal(size=value.shape) for value in values)
                           for key, values in parameters.items()}
    def objective(old, held, weights):
        sequence = network.run(old, held, weights)
        return float(np.sum(sequence.outputs * output_seed)
                     + flatten(tuple(s[-1] for s in sequence.states)) @ flatten(terminal))
    finite_differences = {}
    for route in ('initial', 'inputs', 'parameters'):
        values = []
        h = 2e-7
        for sign in (1., -1.):
            old = tuple(a + sign*h*d for a, d in zip(initial, state_direction)) if route == 'initial' else initial
            held = short_inputs + sign*h*input_direction if route == 'inputs' else short_inputs
            weights = ({key: tuple(a + sign*h*d for a, d in zip(parameters[key], parameter_direction[key]))
                        for key in parameters} if route == 'parameters' else parameters)
            values.append(objective(old, held, weights))
        finite = (values[0] - values[1]) / (2*h)
        if route == 'initial':
            analytic = float(flatten(bars['initial']) @ flatten(state_direction))
        elif route == 'inputs':
            analytic = float(np.sum(bars['inputs'] * input_direction))
        else:
            analytic = float(sum(np.sum(a*d) for key in parameters
                for a, d in zip(bars['parameters'][key], parameter_direction[key])))
        error = abs(finite - analytic) / max(1., abs(finite), abs(analytic))
        finite_differences[route] = dict(analytic=analytic, finite=finite, scaled_error=error)
        checks['vjp_finite_difference_' + route] = error < 2e-5

    changed = {key: tuple(np.array(value, copy=True) for value in values) for key, values in parameters.items()}
    changed['bias'][0][0] += .01
    class DifferentClock(MovingNetwork):
        pass
    rejections = {}
    actions = (
        ('old_unscaled_budget', lambda: unscaled_validate(network, parameters)),
        ('unchanged_layer_weights', lambda: validate_configuration(network, parameters, weights=(F(1),) * 4)),
        ('zero_layer_weight', lambda: validate_configuration(network, parameters, weights=(F(1), F(0), F(1), F(1)))),
        ('unrepresentable_layer_norm', lambda: validate_configuration(network, parameters,
            weights=tuple(F(1, 10**(400*l)) for l in range(4)))),
        ('stale_parameters', lambda: run_validated(network, changed, bound, initial, inputs)),
        ('changed_clock', lambda: run_validated(replace(network, phase=replace(network.phase, dt=.2)),
                                               parameters, bound, initial, inputs)),
        ('different_topology_class', lambda: validate_configuration(DifferentClock(
            sizes=network.sizes, input_size=network.input_size, phase=network.phase), parameters)),
        ('unqualified_oscillatory_cell', lambda: validate_configuration(replace(network,
            phase=DirectTargetPhase()), parameters)),
        ('continuous_but_coarse_rk4', lambda: validate_configuration(replace(network,
            phase=replace(network.phase, dt=12.)), parameters)),
    )
    for name, action in actions:
        try:
            action()
        except ValueError as error:
            rejections[name] = str(error)
            checks['reject_' + name] = True
        else:
            checks['reject_' + name] = False
    checks['unrepresentable_norm_has_explicit_reason'] = 'binary64' in rejections.get('unrepresentable_layer_norm', '')
    paths = [HERE / 'qualify.py', HERE / 'THEORY.md', HERE / 'README.md']
    sources = dict(source_manifest())
    sources.update({str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    np.savez_compressed(destination / 'TRAJECTORIES.npz', inputs=inputs,
        baseline=np.asarray(baseline.states), perturbed=np.asarray(perturbed.states),
        weighted_distances=weighted, original_distances=original,
        jacobian_product=product, actual_step_norm_upper=np.asarray(actual_step_bounds))
    result = dict(schema='hepta.hcsn.scaled-cascade.qualification.v1', passed=all(checks.values()),
        checks={key: bool(value) for key, value in checks.items()}, source_identities=sources,
        environment=dict(python=platform.python_version(), numpy=np.__version__),
        network=network.configuration(), bound=asdict(bound),
        actual=dict(macrosteps=len(inputs), maximum_weighted_step_ratio=float(np.max(ratios)),
            original_first_step_growth=float(original[1] / original[0]),
            original_maximum_amplification=float(np.max(original / original[0])),
            amplification_peak_step=int(np.argmax(original)),
            maximum_actual_jacobian_upper=max(actual_step_bounds), product_norm_upper=product_bound,
            reverse_chain_scaled_error=chain_error, terminal_dual_norm_ratio=dual_ratio),
        finite_differences=finite_differences, rejections=rejections,
        scope=dict(real_dataset_examples=0, trained_parameters=0, layers=4, cells_per_layer=1,
            comparison='same-input initial-state sensitivity in the finite frozen feedforward clock',
            excludes=['feedback stability', 'uniform condition number', 'absence of vanishing gradients',
                      'training-time advantage', 'task-quality advantage', 'full floating execution proof']),
        elapsed_seconds=time.perf_counter() - start)
    result = json_value(result)
    (destination / 'QUALIFICATION.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(passed=result['passed'], checks=len(checks), elapsed_seconds=result['elapsed_seconds'],
        weighted_factor=float(bound.factor), norm_condition=float(bound.condition), actual=result['actual'])))
    if not result['passed']:
        raise AssertionError('qualification failed: ' + ', '.join(key for key, value in checks.items() if not value))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    qualify(parser.parse_args().out)
