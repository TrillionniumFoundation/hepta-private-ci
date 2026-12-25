"""Fixed-B input-induced Hopf checks for the new two-state PhaseCell.

Additive evidence: this does not modify or overwrite the earlier B-family
qualification. All input cases and root evaluations are retained.
"""
import os
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import time
import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
import mpmath as mp
from phase import BASE, PhaseCell
from qualify_phase import analytic_jet

HERE = Path(__file__).resolve().parent
CENTER = -.2
INPUT_INCREMENT = .005
BELOW_RADII = (.001, .005, .01)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def interval_equilibrium(cell, weight, drive, center):
    """Enclose the real formula equilibrium using global strict monotonicity."""
    mp.iv.dps = 60
    width = 1e-12
    lo, hi = center-width, center+width
    weight_iv, drive_iv = mp.iv.mpf(weight), mp.iv.mpf(drive)
    damping, restoring, epsilon, gamma = [mp.iv.mpf(v) for v in
        (cell.damping, cell.restoring, cell.epsilon, cell.gamma)]
    def residual(x):
        jet, _, _ = analytic_jet(mp.iv, cell, x)
        return drive_iv-(damping+1/gamma)*x-restoring*jet[0][0]-weight_iv*jet[0][1]
    left, right = residual(mp.iv.mpf(lo)), residual(mp.iv.mpf(hi))
    assert left.a > 0 and right.b < 0
    interval = mp.iv.mpf([lo, hi])
    jet, amplitude, negative_root = analytic_jet(mp.iv, cell, interval)
    bound = amplitude*(-negative_root)/2
    uniqueness = damping+1/gamma-weight_iv*bound
    slope = -damping-restoring*jet[1][0]-weight_iv*jet[1][1]
    trace = slope-epsilon*gamma
    determinant = epsilon*(1-gamma*slope)
    assert uniqueness.a > 0 and determinant.a > 0
    sign = 'negative' if trace.b < 0 else 'positive' if trace.a > 0 else 'unresolved'
    return dict(enclosure=[lo, hi], left_residual=str(left), right_residual=str(right),
                trace=str(trace), determinant=str(determinant),
                uniqueness_margin=str(uniqueness), trace_sign=sign)


def equilibrium(cell, weight, drive):
    if not math.isfinite(weight) or weight < 0 or not math.isfinite(drive):
        raise ValueError('finite nonnegative risk weight and finite input required')
    def residual(x):
        return drive-cell.equilibrium_drive(x, weight)
    center = brentq(residual, cell.boundary, cell.model.upper,
                    xtol=5e-324, rtol=4*math.ulp(1.), maxiter=200)
    jet = cell.jet(center)
    slope = -cell.damping-cell.restoring*jet[1, 0]-weight*jet[1, 1]
    trace = slope-cell.epsilon*cell.gamma
    determinant = cell.epsilon*(1-cell.gamma*slope)
    return dict(input=drive, equilibrium_x=center, equilibrium_v=center/cell.gamma,
                residual=residual(center), trace=float(trace), determinant=float(determinant),
                eigenvalues_real_parts=np.linalg.eigvals(
                    [[slope, -1.], [cell.epsilon, -cell.epsilon*cell.gamma]]).real.tolist(),
                interval=interval_equilibrium(cell, weight, drive, center))


