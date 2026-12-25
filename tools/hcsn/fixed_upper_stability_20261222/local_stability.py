"""Local fixed-point/tangent diagnostics for the frozen HCSN; no data training."""
import argparse
import json
from pathlib import Path
import time
import traceback
from stability_bounds import BASE, digest, environment, identities, make_network
import numpy as np
from scipy.linalg import block_diag, solve_banded
from scipy.optimize import least_squares
from run_seed import initialize
from prepare import protocol
from temporal import State, band_apply


EXTRA_SOURCES = ('fixed_upper_stability_20261222/local_stability.py',
                 'fixed_upper_pilot_20261222/run_seed.py', 'fixed_upper_pilot_20261222/readout.py')


def pack(states):
    return np.concatenate([np.r_[state.boundary, state.active, state.refractory] for state in states])


def unpack(network, vector):
    result, offset = [], 0
    for cell in network.cells:
        n, m = cell.bins, cell.ages
        result.append(State(float(vector[offset]), vector[offset+1:offset+1+n].copy(),
                            vector[offset+1+n:offset+1+n+m].copy()))
        offset += 1+n+m
    if offset != len(vector):
        raise ValueError('state vector length differs from configuration')
    return tuple(result)


def stationary(cell, boundary):
    """Exact stationary law of this finite kernel and its boundary derivative."""
    bands, _ = cell.generator(boundary, 0.0)
    deposit, deposit_b = cell.reset_deposit(boundary)
    residence = solve_banded((1, 1), -bands[0], deposit)
    residence_b = solve_banded((1, 1), -bands[0], deposit_b+band_apply(bands[1], residence))
    rate = 1/(cell.ages*cell.dt+cell.dt+residence.sum())
    rate_b = -rate*rate*residence_b.sum()
    active = rate*(residence+cell.dt*deposit)
    derivative = rate_b*(residence+cell.dt*deposit)+rate*(residence_b+cell.dt*deposit_b)
    state = cell.state(boundary, active, np.full(cell.ages, cell.dt*rate))
    residual = max(float(np.max(np.abs(band_apply(-bands[0], residence)-deposit))),
                   float(np.max(np.abs(band_apply(-bands[0], residence_b)-deposit_b
                                       -band_apply(bands[1], residence)))))
    return state, float(cell.y@derivative), float(rate), residual


def find_fixed_point(network, parameters, inputs):
    _, actual = network.parameters(parameters)
    layer = network.controller
    low = np.array([layer.inverse(m, hi).boundary for m, hi in zip(layer.models, layer.upper)])
    high = np.array([layer.inverse(m, lo).boundary for m, lo in zip(layer.models, layer.lower)])
    cache, trace = {}, []
    def evaluate(boundaries):
        if 'x' in cache and np.array_equal(boundaries, cache['x']):
            return cache
        rows = [stationary(cell, boundary) for cell, boundary in zip(network.cells, boundaries)]
        states = tuple(row[0] for row in rows)
        summary = np.array([cell.y@state.active for cell, state in zip(network.cells, states)])
        equilibrium = layer.solve(summary, inputs, actual)
        target_summary = np.empty((network.n, network.n))
        for i in range(network.n):
            target_summary[i] = layer.vjp(equilibrium, boundary=np.eye(network.n)[i])['gradients']['s']
        residual = equilibrium.fields.boundary-boundaries
        jacobian = target_summary*np.array([row[1] for row in rows])[None, :]-np.eye(network.n)
        trace.append(dict(boundary=boundaries.tolist(), residual=residual.tolist(),
                          stationary_linear_residual=max(row[3] for row in rows)))
        cache.update(x=boundaries.copy(), states=states, residual=residual, jacobian=jacobian,
                     rates=np.array([row[2] for row in rows]), equilibrium=equilibrium)
        return cache
    solved = least_squares(lambda b: evaluate(b)['residual'],
        np.array([state.boundary for state in network.initial]),
        jac=lambda b: evaluate(b)['jacobian'], bounds=(low, high),
        ftol=1e-13, xtol=1e-13, gtol=1e-13, max_nfev=50)
    last = evaluate(solved.x)
    norm = float(np.max(np.abs(last['residual'])))
    if not norm < 2e-12:
        raise ArithmeticError(f'fixed boundary residual not resolved: {norm}')
    return last['states'], dict(solver='bounded least_squares with analytic reduced Jacobian',
        success=bool(solved.success), message=solved.message, nfev=solved.nfev, njev=solved.njev,
        boundary_boxes=np.column_stack((low, high)).tolist(), maximum_boundary_residual=norm,
        stationary_rates=last['rates'].tolist(), trace=trace,
        stationary_banded_solves=2*network.n*len(trace), controller_adjoint_solves=network.n*len(trace))


