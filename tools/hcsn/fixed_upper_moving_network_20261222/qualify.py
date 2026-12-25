"""Synthetic moving-network oracle and full-coordinate VJP qualification; no fitting."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from collections.abc import Mapping
from dataclasses import fields, is_dataclass, replace
import hashlib
import json
from pathlib import Path
import platform
import time
from unittest.mock import patch
import numpy as np
import scipy
from network import MovingNetwork, KEYS, sigmoid
from moving import FixedUpperModel, MovingPhase

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCES = [HERE/'network.py', HERE/'direct_target.py', HERE/'qualify.py',
    ROOT/'fixed_upper_moving_phase_20261222/moving.py',
    ROOT/'fixed_upper_geometry_20261222/geometry.py',
    ROOT/'fixed_upper_cost_20261222/fixed_upper.py']


def identities():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}


def scaled(a, b):
    return float(np.max(np.abs(np.asarray(a)-b)/(1+np.abs(a)+np.abs(b)), initial=0.))


def qualify(output):
    start, cpu, hashes = time.perf_counter(), time.process_time(), identities()
    inverse_calls = []
    original_solve = FixedUpperModel.solve_cost
    def counted(model, cost):
        inverse_calls.append(float(cost))
        return original_solve(model, cost)
    with patch.object(FixedUpperModel, 'solve_cost', counted):
        net = MovingNetwork()
    constructor_inverses = len(inverse_calls)
    assert constructor_inverses == 4
    rng = np.random.Generator(np.random.PCG64(202612226))
    lo, hi = net.phase.boundary_box
    initial = []
    for layer in range(2):
        states = []
        for cell in range(2):
            b = lo+(hi-lo)*(.25+.15*cell+.2*layer)
            states.append([b+(.42+.08*cell)*(net.phase.model.upper-b), .03*(1+cell-layer), b])
        initial.append(np.array(states))
    cost_mode = MovingPhase(**{f.name: getattr(net.phase, f.name) for f in fields(MovingPhase) if f.init})
    oracle, retained = [], {}
    state_seed, observation_seed = rng.normal(size=3), rng.normal(size=4)
    for case, cost in enumerate((.2, .45, .8)):
        old = cost_mode.step(initial[0][0], [.4, cost])
        before_count = len(inverse_calls)
        with patch.object(FixedUpperModel, 'solve_cost', counted):
            direct = net.phase.step(old.before, [.4, old.target_boundary])
            direct_bar = net.phase.pullback(direct, terminal=state_seed, output=observation_seed)
        assert len(inverse_calls) == before_count
        old_bar = cost_mode.pullback(old, terminal=state_seed, output=observation_seed)
        names = ('after', 'stage_states', 'stage_rhs', 'stage_boundaries', 'stage_actual_costs',
                 'stage_x_slopes', 'stage_b_slopes', 'stage_q', 'stage_alpha')
        equal = all(np.array_equal(getattr(old, name), getattr(direct, name)) for name in names)
        assert equal and np.array_equal(old.observation.value, direct.observation.value)
        assert np.array_equal(old_bar['state'], direct_bar['state'])
        assert old_bar['control'][0] == direct_bar['control'][0]
        cost_chain_error = scaled(old_bar['control'][1],
                                  direct_bar['control'][1]*old.target_derivative)
        boundary_chain_error = scaled(direct_bar['control'][1],
                                      old_bar['control'][1]*direct.target_cost_slope)
        reciprocal_error = abs(old.target_derivative*direct.target_cost_slope-1)
        assert max(cost_chain_error, boundary_chain_error, reciprocal_error) < 2e-12
        oracle.append(dict(held_cost=cost, target=old.target_boundary,
            target_cost_metadata=direct.target_cost, bitwise_forward_equal=equal,
            cost_chain_scaled_error=cost_chain_error, boundary_chain_scaled_error=boundary_chain_error,
            reciprocal_error=reciprocal_error, direct_step_and_pullback_inverses=0))
        retained[f'oracle_old_after_{case}'] = old.after
        retained[f'oracle_direct_after_{case}'] = direct.after
        retained[f'oracle_old_control_bar_{case}'] = old_bar['control']
        retained[f'oracle_direct_control_bar_{case}'] = direct_bar['control']
        if case == 1:
            local_flat = np.r_[old.before, .4, old.target_boundary]
            local_exact = np.r_[direct_bar['state'], direct_bar['control']]
    def local_objective(value):
        step = net.phase.step(value[:3], value[3:])
        return float(step.after@state_seed+step.observation.value@observation_seed)
    local_fd = []
    for index in range(5):
        high, low = local_flat.copy(), local_flat.copy()
        high[index] += 2e-6
        low[index] -= 2e-6
        local_fd.append((local_objective(high)-local_objective(low))/4e-6)
    local_error = scaled(local_exact, np.array(local_fd))
    assert local_error < 2e-7
    retained.update(local_flat=local_flat, local_exact=local_exact, local_fd=np.array(local_fd))
    inputs = np.array([[.1, -.2], [.3, .1], [-.2, .25], [.05, -.1]])
    parameters = {key: [] for key in KEYS}
    for layer, width in enumerate(net.message_sizes):
        u, v = .08*rng.normal(size=(2, width)), .06*rng.normal(size=(2, width))
        message = (inputs[0] if layer == 0 else
            np.array([net.phase.observation(s).value[[2, 1]] for s in initial[layer-1]]).ravel())
        balance = []
        for state in initial[layer]:
            c, p = net.phase.observation(state).value[:2]
            balance.append(net.phase.damping*state[0]+net.phase.restoring*c+
                           net.phase.risk_weight*p+state[1])
        for key, value in (('U', u), ('V', v), ('bias', np.array(balance)-u@message),
                           ('offset', np.array([.2, -.15])-v@message)):
            parameters[key].append(value)
    output_seed = rng.normal(size=(4, 2, 2))
    terminal_seed = tuple(rng.normal(size=(2, 3)) for _ in range(2))
    begin = len(inverse_calls)
    with patch.object(FixedUpperModel, 'solve_cost', counted):
        sequence = net.run(initial, inputs, parameters)
        after_forward = len(inverse_calls)
        bar = net.vjp(sequence, outputs=output_seed, terminal=terminal_seed)
        net.pullback(sequence.steps[-1], output=np.ones((2, 2)))
        after_pullbacks = len(inverse_calls)
    assert after_forward == begin and after_pullbacks == after_forward
    descriptors, flat = [], []
    for key in KEYS:
        for layer, array in enumerate(parameters[key]):
            descriptors.append(dict(kind='parameter', key=key, layer=layer, shape=list(array.shape), size=array.size))
            flat.extend(array.ravel())
    for kind, layer, array in [('input', None, inputs), *[('initial', i, v) for i, v in enumerate(initial)]]:
        descriptors.append(dict(kind=kind, layer=layer, shape=list(array.shape), size=array.size))
        flat.extend(array.ravel())
    flat = np.array(flat)
    def decode(values):
        weights, state, external, cursor = {key: [] for key in KEYS}, [], None, 0
        for desc in descriptors:
            size = desc['size']
            item = values[cursor:cursor+size].reshape(desc['shape'])
            cursor += size
            if desc['kind'] == 'parameter':
                weights[desc['key']].append(item)
            elif desc['kind'] == 'input':
                external = item
            else:
                state.append(item)
        assert cursor == len(values)
        return state, external, weights
    def objective(values):
        state, external, weights = decode(values)
        path = net.run(state, external, weights)
        return float(np.sum(path.outputs*output_seed)+
            sum(np.sum(path.states[l][-1]*terminal_seed[l]) for l in range(2)))
    exact = []
    for desc in descriptors:
        value = (bar['parameters'][desc['key']][desc['layer']] if desc['kind'] == 'parameter'
                 else bar['inputs'] if desc['kind'] == 'input' else bar['initial'][desc['layer']])
        exact.extend(value.ravel())
    exact, finite = np.array(exact), []
    for width in (2e-6, 1e-6):
        row = []
        for index in range(len(flat)):
            high, low = flat.copy(), flat.copy()
            high[index] += width
            low[index] -= width
            row.append((objective(high)-objective(low))/(2*width))
        finite.append(row)
    finite = np.array(finite)
    errors = [scaled(exact, row) for row in finite]
    assert max(errors) < 2e-7, ('full-coordinate VJP', errors)
    first_seed, last_seed = np.zeros_like(sequence.outputs), np.zeros_like(sequence.outputs)
    first_seed[0], last_seed[-1] = 1., 1.
    first, last = net.vjp(sequence, outputs=first_seed), net.vjp(sequence, outputs=last_seed)
    first_bottom = np.concatenate([first['parameters'][key][0].ravel() for key in KEYS])
    last_bottom = np.concatenate([last['parameters'][key][0].ravel() for key in KEYS])
    assert np.count_nonzero(first_bottom) == 0 and np.count_nonzero(first['inputs']) == 0
    assert np.max(np.abs(last_bottom)) > 1e-8 and np.max(np.abs(first['initial'][0])) > 1e-8
    current, streamed = initial, []
    for value in inputs:
        item = net.step(current, value, parameters)
        current = item.after
        streamed.append(item.output)
    assert np.array_equal(np.array(streamed), sequence.outputs)
    assert all(np.array_equal(current[l], sequence.states[l][-1]) for l in range(2))
    chunk1 = net.run(initial, inputs[:2], parameters)
    chunk2 = net.run(tuple(s[-1] for s in chunk1.states), inputs[2:], parameters)
    assert np.array_equal(np.concatenate([chunk1.outputs, chunk2.outputs]), sequence.outputs)
    assert all(np.array_equal(np.concatenate([chunk1.states[l], chunk2.states[l][1:]]),
                              sequence.states[l]) for l in range(2))
    bar2 = net.vjp(chunk2, outputs=output_seed[2:], terminal=terminal_seed)
    bar1 = net.vjp(chunk1, outputs=output_seed[:2], terminal=bar2['initial'])
    streaming_errors = [scaled(bar['inputs'], np.concatenate([bar1['inputs'], bar2['inputs']])),
        *[scaled(bar['initial'][l], bar1['initial'][l]) for l in range(2)],
        *[scaled(bar['parameters'][key][l], bar1['parameters'][key][l]+bar2['parameters'][key][l])
          for key in KEYS for l in range(2)]]
    assert max(streaming_errors) < 5e-14
    geometry_errors, shape_errors = [], []
    for layer in range(2):
        for state, observation in zip(sequence.states[layer].reshape(-1, 3),
                                      sequence.observations[layer].reshape(-1, 4)):
            encoded, actual = net._geometry.encode(state[0], state[2]), net.phase.observation(state)
            geometry_errors.append(scaled(np.array([encoded.margin, encoded.risk]), observation[[2, 1]]))
            shape_errors.append(scaled(np.array([encoded.risk_margin_derivative,
                encoded.risk_boundary_at_margin_derivative-encoded.risk_margin_derivative]),
                actual.jacobian[1, [0, 2]]))
    assert max(geometry_errors+shape_errors) < 2e-12
    join_distance = float('inf')
    for step in sequence.steps:
        for layer in step.cell_steps:
            for cell in layer:
                assert np.all((cell.stage_boundaries >= lo)&(cell.stage_boundaries <= hi))
                x = cell.stage_states[:, :, 0]
                join_distance = min(join_distance, float(np.min(np.abs(x-cell.stage_boundaries))),
                                    float(np.min(np.abs(x-net.phase.model.upper))))
    assert join_distance > 1e-4
    arrays, seen = [], set()
    def visit(value):
        if isinstance(value, np.ndarray):
            if id(value) not in seen:
                seen.add(id(value)); arrays.append(value)
        elif is_dataclass(value):
            for member in fields(value): visit(getattr(value, member.name))
        elif isinstance(value, Mapping):
            for child in value.values(): visit(child)
        elif isinstance(value, (tuple, list)):
            for child in value: visit(child)
    visit(sequence)
    for array in arrays:
        assert not array.flags.writeable
        try: array.setflags(write=True)
        except ValueError: pass
        else: raise AssertionError('trace permits re-enabling writes')
    changed = replace(net, phase=replace(net.phase, dt=net.phase.dt*1.01))
    for operator, trace in ((changed, sequence), (net, replace(sequence, parameter_signature='0'*64))):
        try: operator.vjp(trace)
        except ValueError: pass
        else: raise AssertionError('configuration or parameter mismatch admitted')
    with np.errstate(over='raise', invalid='raise'):
        extreme = sigmoid(np.array([-1000., -40., 0., 40., 1000.]))
    assert np.all(np.isfinite(extreme)) and np.all((extreme >= 0)&(extreme <= 1))
    bound = net.boundedness(initial, np.max(np.abs(inputs), axis=0), parameters)
    for layer, cert in enumerate(bound['layers']):
        assert np.all(np.abs(sequence.states[layer][:, :, 0]) <= cert['x_absolute_bound'])
        assert np.all(np.abs(sequence.states[layer][:, :, 1]) <= cert['v_absolute_bound'])
    retained.update(flat=flat, exact_vjp=exact, finite_difference=finite, output_seed=output_seed,
        terminal_seed=np.array(terminal_seed), first_bottom=first_bottom, last_bottom=last_bottom,
        inputs=sequence.inputs, outputs=sequence.outputs, sigmoid_extreme=extreme)
    for key in KEYS:
        for layer in range(2): retained[f'parameter_{key}_{layer}'] = sequence.parameters[key][layer]
    for layer in range(2):
        retained[f'states_{layer}'], retained[f'observations_{layer}'] = sequence.states[layer], sequence.observations[layer]
        for key in ('messages', 'logits', 'controls', 'target_slopes', 'old_message_jacobians'):
            retained[f'{key}_{layer}'] = np.array([getattr(s, key)[layer] for s in sequence.steps])
        for key in ('stage_states', 'stage_rhs', 'stage_boundaries', 'stage_actual_costs',
                    'stage_x_slopes', 'stage_b_slopes', 'stage_q', 'stage_alpha',
                    'target_boundary', 'target_cost', 'target_cost_slope'):
            retained[f'{key}_{layer}'] = np.array([[getattr(c, key) for c in s.cell_steps[layer]] for s in sequence.steps])
    saved_inputs, saved_weights = sequence.inputs.copy(), sequence.parameters['U'][0].copy()
    inputs[:], parameters['U'][0][:], initial[0][:] = 123., -456., 789.
    assert np.array_equal(sequence.inputs, saved_inputs)
    assert np.array_equal(sequence.parameters['U'][0], saved_weights)
    assert np.array_equal(net.vjp(sequence, outputs=output_seed, terminal=terminal_seed)['inputs'], bar['inputs'])
    assert identities() == hashes
    output.mkdir(mode=0o700, parents=True)
    np.savez_compressed(output/'QUALIFICATION.npz', **retained)
    report = dict(schema='hepta.hcsn.moving-network.direct-target-qualification.v1', status='passed',
        source_sha256=hashes, configuration=net.configuration(), parameter_signature=sequence.parameter_signature,
        coordinates=len(flat), descriptors=descriptors, direct_target_oracle=oracle,
        direct_target_local_fd_scaled_error=local_error,
        full_coordinate_fd=dict(widths=[2e-6, 1e-6], maximum_scaled_errors=errors,
            includes='all 32 trainable, 8 input and 12 initial-state coordinates',
            objective_evaluations=4*len(flat)),
        causality=dict(first_step_top_loss_bottom_parameter_nonzeros=int(np.count_nonzero(first_bottom)),
            first_step_top_loss_external_input_nonzeros=int(np.count_nonzero(first['inputs'])),
            cross_step_bottom_parameter_max=float(np.max(np.abs(last_bottom))),
            first_step_old_lower_state_gradient_max=float(np.max(np.abs(first['initial'][0])))),
        streaming=dict(bitwise_outputs_and_states_equal=True,
            maximum_composed_gradient_scaled_error=max(streaming_errors)),
        inverse_calls=dict(fixed_box_constructor=constructor_inverses,
            network_forward=after_forward-begin, saved_pullbacks=after_pullbacks-after_forward,
            direct_step_count=16, expected_per_direct_step=0,
            oracle_cost_mode_inversions=3, oracle_constructor_inversions=2),
        immutable_trace_arrays=len(arrays), external_alias_mutation_isolated=True,
        configuration_and_parameter_mismatches_rejected=True,
        geometry=dict(maximum_value_scaled_error=max(geometry_errors),
                      maximum_shape_derivative_scaled_error=max(shape_errors)),
        minimum_stage_join_distance=join_distance, boundary_box_invariant_on_saved_stages=True,
        boundedness=bound, environment=dict(python=platform.python_version(), numpy=np.__version__,
            scipy=scipy.__version__, platform=platform.platform()),
        qualification_wall_seconds=time.perf_counter()-start, qualification_cpu_seconds=time.process_time()-cpu,
        fitting_performed=False, real_data_read=False, learning_updates=0,
        parameterization_change='boundary sigmoid is a new parameterization, not the old cost sigmoid with a renamed input',
        artifact_sha256=hashlib.sha256((output/'QUALIFICATION.npz').read_bytes()).hexdigest(),
        scope='Finite synthetic correctness and conditional real-arithmetic boundedness; no training or speed claim.')
    (output/'QUALIFICATION.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({key: report[key] for key in ('status', 'coordinates',
        'direct_target_local_fd_scaled_error', 'full_coordinate_fd', 'causality', 'streaming',
        'inverse_calls', 'immutable_trace_arrays', 'qualification_wall_seconds', 'fitting_performed')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    qualify(parser.parse_args().out)
