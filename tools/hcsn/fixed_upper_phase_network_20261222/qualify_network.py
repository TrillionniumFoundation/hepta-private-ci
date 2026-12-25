"""Deterministic qualification of the finite-step phase network; no fitting."""
import argparse
from dataclasses import replace, FrozenInstanceError
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np
import scipy
from scipy.integrate import solve_ivp
from network import PhaseNetwork, PhaseCell

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
CHECKS = []
WORK = dict(forward_calls=0, reverse_calls=0, cell_rhs_evaluations=0,
            scalar_channel_evaluations=0, cell_jacobian_transposes=0)


def require(name, condition, detail=None):
    CHECKS.append(dict(name=name, passed=bool(condition), detail=detail))


def error(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if not a.size:
        return dict(max_absolute=0., max_scaled=0.)
    return dict(max_absolute=float(np.max(np.abs(a-b))),
                max_scaled=float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)))))


def close(name, a, b, tolerance=3e-11):
    value = error(a, b)
    require(name, value['max_scaled'] < tolerance, value)
    return value


def forward(net, x, parameters, initial):
    trace = net.run(x, parameters, initial)
    WORK['forward_calls'] += 1
    for name in ('cell_rhs_evaluations', 'scalar_channel_evaluations'):
        WORK[name] += trace.work[name]
    return trace


def reverse(net, trace, **seeds):
    result = net.pullback(trace, **seeds)
    WORK['reverse_calls'] += 1
    WORK['cell_jacobian_transposes'] += result.work['cell_jacobian_transposes']
    return result


def objective(trace, margin, channels, terminal):
    return float(np.sum(trace.margin*margin)+np.sum(trace.channels*channels)
                 +sum(np.sum(a*b) for a, b in zip(trace.final_state, terminal)))


def case():
    rng = np.random.Generator(np.random.PCG64(20261222))
    net = PhaseNetwork(dt=.2, substeps=2)
    critical = net.cells[0][0].equilibrium_drive(-.2, net.risk_weights[0][0])
    parameters = dict(U_0=np.array([[.23, -.17], [-.12, .21], [.15, .09]]),
                      bias_0=critical+np.array([.02, -.01, .015]),
                      U_1=np.array([[.21, -.13, .18], [-.17, .24, .11], [.16, .07, -.19]]),
                      bias_1=critical+np.array([-.04, -.03, .01]))
    x = .25*rng.normal(size=(4, 2))
    initial = (np.array([[-.24, -.19], [-.17, -.21], [-.21, -.16]]),
               np.array([[-.18, -.23], [-.23, -.19], [-.16, -.2]]))
    margin = rng.normal(size=(4, 3))
    channels = rng.normal(size=(4, 3, 2))
    terminal = (np.zeros((3, 2)), rng.normal(size=(3, 2)))
    return net, x, parameters, initial, dict(margin=margin, channels=channels, terminal=terminal)


def coordinate_checks(net, x, parameters, initial, seeds):
    trace = forward(net, x, parameters, initial)
    adjoint = reverse(net, trace, **seeds)
    rows = []
    def add(group, index, value, analytical, evaluate):
        h = 2e-6*(1+abs(float(value)))
        numerical = (evaluate(h)-evaluate(-h))/(2*h)
        rows.append(dict(group=group, index=list(index), step=h,
                         analytical=float(analytical), numerical=float(numerical),
                         **error(analytical, numerical)))
    for name in sorted(parameters):
        for index in np.ndindex(parameters[name].shape):
            def evaluate(delta, name=name, index=index):
                changed = {k: a.copy() for k, a in parameters.items()}
                changed[name][index] += delta
                return objective(forward(net, x, changed, initial), **seeds)
            add(name, index, parameters[name][index], adjoint.parameters[name][index], evaluate)
    for index in np.ndindex(x.shape):
        def evaluate(delta, index=index):
            changed = x.copy()
            changed[index] += delta
            return objective(forward(net, changed, parameters, initial), **seeds)
        add('input', index, x[index], adjoint.inputs[index], evaluate)
    for layer, values in enumerate(initial):
        for index in np.ndindex(values.shape):
            def evaluate(delta, layer=layer, index=index):
                changed = [a.copy() for a in initial]
                changed[layer][index] += delta
                return objective(forward(net, x, parameters, changed), **seeds)
            add(f'initial_{layer}', index, values[index], adjoint.initial[layer][index], evaluate)
    require('all coordinate counts', len(rows) == 21+8+12,
            dict(parameters=21, inputs=8, initial_coordinates=12, total=len(rows)))
    maximum = max(row['max_scaled'] for row in rows)
    require('all discrete VJP coordinates', maximum < 2e-7, maximum)
    bottom = {k: float(np.linalg.norm(adjoint.parameters[k])) for k in ('U_0', 'bias_0')}
    require('top-only loss reaches lower affine parameters', min(bottom.values()) > 1e-8, bottom)
    require('top-only loss reaches lower initial state',
            np.linalg.norm(adjoint.initial[0]) > 1e-8, float(np.linalg.norm(adjoint.initial[0])))
    return trace, adjoint, dict(rows=rows, max_scaled_error=maximum, bottom_gradient_norms=bottom)