def bases(network, states):
    """Orthonormal zero-mass E and physically one-sided T, with T=E(E.T T)."""
    orthogonal, feasible, references = [], [], []
    for cell, state in zip(network.cells, states):
        count = cell.bins+cell.ages
        e = np.zeros((count+1, count))
        e[0, 0] = 1
        for k in range(1, count):
            e[1:k+1, k] = 1/np.sqrt(k*(k+1))
            e[k+1, k] = -k/np.sqrt(k*(k+1))
        ref = int(np.argmax(np.r_[state.active, state.refractory]))
        t = np.zeros_like(e)
        t[0, 0] = 1
        for column, j in enumerate([j for j in range(count) if j != ref], 1):
            t[1+j, column], t[1+ref, column] = 1, -1
        orthogonal.append(e)
        feasible.append(t)
        references.append(ref)
    return block_diag(*orthogonal), block_diag(*feasible), references


def one_step(network, parameters, inputs, vector):
    sequence = network.run(inputs[None, :], parameters, initial=unpack(network, vector))
    return pack(tuple(step.after for step in sequence.steps[-1])), sequence


def finite_difference(network, parameters, inputs, state, value, basis, feasible,
                      references, boxes, step):
    columns, used, offset, column = np.empty_like(feasible), [], 0, 0
    for cell, ref, box in zip(network.cells, references, boxes):
        count = cell.bins+cell.ages
        h = min(step, .1*min(state[offset]-box[0], box[1]-state[offset]))
        direction = feasible[:, column]
        plus, _ = one_step(network, parameters, inputs, state+h*direction)
        minus, _ = one_step(network, parameters, inputs, state-h*direction)
        columns[:, column] = (plus-minus)/(2*h)
        used.append(h)
        column += 1
        # The reference is the largest mass. Positive steps add to a possibly
        # tiny mass and remove from this reference; no negative masses occur.
        h = min(step, .1*state[offset+1+ref])
        for _ in range(count-1):
            direction = feasible[:, column]
            first, _ = one_step(network, parameters, inputs, state+h*direction)
            second, _ = one_step(network, parameters, inputs, state+2*h*direction)
            columns[:, column] = (4*(first-value)-(second-value))/(2*h)
            used.append(h)
            column += 1
        offset += count+1
    coordinate_map = basis.T@feasible
    projected = np.linalg.solve(coordinate_map.T, (basis.T@columns).T).T
    return projected, dict(nominal_step=step, actual_steps=used, forward_evaluations=2*column,
        mass_scheme='second-order feasible one-sided', boundary_scheme='second-order central',
        basis_change_condition_2=float(np.linalg.cond(coordinate_map)))


