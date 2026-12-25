"""Qualify actual-boundary depth/time composition; no training or data fitting."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

import numpy as np
from stack import BoundaryStack, State

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SOURCE_NAMES = (
    'fixed_upper_cost_20261222/fixed_upper.py',
    'fixed_upper_cost_20261222/coupled.py',
    'fixed_upper_temporal_20261222/temporal.py',
    'fixed_upper_closed_loop_20261222/closed_loop.py',
    'fixed_upper_stack_20261222/stack.py',
    'fixed_upper_stack_20261222/qualify_stack.py',
)


def identities():
    return {name: hashlib.sha256((BASE/name).read_bytes()).hexdigest() for name in SOURCE_NAMES}


def flat_parameters(parameters):
    return np.concatenate([p[k].ravel() for p in parameters for k in sorted(p)])


def flat_states(states):
    return np.concatenate([np.r_[s.boundary, s.active, s.refractory] for layer in states for s in layer])


def flat_reverse(reverse):
    return np.r_[flat_parameters(reverse['parameters']), reverse['inputs'].ravel(), flat_states(reverse['initial'])]


def terminal_states(trace):
    return tuple(tuple(step.after for step in saved.steps[-1]) for saved in trace.layers)


def fixture(network):
    parameters = network.default_parameters()
    inputs = .45*np.sin(.4+.37*np.arange(8).reshape(4, 2))
    states = []
    for layer_index, layer in enumerate(network.layers):
        row = []
        for i, (cell, initial) in enumerate(zip(layer.cells, layer.initial)):
            a = 1+.2*np.sin(np.arange(cell.bins)+i+.3*layer_index)
            q = 1+.1*np.cos(np.arange(cell.ages)+i)
            row.append(State(initial.boundary, .75*a/a.sum(), .25*q/q.sum()))
        states.append(tuple(row))
    return parameters, inputs, tuple(states)


class Layout:
    def __init__(self, parameters, inputs, initial):
        self.parameters, self.inputs, self.initial = parameters, inputs, initial
        self.values = np.r_[flat_parameters(parameters), inputs.ravel(), flat_states(initial)]
        self.parameter_count = len(flat_parameters(parameters))
        self.input_count = inputs.size
        self.labels = []
        for i, p in enumerate(parameters):
            for key in sorted(p):
                self.labels.extend('parameter.%d.%s%s' % (i, key, index) for index in np.ndindex(p[key].shape))
        self.labels.extend('input%s' % (index,) for index in np.ndindex(inputs.shape))
        for i, layer in enumerate(initial):
            for j, state in enumerate(layer):
                for key in ('boundary', 'active', 'refractory'):
                    shape = np.asarray(getattr(state, key)).shape
                    self.labels.extend('initial.%d.%d.%s%s' % (i, j, key, index) for index in np.ndindex(shape))
        if len(self.labels) != len(self.values):
            raise AssertionError('coordinate label count mismatch')

    def unpack(self, vector):
        cursor = 0
        parameters = []
        for template in self.parameters:
            row = {}
            for key in sorted(template):
                size, shape = template[key].size, template[key].shape
                row[key] = vector[cursor:cursor+size].reshape(shape)
                cursor += size
            parameters.append(row)
        inputs = vector[cursor:cursor+self.input_count].reshape(self.inputs.shape)
        cursor += self.input_count
        initial = []
        for layer in self.initial:
            row = []
            for state in layer:
                n, m = len(state.active), len(state.refractory)
                row.append(State(float(vector[cursor]), vector[cursor+1:cursor+1+n],
                                 vector[cursor+1+n:cursor+1+n+m]))
                cursor += 1+n+m
            initial.append(tuple(row))
        if cursor != len(vector):
            raise AssertionError('unpack cursor mismatch')
        return tuple(parameters), inputs, tuple(initial)


class Ledger:
    def __init__(self):
        self.counts = dict(stack_forwards=0, stack_reverses=0, setup_scalar_inverse_calls=0,
                           scalar_inverse_calls=0, population_linear_solves=0, controller_iterations=0,
                           population_adjoint_solves=0, controller_adjoint_solves=0)
        self.extrema = {}

    def register(self, network):
        self.counts['setup_scalar_inverse_calls'] += sum(layer.controller.scalar_solves_total for layer in network.layers)
        return network

    def add(self, work):
        for key, value in work.items():
            if key in self.counts:
                self.counts[key] += value
            elif key.startswith('maximum_'):
                self.extrema[key] = max(self.extrema.get(key, 0.), value)

    def forward(self, network, parameters, inputs, initial):
        trace = network.run(inputs, parameters, initial=initial)
        self.counts['stack_forwards'] += 1
        for layer in trace.layers:
            self.add(layer.work)
        return trace

    def reverse(self, network, trace, seeds, terminal=None):
        obs, events, messages = seeds
        result = network.vjp(trace, observations=obs, events=events, messages=messages, terminal=terminal)
        self.counts['stack_reverses'] += 1
        for row in result['work']:
            self.add(row)
        return result


def seeds_for(trace, lower_message=False):
    obs = np.cos(.13+np.arange(trace.features.size).reshape(trace.features.shape))/7
    events = np.sin(.2+np.arange(trace.events.size).reshape(trace.events.shape))/5
    messages = [np.zeros_like(message) for message in trace.messages]
    messages[-1] = np.sin(.41+np.arange(messages[-1].size).reshape(messages[-1].shape))/6
    if lower_message:
        messages[0] = np.cos(.27+np.arange(messages[0].size).reshape(messages[0].shape))/13
    return obs, events, tuple(messages)


def loss(trace, seeds):
    observations, events, messages = seeds
    value = float(np.sum(trace.features*observations)+np.sum(trace.events*events)
                  +sum(np.sum(message*seed) for message, seed in zip(trace.messages, messages)))
    if not np.isfinite(value):
        raise ArithmeticError('nonfinite qualification loss')
    return value


def error_record(label, actual, expected):
    a, b = np.asarray(actual), np.asarray(expected)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise AssertionError(label+': shape/nonfinite comparison')
    return dict(label=label, maximum_absolute_error=float(np.max(np.abs(a-b), initial=0)),
                maximum_scaled_error=float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)), initial=0)))


def compare(label, actual, expected, tolerance=2e-11):
    record = error_record(label, actual, expected)
    if record['maximum_scaled_error'] > tolerance:
        raise AssertionError(str(record))
    return record


def check_messages(network, trace):
    result = []
    for i, (layer, saved, message, box) in enumerate(zip(network.layers, trace.layers, trace.messages, network.boxes)):
        boundary = np.array([[step.after.boundary for step in row] for row in saved.steps])
        target = np.array([equilibrium.fields.boundary for equilibrium in saved.equilibria])
        normalized = (boundary-box[0])/box[1]
        dual = saved.features.reshape(len(saved.inputs), 2*layer.n)
        expected = normalized if network.message == 'boundary' else dual if network.message == 'dual' else np.column_stack((normalized, dual))
        row = compare('message_layer_'+str(i), message, expected, tolerance=0)
        row['actual_target_boundary_gap'] = float(np.max(np.abs(boundary-target)))
        result.append(row)
    if not max(row['actual_target_boundary_gap'] for row in result) > 1e-7:
        raise AssertionError('fixture does not distinguish actual and target boundaries')
    return result


def sliced_seeds(seeds, selection):
    return seeds[0][selection], seeds[1][selection], tuple(seed[selection] for seed in seeds[2])


def streaming(network, parameters, inputs, initial, full, reverse, seeds, ledger):
    first = ledger.forward(network, parameters, inputs[:2], initial)
    second = ledger.forward(network, parameters, inputs[2:], terminal_states(first))
    checks = []
    for i, whole in enumerate(full.layers):
        for key in ('features', 'events'):
            checks.append(compare('stream.layer_%d.%s' % (i, key), getattr(whole, key),
                                  np.concatenate((getattr(first.layers[i], key), getattr(second.layers[i], key)))))
        checks.append(compare('stream.message_'+str(i), full.messages[i], np.concatenate((first.messages[i], second.messages[i]))))
    checks.append(compare('stream.final_state', flat_states(terminal_states(full)), flat_states(terminal_states(second))))
    tail = ledger.reverse(network, second, sliced_seeds(seeds, slice(2, None)))
    head = ledger.reverse(network, first, sliced_seeds(seeds, slice(None, 2)), terminal=tail['initial'])
    combined = tuple({key: a[key]+b[key] for key in a} for a, b in zip(head['parameters'], tail['parameters']))
    checks.append(compare('stream.parameter_gradient', flat_parameters(reverse['parameters']), flat_parameters(combined)))
    checks.append(compare('stream.input_gradient', reverse['inputs'], np.concatenate((head['inputs'], tail['inputs']))))
    checks.append(compare('stream.initial_gradient', flat_states(reverse['initial']), flat_states(head['initial'])))
    return dict(split=[2, 2], checks=checks,
                terminal_cotangent_l2=float(np.linalg.norm(flat_states(tail['initial']))),
                maximum_scaled_error=max(row['maximum_scaled_error'] for row in checks))


def trace_arrays(trace):
    arrays = [trace.features, trace.events, *trace.messages]
    for layer in trace.layers:
        arrays.extend([layer.inputs, layer.features, layer.events])
        arrays.extend(layer.parameters.values())
        for state in (*layer.initial, *(step.after for row in layer.steps for step in row)):
            arrays.extend((state.active, state.refractory))
    return arrays


def fingerprint(trace):
    digest = hashlib.sha256()
    for array in trace_arrays(trace):
        digest.update(str(array.shape).encode())
        digest.update(array.tobytes())
    return digest.hexdigest()


def snapshot_check(network, parameters, inputs, initial, baseline, reverse, seeds, ledger):
    owned_parameters = tuple({k: v.copy() for k, v in p.items()} for p in parameters)
    owned_inputs = inputs.copy()
    owned_initial = tuple(tuple(State(s.boundary, s.active.copy(), s.refractory.copy()) for s in row) for row in initial)
    saved = ledger.forward(network, owned_parameters, owned_inputs, owned_initial)
    before = fingerprint(saved)
    owned_inputs += .125
    for row in owned_parameters:
        for values in row.values():
            values += .035
    for row in owned_initial:
        for state in row:
            state.active[:] += .011
            state.refractory[:] += .005
    if fingerprint(saved) != before or before != fingerprint(baseline):
        raise AssertionError('trace aliases externally mutable input/parameter/state data')
    if not all(not value.flags.writeable for value in trace_arrays(saved)):
        raise AssertionError('retained snapshot array is writable')
    try:
        saved.layers[0].parameters['bias'] = np.zeros(3)
    except TypeError:
        mapping_readonly = True
    else:
        raise AssertionError('retained parameter mapping is mutable')
    repeated = ledger.reverse(network, saved, seeds)
    return dict(external_inputs_mutated=True, external_parameters_mutated=True, external_initial_mass_mutated=True,
                snapshots_unchanged=True, arrays_readonly=True, parameter_mapping_readonly=mapping_readonly,
                reverse=compare('snapshot.reverse', flat_reverse(reverse), flat_reverse(repeated)))


def rejection_checks(trace, ledger):
    rejected = []
    for name, options in (
        ('different_message', dict(message='dual')),
        ('different_depth', dict(depth=1)),
        ('different_input_width', dict(input_size=3)),
        ('different_grid', dict(bins=32)),
        ('different_delay_grid', dict(delay_bins=8)),
        ('different_relaxation', dict(relaxation=6.)),
    ):
        other = ledger.register(BoundaryStack(**options))
        try:
            other.vjp(trace)
        except ValueError as error:
            if 'different stack configuration' not in str(error):
                raise
            rejected.append(name)
        else:
            raise AssertionError('cross-configuration trace accepted: '+name)
    return rejected


def coordinate_checks(network, layout, seeds, reverse, ledger, output):
    analytic = flat_reverse(reverse)
    if analytic.shape != layout.values.shape:
        raise AssertionError('adjoint layout mismatch')
    for index, name in enumerate(layout.labels):
        step = 1e-5*(1+abs(layout.values[index]))
        plus, minus = layout.values.copy(), layout.values.copy()
        plus[index] += step
        minus[index] -= step
        high = loss(ledger.forward(network, *layout.unpack(plus)), seeds)
        low = loss(ledger.forward(network, *layout.unpack(minus)), seeds)
        finite = (high-low)/(2*step)
        error = abs(analytic[index]-finite)/(1+abs(analytic[index])+abs(finite))
        output.append(dict(coordinate=index, label=name, step=float(step), analytic=float(analytic[index]),
                           finite_difference=float(finite), scaled_error=float(error)))
        if (index+1) % 40 == 0 or index+1 == len(layout.labels):
            print(json.dumps(dict(stage='coordinate_checks', completed=index+1, total=len(layout.labels),
                                  maximum_scaled_error=max(row['scaled_error'] for row in output))), flush=True)
    if max(row['scaled_error'] for row in output) > 2e-7:
        raise AssertionError('coordinate gradient threshold exceeded')


def branch_checks(mode, ledger):
    network = ledger.register(BoundaryStack(message=mode))
    parameters, inputs, initial = fixture(network)
    layout = Layout(parameters, inputs, initial)
    baseline = ledger.forward(network, parameters, inputs, initial)
    seeds = seeds_for(baseline, lower_message=True)
    reverse = ledger.reverse(network, baseline, seeds)
    analytic = flat_reverse(reverse)
    rng = np.random.Generator(np.random.PCG64(202612220 if mode == 'dual' else 202612221))
    checks = []
    parameter_end, input_end = layout.parameter_count, layout.parameter_count+layout.input_count
    bottom_count = sum(v.size for v in parameters[0].values())
    for group, start, stop in (('bottom_parameters', 0, bottom_count), ('all_parameters', 0, parameter_end),
                               ('inputs', parameter_end, input_end), ('initial', input_end, len(analytic)),
                               ('all', 0, len(analytic))):
        direction = np.zeros_like(analytic)
        direction[start:stop] = rng.standard_normal(stop-start)
        direction /= np.linalg.norm(direction)
        exact = float(analytic@direction)
        for step in (1e-5, 5e-6):
            high = loss(ledger.forward(network, *layout.unpack(layout.values+step*direction)), seeds)
            low = loss(ledger.forward(network, *layout.unpack(layout.values-step*direction)), seeds)
            finite = (high-low)/(2*step)
            error = abs(exact-finite)/(1+abs(exact)+abs(finite))
            checks.append(dict(group=group, step=step, analytic=exact, finite_difference=float(finite), scaled_error=float(error)))
    if max(row['scaled_error'] for row in checks) > 2e-7:
        raise AssertionError(mode+' directional gradient threshold exceeded')
    return dict(message=mode, parameter_count=parameter_end, input_count=layout.input_count,
                initial_count=len(analytic)-input_end, loss=loss(baseline, seeds), message_checks=check_messages(network, baseline),
                bottom_parameter_gradient_l2=float(np.linalg.norm(flat_parameters((reverse['parameters'][0],)))),
                checks=checks, maximum_scaled_error=max(row['scaled_error'] for row in checks))


def run():
    started, cpu = time.perf_counter(), time.process_time()
    source_ids, ledger = identities(), Ledger()
    report = dict(schema='hepta.hcsn.fixed-H.boundary-stack.qualification.v1', passed=False,
                  source_sha256=source_ids, python=platform.python_version(), numpy=np.__version__,
                  coordinate_checks=[], branch_checks=[], training_performed=False)
    try:
        network = ledger.register(BoundaryStack())
        parameters, inputs, initial = fixture(network)
        layout = Layout(parameters, inputs, initial)
        counts = dict(parameters=layout.parameter_count, inputs=layout.input_count,
                      initial=len(layout.values)-layout.parameter_count-layout.input_count, total=len(layout.values))
        if counts != dict(parameters=114, inputs=8, initial=126, total=248):
            raise AssertionError('default coordinate contract changed: '+str(counts))
        report['fixture'] = dict(depth=2, message='boundary', cells_per_layer=3, bins=16, delay_bins=4,
            timesteps=4, input_size=2, dt=network.layers[0].dt, coordinate_counts=counts,
            mass_per_cell=[float(s.active.sum()+s.refractory.sum()) for row in initial for s in row],
            minimum_initial_active_mass=min(float(s.active.min()) for row in initial for s in row),
            minimum_initial_refractory_mass=min(float(s.refractory.min()) for row in initial for s in row))
        baseline = ledger.forward(network, parameters, inputs, initial)
        seeds = seeds_for(baseline)
        reverse = ledger.reverse(network, baseline, seeds)
        report['baseline'] = dict(loss=loss(baseline, seeds), forward=[saved.work for saved in baseline.layers],
                                  reverse=reverse['work'], message_checks=check_messages(network, baseline))
        bottom = reverse['parameters'][0]
        report['bottom_gradient'] = dict(l2=float(np.linalg.norm(flat_parameters((bottom,)))),
            per_parameter={key: dict(l2=float(np.linalg.norm(value)), maximum_absolute=float(np.max(np.abs(value))))
                           for key, value in bottom.items()})
        if not report['bottom_gradient']['l2'] > 1e-7:
            raise AssertionError('top-only loss does not establish a nonzero bottom parameter gradient')
        coordinate_checks(network, layout, seeds, reverse, ledger, report['coordinate_checks'])
        report['streaming'] = streaming(network, parameters, inputs, initial, baseline, reverse, seeds, ledger)
        report['snapshots'] = snapshot_check(network, parameters, inputs, initial, baseline, reverse, seeds, ledger)
        report['cross_configuration_rejections'] = rejection_checks(baseline, ledger)
        for mode in ('dual', 'boundary_dual'):
            report['branch_checks'].append(branch_checks(mode, ledger))
            print(json.dumps(dict(stage='message_branch', message=mode, passed=True)), flush=True)
        report['passed'] = True
    except Exception as error:
        report['error'] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    report['sources_unchanged'] = identities() == source_ids
    report['passed'] = report['passed'] and report['sources_unchanged']
    report.update(counts=ledger.counts, extrema=ledger.extrema,
        wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu,
        maximum_coordinate_scaled_error=max((row['scaled_error'] for row in report['coordinate_checks']), default=None),
        scope=['finite discrete model and its mathematical implicit derivatives',
               'initial coordinate tests include ambient positive-mass variations; no mass normalization applied',
               'top-only mixed Call/Risk, event, and actual-boundary loss for the 248-coordinate case',
               'dual branches additionally seed lower messages to exercise external-message cotangents',
               'streaming preserves every layer state and reconnects terminal state adjoints',
               'fixed clocks, physical constants, grids, and message normalization boxes',
               'no fitting, dataset use, speedup claim, or continuum convergence proof'])
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=HERE/'QUALIFICATION.json')
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('qualification evidence is not overwritten; select a fresh path')
    result = run()
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({key: result.get(key) for key in
                      ('passed', 'sources_unchanged', 'maximum_coordinate_scaled_error', 'wall_seconds', 'counts', 'error')}))
    raise SystemExit(0 if result['passed'] else 1)