def streaming(net, x, parameters, initial, seeds, whole, whole_bar):
    left = forward(net, x[:2], parameters, initial)
    right = forward(net, x[2:], parameters, left.final_state)
    exact = True
    for i in range(len(net.widths)):
        exact &= np.array_equal(np.concatenate((left.states[i], right.states[i][1:])), whole.states[i])
        exact &= np.array_equal(np.concatenate((left.layer_margins[i], right.layer_margins[i])),
                                whole.layer_margins[i])
        exact &= np.array_equal(np.concatenate((left.layer_channels[i], right.layer_channels[i])),
                                whole.layer_channels[i])
    require('streaming primal bitwise equality', exact)
    right_bar = reverse(net, right, margin=seeds['margin'][2:], channels=seeds['channels'][2:],
                        terminal=seeds['terminal'])
    left_bar = reverse(net, left, margin=seeds['margin'][:2], channels=seeds['channels'][:2],
                       terminal=right_bar.initial)
    errors = {}
    for key in parameters:
        errors[key] = close('stream parameter '+key, left_bar.parameters[key]+right_bar.parameters[key],
                            whole_bar.parameters[key], 2e-13)
    errors['inputs'] = close('stream inputs', np.concatenate((left_bar.inputs, right_bar.inputs)),
                             whole_bar.inputs, 2e-13)
    for i in range(len(initial)):
        errors[f'initial_{i}'] = close(f'stream initial {i}', left_bar.initial[i],
                                       whole_bar.initial[i], 2e-13)
    empty = forward(net, np.empty((0, net.input_dim)), parameters, initial)
    empty_bar = reverse(net, empty, terminal=seeds['terminal'])
    require('empty chunk outputs', empty.margin.shape == (0, net.widths[-1]))
    require('empty chunk identity VJP', all(np.array_equal(a, b)
            for a, b in zip(empty_bar.initial, seeds['terminal'])))
    require('empty chunk affine VJP zero', all(np.count_nonzero(a) == 0
            for a in empty_bar.parameters.values()))
    return dict(bitwise_primal=bool(exact), adjoint_errors=errors)


def refusal(name, operation):
    try:
        operation()
    except (ValueError, TypeError, AttributeError, FrozenInstanceError):
        require(name, True)
        return True
    require(name, False)
    return False


def snapshot_and_configuration(net, x, parameters, initial, seeds, whole_bar):
    external_x = x.copy()
    external_parameters = {k: a.copy() for k, a in parameters.items()}
    external_initial = [a.copy() for a in initial]
    trace = forward(net, external_x, external_parameters, external_initial)
    saved_output = trace.margin.copy()
    for array in [external_x, *external_initial, *external_parameters.values()]:
        array[...] += 17.
    require('external mutation leaves saved forward', np.array_equal(saved_output, trace.margin))
    bar = reverse(net, trace, **seeds)
    require('external mutation leaves all VJP outputs', np.array_equal(bar.inputs, whole_bar.inputs)
            and all(np.array_equal(bar.parameters[k], whole_bar.parameters[k]) for k in parameters)
            and all(np.array_equal(a, b) for a, b in zip(bar.initial, whole_bar.initial)))
    arrays = [trace.inputs, *trace.parameters.values(), *trace.states,
              *trace.layer_margins, *trace.layer_channels, *trace.channel_slopes]
    for row in trace.steps:
        for step in row:
            arrays.extend((step.message, step.drive, step.stage_states,
                           step.stage_rhs, step.stage_x_slopes))
    protected = 0
    for array in arrays:
        try:
            array.setflags(write=True)
        except ValueError:
            protected += 1
    require('all trace arrays byte-backed immutable', protected == len(arrays),
            dict(protected=protected, total=len(arrays)))
    refusal('trace dataclass immutable', lambda: setattr(trace, 'signature', 'different'))
    refusal('parameter mapping immutable', lambda: trace.parameters.__setitem__('U_0', np.zeros((3, 2))))
    alternatives = [('dt', PhaseNetwork(dt=.21, substeps=2)),
                    ('substeps', PhaseNetwork(dt=.2, substeps=3)),
                    ('risk_weight', PhaseNetwork(dt=.2, substeps=2, risk_weights=6.3))]
    for name, transform in (
        ('boundary', lambda c: replace(c, boundary=-.45)),
        ('physics_upper', lambda c: replace(c, model=replace(c.model, upper=1.8))),
        ('epsilon', lambda c: replace(c, epsilon=.11))):
        cells = [list(layer) for layer in net.cells]
        cells[0][0] = transform(cells[0][0])
        alternatives.append((name, PhaseNetwork(dt=.2, substeps=2, cells=cells)))
    for name, other in alternatives:
        refusal('cross configuration '+name, lambda other=other: other.pullback(trace, **seeds))
    equivalent = PhaseNetwork(dt=.2, substeps=2)
    same = reverse(equivalent, trace, **seeds)
    require('same configuration can consume immutable trace', np.array_equal(same.inputs, bar.inputs))
    refusal('invalid cotangent shape', lambda: net.pullback(trace, margin=np.zeros((4, 2))))
    refusal('nonfinite cotangent', lambda: net.pullback(trace, margin=np.full((4, 3), np.nan)))
    return dict(cross_configuration_cases=[name for name, _ in alternatives],
                immutable_arrays=protected, total_arrays=len(arrays))