def analyze(network, parameters, inputs, label):
    start, cpu = time.perf_counter(), time.process_time()
    initial_counters = (network.controller.scalar_solves_total,
                        sum(c.forward_solves for c in network.cells),
                        sum(c.adjoint_solves for c in network.cells))
    states, fixed = find_fixed_point(network, parameters, inputs)
    fixed_seconds = time.perf_counter()-start
    state = pack(states)
    value, sequence = one_step(network, parameters, inputs, state)
    if np.max(np.abs(value-state)) > 3e-12:
        raise ArithmeticError('reduced root is not a full-network fixed point')
    phase_start = time.perf_counter()
    size = len(state)
    jacobian = np.empty((size, size))
    temporal_residual, controller_residual = 0.0, 0.0
    for i in range(size):
        reverse = network.vjp(sequence, terminal=unpack(network, np.eye(size)[i]))
        jacobian[i] = pack(reverse['initial'])
        temporal_residual = max(temporal_residual, reverse['work']['maximum_population_adjoint_residual'])
        controller_residual = max(controller_residual, reverse['work']['maximum_controller_adjoint_residual'])
    jacobian_seconds = time.perf_counter()-phase_start
    basis, feasible, references = bases(network, states)
    projected = basis.T@jacobian@basis
    conservation = np.zeros((network.n, size))
    offset = 0
    for i, cell in enumerate(network.cells):
        count = cell.bins+cell.ages
        conservation[i, offset+1:offset+1+count] = 1
        offset += 1+count
    eigenvalues, eigenvectors = np.linalg.eig(projected)
    ambient = np.linalg.eigvals(jacobian)
    radius = float(np.max(np.abs(eigenvalues)))
    eig_residual = float(np.max(np.abs(projected@eigenvectors-eigenvectors*eigenvalues[None, :]))
                         /(1+np.linalg.norm(projected, np.inf)))
    phase_start = time.perf_counter()
    fd, fd_record = finite_difference(network, parameters, inputs, state, value, basis, feasible,
                                      references, fixed['boundary_boxes'], 2e-5)
    fd_error = float(np.max(np.abs(fd-projected)/(1+np.abs(projected))))
    fd_record['maximum_scaled_vjp_difference'] = fd_error
    if fd_error > 2e-7:
        raise ArithmeticError(f'full tangent finite-difference mismatch: {fd_error}')
    # A second scale for the reference case checks that the comparison does
    # not rely on a single perturbation size; it is not an adaptive selection.
    if label == 'default_zero':
        half, second_record = finite_difference(network, parameters, inputs, state, value, basis, feasible,
            references, fixed['boundary_boxes'], 1e-5)
        second_record['maximum_scaled_vjp_difference'] = float(np.max(np.abs(half-projected)/(1+np.abs(projected))))
        fd_record['second_predeclared_scale'] = second_record
        if second_record['maximum_scaled_vjp_difference'] > 2e-7:
            raise ArithmeticError('second-scale tangent comparison failed')
    fd_seconds = time.perf_counter()-phase_start
    power_norms = [dict(steps=k, norm_2=float(np.linalg.norm(np.linalg.matrix_power(projected, k), 2)))
                   for k in (1, 5, 20, 50, 100, 200)]
    masses = [np.r_[s.active, s.refractory] for s in states]
    event_rates = sequence.events[0]/network.dt
    result = dict(label=label, input=inputs.tolist(), status='diagnostic_completed', fixed_point=fixed,
        full_state_residual_inf=float(np.max(np.abs(value-state))),
        mass_errors=[float(abs(v.sum()-1)) for v in masses], minimum_mass=float(min(v.min() for v in masses)),
        event_rates=event_rates.tolist(), renewal_rate_difference=float(np.max(np.abs(event_rates-fixed['stationary_rates']))),
        ambient_dimension=size, tangent_dimension=basis.shape[1], tangent_spectral_radius=radius,
        observed_radius_below_one=radius < 1, eigenpair_scaled_residual=eig_residual,
        eigenvector_condition_2=float(np.linalg.cond(eigenvectors)),
        ambient_eigenvalues_closest_to_one=[[float(z.real), float(z.imag)]
            for z in sorted(ambient, key=lambda z: abs(z-1))[:network.n]],
        conservation_jacobian_error=float(np.max(np.abs(conservation@jacobian-conservation))),
        tangent_mass_leakage=float(np.max(np.abs(conservation@jacobian@basis))),
        basis_orthogonality_error=float(np.max(np.abs(basis.T@basis-np.eye(basis.shape[1])))),
        vjp_residuals=dict(population=temporal_residual, controller=controller_residual),
        finite_difference=fd_record, tangent_power_norms=power_norms,
        parameters={key: dict(shape=list(v.shape), sha256=digest(v.tobytes())) for key, v in parameters.items()},
        work=dict(controller_scalar_inverse_calls=network.controller.scalar_solves_total-initial_counters[0],
            population_forward_solves=sum(c.forward_solves for c in network.cells)-initial_counters[1],
            population_adjoint_solves=sum(c.adjoint_solves for c in network.cells)-initial_counters[2],
            full_vjp_calls=size, stationary_banded_solves=fixed['stationary_banded_solves'],
            reduced_root_controller_adjoint_solves=fixed['controller_adjoint_solves']),
        timing=dict(fixed_point_wall_seconds=fixed_seconds, jacobian_wall_seconds=jacobian_seconds,
            fd_wall_seconds=fd_seconds, total_wall_seconds=time.perf_counter()-start,
            cpu_seconds=time.process_time()-cpu))
    arrays = dict(state=state, next_state=value, jacobian=jacobian, tangent_basis=basis,
        feasible_basis=feasible, tangent_jacobian=projected, tangent_fd=fd, eigenvalues=eigenvalues)
    arrays.update({'parameter_'+k: np.asarray(v) for k, v in parameters.items()})
    return result, arrays