def return_map(cell, center, weight, drive, radius):
    """Physical-coordinate solve at explicitly held input, with oriented section."""
    if not all(math.isfinite(v) for v in (center, weight, drive, radius)):
        raise ValueError('finite section arguments required')
    if weight < 0 or radius <= 0 or not cell.boundary < center < cell.model.upper:
        raise ValueError('interior center, positive radius and nonnegative weight required')
    a = cell.epsilon*cell.gamma
    omega = math.sqrt(cell.epsilon-a*a)
    period0 = 2*math.pi/omega
    initial = np.array([center+radius, center/cell.gamma+a*radius, 0.])
    def rhs(t, state):
        field = cell.rhs(t, state[:2], risk_weight=weight, drive=drive)
        _, _, c1, p1 = cell.channels(float(state[0]))
        divergence = -cell.damping-cell.restoring*c1-weight*p1-a
        return [field[0], field[1], divergence]
    def section(t, state):
        return (state[1]-center/cell.gamma-a*(state[0]-center))/omega
    section.direction = 1
    first = rhs(0., initial)
    initial_velocity = (first[1]-a*first[0])/omega
    if not initial_velocity > 0:
        raise ValueError('initial section velocity must be positive')
    result = solve_ivp(rhs, (0., 2*period0), initial, method='DOP853',
                       rtol=3e-12, atol=1e-13, max_step=period0/100,
                       events=section, dense_output=True)
    if not result.success:
        raise ArithmeticError(result.message)
    eligible = np.flatnonzero(result.t_events[0] > .1*period0)
    if len(eligible) == 0:
        raise ArithmeticError('no positive full section return resolved')
    index = int(eligible[0])
    period = float(result.t_events[0][index])
    endpoint = result.y_events[0][index]
    returned = float(endpoint[0]-center)
    if returned <= 0 or not .7*period0 < period < 1.5*period0:
        raise ArithmeticError('return is outside the specified near-Hopf contract')
    times = np.linspace(0., period, 513)
    samples = result.sol(times)
    state = samples[:2].T
    xx = state[:, 0]-center
    yy = (state[:, 1]-center/cell.gamma-a*xx)/omega
    angle = np.unwrap(np.arctan2(yy, xx))
    winding = float((angle[-1]-angle[0])/(2*math.pi))
    if abs(winding-1.) > 2e-9 or np.min(xx*xx+yy*yy) <= 0:
        raise ArithmeticError('the sampled return does not make one full turn')
    record = dict(radius=radius, returned_radius=returned, displacement=returned-radius,
                  period=period, initial_section_velocity=float(initial_velocity),
                  sampled_winding=winding, divergence_integral=float(endpoint[2]),
                  sampled_x_range=[float(state[:, 0].min()), float(state[:, 0].max())],
                  function_evaluations=result.nfev, rtol=3e-12, atol=1e-13)
    return record, times, state