def contacts():
    cell = PhaseCell()
    weight = 6.2594850859985565
    records = []
    for label, point in [('lower', cell.boundary), ('upper', cell.model.upper)]:
        net = PhaseNetwork(widths=(1,), input_dim=1, dt=.1, substeps=1,
                           cells=((cell,),), risk_weights=weight)
        x = np.zeros((1, 1))
        parameters = dict(U_0=np.array([[.13]]),
                          bias_0=np.array([cell.equilibrium_drive(point, weight)]))
        initial = (np.array([[point, point/cell.gamma]]),)
        seeds = dict(margin=np.array([[.31]]), channels=np.array([[[.3, -.2]]]),
                     terminal=(np.array([[.07, -.11]]),))
        trace = forward(net, x, parameters, initial)
        bar = reverse(net, trace, **seeds)
        close(label+' equilibrium contact', trace.final_state[0], initial[0], 2e-13)
        contact = dict(endpoint=label, x=point, channels=list(cell.channels(point)), derivatives=[])
        for h in (1e-4, 1e-5, 1e-6):
            numeric = (np.array(cell.channels(point+h)[:2])
                       -np.array(cell.channels(point-h)[:2]))/(2*h)
            contact['derivatives'].append(dict(h=h, channel_central=numeric.tolist()))
        require(label+' contact channel slopes zero', cell.channels(point)[2:] == (0., 0.))
        require(label+' C1 centered channel limit',
                max(abs(v) for v in contact['derivatives'][-1]['channel_central']) < 2e-5)
        gradient_rows = []
        for name, analytical in [('initial_x', bar.initial[0][0, 0]),
                                 ('initial_v', bar.initial[0][0, 1]),
                                 ('bias', bar.parameters['bias_0'][0]),
                                 ('input', bar.inputs[0, 0])]:
            for h in (1e-4, 1e-5, 1e-6):
                values = []
                for sign in (1, -1):
                    xx = x.copy()
                    pp = {k: a.copy() for k, a in parameters.items()}
                    ii = [a.copy() for a in initial]
                    if name.startswith('initial_'):
                        ii[0][0, 0 if name == 'initial_x' else 1] += sign*h
                    elif name == 'bias':
                        pp['bias_0'][0] += sign*h
                    else:
                        xx[0, 0] += sign*h
                    values.append(objective(forward(net, xx, pp, ii), **seeds))
                numerical = (values[0]-values[1])/(2*h)
                gradient_rows.append(dict(coordinate=name, h=h, analytical=float(analytical),
                                           numerical=numerical, **error(analytical, numerical)))
            require(label+' contact discrete VJP '+name, gradient_rows[-1]['max_scaled'] < 3e-6,
                    gradient_rows[-1])
        contact['gradient_rows'] = gradient_rows
        records.append(contact)
    return dict(scope='C1 only; centered difference can converge at first order at contacts',
                records=records)