def execute():
    start, cpu = time.perf_counter(), time.process_time()
    source_ids, env = identities(*EXTRA_SOURCES), environment()
    network = make_network()
    setup_calls = network.controller.scalar_solves_total
    zero = np.zeros(network.input_size)
    nearby = np.full(network.input_size, .05/np.sqrt(network.input_size))
    cases = [('default_zero', network.default_parameters(), zero),
             ('default_near_plus', network.default_parameters(), nearby),
             ('default_near_minus', network.default_parameters(), -nearby)]
    for seed in protocol()['seeds']:
        body, _ = initialize(network, seed)
        cases.append((f'pilot_seed_{seed}_initial_zero', body, zero))
    results, arrays = [], {}
    for label, parameters, inputs in cases:
        try:
            result, tensors = analyze(network, parameters, inputs, label)
            arrays.update({label+'__'+key: value for key, value in tensors.items()})
            results.append(result)
            print(json.dumps(dict(case=label, radius=result['tangent_spectral_radius'],
                fd_error=result['finite_difference']['maximum_scaled_vjp_difference'],
                wall_seconds=result['timing']['total_wall_seconds'])), flush=True)
        except Exception as error:
            results.append(dict(label=label, status='failed', error=dict(type=type(error).__name__,
                message=str(error), traceback=traceback.format_exc())))
    unchanged = identities(*EXTRA_SOURCES) == source_ids
    return dict(schema='hepta.hcsn.fixed-H.local-stability.v1',
        status='completed' if unchanged and all(r['status'] != 'failed' for r in results) else 'failed',
        source_sha256=source_ids, sources_unchanged=unchanged, environment=env,
        configuration=network.configuration(), cases=results,
        setup_scalar_inverse_calls=setup_calls,
        timing=dict(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu),
        interpretation=['no fitting, no real-data evaluation',
            'numerical local linearization at one resolved fixed point per case',
            'per-cell conserved-mass directions excluded before spectral evaluation',
            'nearby inputs are two finite sample points, not a certified input neighborhood',
            'binary64 spectra and residuals are not global or interval-validated stability proofs']), arrays


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    tensor_path = args.out.with_suffix('.npz')
    if args.out.exists() or tensor_path.exists():
        raise FileExistsError('use fresh output paths; retained evidence is not overwritten')
    result, tensors = execute()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(tensor_path, **tensors)
    result['tensor_artifact'] = dict(filename=tensor_path.name, sha256=digest(tensor_path.read_bytes()),
        arrays={key: dict(shape=list(value.shape), dtype=str(value.dtype), sha256=digest(value.tobytes()))
                for key, value in tensors.items()})
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(status=result['status'], output=str(args.out), cases=len(result['cases']),
                         wall_seconds=result['timing']['wall_seconds'])))
    raise SystemExit(0 if result['status'] == 'completed' else 1)