def run():
    begin, cpu = time.perf_counter(), time.process_time()
    source_names = ['fixed_upper_cost_20261222/fixed_upper.py',
                    'fixed_upper_phase_20261222/phase.py',
                    'fixed_upper_phase_20261222/qualify_phase.py',
                    'fixed_upper_phase_20261222/qualify_input.py']
    sources = {name: sha((BASE/name).read_bytes()) for name in source_names}
    cell = PhaseCell()
    critical = cell.hopf(CENTER)
    weight = critical['critical_risk_weight']
    input_critical = cell.equilibrium_drive(CENTER, weight)
    equilibria = {name: equilibrium(cell, weight, input_critical+delta)
                  for name, delta in (('below', -INPUT_INCREMENT),
                                      ('critical', 0.), ('above', INPUT_INCREMENT))}
    assert equilibria['below']['interval']['trace_sign'] == 'negative'
    assert equilibria['above']['interval']['trace_sign'] == 'positive'
    assert abs(equilibria['critical']['trace']) < 2e-12
    assert critical['radial_cubic'] < 0
    assert critical['transversality_input_at_fixed_weight'] > 0
    tensors, stable_returns, total_rhs = {}, [], 0
    for i, radius in enumerate(BELOW_RADII):
        eq = equilibria['below']
        record, times, state = return_map(cell, eq['equilibrium_x'], weight, eq['input'], radius)
        assert record['displacement'] < 0
        stable_returns.append(record)
        total_rhs += record['function_evaluations']
        tensors[f'below_{i}_time'], tensors[f'below_{i}_state'] = times, state

    predicted = math.sqrt(critical['transversality_input_at_fixed_weight']*
                          INPUT_INCREMENT/(-critical['radial_cubic']))
    low, high = .25*predicted, 2*predicted
    cache, evaluations = {}, []
    def displacement(radius):
        nonlocal total_rhs
        if radius not in cache:
            eq = equilibria['above']
            result = return_map(cell, eq['equilibrium_x'], weight, eq['input'], radius)
            cache[radius] = result
            evaluations.append(result[0])
            total_rhs += result[0]['function_evaluations']
        return cache[radius][0]['displacement']
    low_value, high_value = displacement(low), displacement(high)
    assert low_value > 0 and high_value < 0
    radius, result = brentq(displacement, low, high, xtol=2e-12, rtol=1e-12,
                           full_output=True, maxiter=60)
    displacement(radius)
    orbit, times, state = cache[radius]
    multiplier = math.exp(orbit['divergence_integral'])
    assert result.converged and abs(orbit['displacement']) < 2e-11
    assert 0 < multiplier < 1
    assert cell.boundary < orbit['sampled_x_range'][0] < orbit['sampled_x_range'][1] < cell.model.upper
    tensors.update(orbit_time=times, orbit_state=state,
        orbit_channels=np.array([cell.channels(float(x))[:2] for x in state[:, 0]]))
    assert sources == {name: sha((BASE/name).read_bytes()) for name in source_names}
    report = dict(schema='hepta.hcsn.fixed-H.two-state-input-hopf.qualification.v1',
        status='passed', sources_sha256=sources, configuration=cell.configuration(),
        protocol=dict(fixed_risk_weight=weight, nominal_hopf_location=CENTER,
            critical_input=input_critical, input_increment=INPUT_INCREMENT,
            below_section_radii=list(BELOW_RADII), initial_orbit_radius_factors=[.25, 2.],
            selection='all three input cases and all chosen section/root evaluations retained',
            integrator='physical state with explicitly fixed drive; section uses current equilibrium',
            rounded_critical_point='floating-point Bc and ucrit; critical trace tolerance recorded'),
        hopf_reference=critical, equilibria=equilibria, below_threshold_returns=stable_returns,
        above_threshold_orbit=dict(**orbit, risk_weight=weight, drive=equilibria['above']['input'],
            equilibrium_x=equilibria['above']['equilibrium_x'],
            leading_radius_estimate=predicted, nontrivial_floquet_multiplier=multiplier,
            initial_bracket=[low, high], initial_bracket_displacements=[low_value, high_value],
            root_iterations=result.iterations, root_evaluations=evaluations),
        work=dict(return_map_solves=len(stable_returns)+len(evaluations),
                  rhs_evaluations=total_rhs, parameter_updates=0, data_samples_used=0),
        timing=dict(wall_seconds=time.perf_counter()-begin, cpu_seconds=time.process_time()-cpu),
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),
            python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
            mpmath=mp.__version__, platform=platform.platform(),
            git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE,text=True).strip()),
        interpretation=['fixed B and distinct actual equilibria under input variation',
            'interval formula signs enclose the exact-field equilibria within 1e-12 brackets',
            'the periodic orbit and Floquet multiplier use floating-point integration',
            'C1 extension, fixed b, no reset, refractory hold, or moving free boundary',
            'no real-data training or discrete BP qualification in this script'])
    return report, tensors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    tensor_path = args.output.with_suffix('.npz')
    if args.output.exists() or tensor_path.exists():
        raise FileExistsError('fresh report and tensor paths required')
    report, arrays = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(tensor_path, **arrays)
    report['tensor_artifact'] = dict(filename=tensor_path.name, sha256=sha(tensor_path.read_bytes()),
        arrays={name: dict(shape=list(value.shape), dtype=str(value.dtype), sha256=sha(value.tobytes()))
                for name, value in arrays.items()})
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],
        equilibria={k:dict(x=v['equilibrium_x'],trace=v['trace'],determinant=v['determinant'])
                    for k,v in report['equilibria'].items()},
        orbit_period=report['above_threshold_orbit']['period'],
        orbit_radius=report['above_threshold_orbit']['radius'],
        floquet=report['above_threshold_orbit']['nontrivial_floquet_multiplier'],
        work=report['work'],timing=report['timing'])))