def refinement(x, parameters, initial):
    macro_dt = .8
    cell = PhaseCell()
    reference = [np.empty((len(x)+1, 3, 2)) for _ in range(2)]
    for i, value in enumerate(initial):
        reference[i][0] = value
    oracle_calls = 0
    for t in range(len(x)):
        for layer in range(2):
            message = x[t] if layer == 0 else reference[layer-1][t+1, :, 0]-cell.boundary
            drive = parameters[f'U_{layer}'] @ message+parameters[f'bias_{layer}']
            def rhs(time_value, vector):
                state = vector.reshape(3, 2)
                return np.array([cell.rhs(time_value, state[j],
                                  risk_weight=6.2594850859985565, drive=drive[j])
                                  for j in range(3)]).ravel()
            solved = solve_ivp(rhs, (0., macro_dt), reference[layer][t].ravel(), method='DOP853',
                               rtol=3e-13, atol=2e-14)
            if not solved.success:
                raise ArithmeticError(solved.message)
            reference[layer][t+1] = solved.y[:, -1].reshape(3, 2)
            oracle_calls += 3*solved.nfev
    rows = []
    for substeps in (1, 2, 4, 8):
        net = PhaseNetwork(dt=macro_dt, substeps=substeps)
        trace = forward(net, x, parameters, initial)
        absolute = max(error(a, b)['max_absolute'] for a, b in zip(trace.states, reference))
        stage_x = np.concatenate([step.stage_states[..., 0].ravel()
                                  for time_row in trace.steps for step in time_row])
        rows.append(dict(substeps=substeps, substep_dt=macro_dt/substeps,
                         max_absolute=absolute, minimum_stage_x=float(stage_x.min()),
                         maximum_stage_x=float(stage_x.max())))
    ratios = [rows[i]['max_absolute']/rows[i+1]['max_absolute'] for i in range(3)]
    require('refinement remains in smooth interior',
            all(cell.boundary+.01 < row['minimum_stage_x'] and
                row['maximum_stage_x'] < cell.model.upper-.01 for row in rows), rows)
    require('fourth order substep convergence initial ratios', min(ratios[:2]) > 12., ratios)
    require('refined map agrees with independent adaptive integration',
            rows[-1]['max_absolute'] < 3e-7, rows[-1])
    return dict(scope='same macro sample-hold inputs and schedule; only RK4 substeps refined',
                macro_dt=macro_dt, rows=rows, ratios=ratios,
                oracle=dict(method='DOP853', rtol=3e-13, atol=2e-14,
                            cell_rhs_evaluations=oracle_calls))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=HERE/'QUALIFICATION.json')
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    net, x, parameters, initial, seeds = case()
    trace, bar, coordinates = coordinate_checks(net, x, parameters, initial, seeds)
    stream = streaming(net, x, parameters, initial, seeds, trace, bar)
    snapshots = snapshot_and_configuration(net, x, parameters, initial, seeds, bar)
    contact_result = contacts()
    convergence = refinement(x, parameters, initial)
    paths = [BASE/'fixed_upper_cost_20261222/fixed_upper.py',
             BASE/'fixed_upper_phase_20261222/phase.py', HERE/'network.py', Path(__file__)]
    sources = {str(p.relative_to(BASE)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    require('qualified channel source unchanged',
            sources['fixed_upper_phase_20261222/phase.py'] ==
            '7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00')
    require('qualified scalar source unchanged',
            sources['fixed_upper_cost_20261222/fixed_upper.py'] ==
            '7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3')
    passed = all(row['passed'] for row in CHECKS)
    report = dict(schema='hepta.hcsn.fixed-H.phase-network.qualification.v1',
        status='passed' if passed else 'failed', source_sha256=sources,
        configuration=net.configuration(), coordinates=coordinates, streaming=stream,
        snapshots=snapshots, contacts=contact_result, refinement=convergence,
        checks=CHECKS, work=WORK,
        specimen=dict(inputs=x.tolist(), parameters={k: a.tolist() for k, a in parameters.items()},
                      initial=[a.tolist() for a in initial],
                      margin_seed=seeds['margin'].tolist(), channel_seed=seeds['channels'].tolist(),
                      terminal_seed=[a.tolist() for a in seeds['terminal']]),
        environment=dict(python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
                         platform=platform.platform(), utc_finished=datetime.now(timezone.utc).isoformat()),
        duration=dict(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu_started),
        limitations=['No training or task-level accuracy claim.',
                     'Fixed b margin messaging, not an adaptive free boundary.',
                     'No probability mass, reset, refractory queue or renewal equivalence.',
                     'No closed-form temporal flow and no arbitrary-step numerical stability claim.',
                     'Fourth-order evidence is for the smooth interior specimen; channels are globally C1.'])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(status=report['status'], checks=len(CHECKS),
        failed=[row['name'] for row in CHECKS if not row['passed']],
        coordinate_max_scaled=coordinates['max_scaled_error'], work=WORK,
        output=str(args.output))))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
