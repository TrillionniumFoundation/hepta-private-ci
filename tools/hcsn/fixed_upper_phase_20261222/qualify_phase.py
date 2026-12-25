"""Deterministic Hopf/return-map checks for the new two-state phase model."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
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
from scipy.optimize import brentq
import mpmath as mp
from phase import BASE, PhaseCell

HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def analytic_jet(ctx, cell, location):
    """Independent exponential formulas, evaluated at arbitrary precision."""
    mu, diffusion, discount, reward, delay, upper, reset = [ctx.mpf(v) for v in vars(cell.model).values()]
    boundary, x = ctx.mpf(cell.boundary), ctx.mpf(location)
    length, y = upper-boundary, x-boundary
    root = ctx.sqrt(mu*mu+4*diffusion*discount)
    rp, rn = (-mu+root)/(2*diffusion), (-mu-root)/(2*diffusion)
    z = ctx.exp((rn-rp)*length)
    aa = (1-ctx.exp(rn*length))*ctx.exp(-rp*length)/(1-z)
    bb = (1-ctx.exp(-rp*length))/(1-z)
    scale = reward/discount
    def call(arg):
        return scale*(arg-aa*(ctx.exp(rp*arg)-1)/rp-bb*(ctx.exp(rn*arg)-1)/rn)
    normalizer = call(length)
    def hit(arg):
        return (rp*ctx.exp(rn*arg)-rn*z*ctx.exp(rp*arg))/(rp-rn*z)
    h = hit(y)
    hreset = hit(reset-boundary)
    survival = ctx.exp(-discount*delay)
    amplitude = (1-survival)/(1-survival+survival*(1-hreset)**2)
    hn = rp*ctx.exp(rn*y)/(rp-rn*z)
    hp = -rn*z*ctx.exp(rp*y)/(rp-rn*z)
    h1, h2, h3 = rn*hn+rp*hp, rn**2*hn+rp**2*hp, rn**3*hn+rp**3*hp
    ap, bn = aa*ctx.exp(rp*y), bb*ctx.exp(rn*y)
    c0, p0 = call(y)/normalizer, amplitude*h*(2-h)
    c1, p1 = scale*(1-ap-bn)/normalizer, 2*amplitude*(1-h)*h1
    c2, p2 = -scale*(rp*ap+rn*bn)/normalizer, 2*amplitude*((1-h)*h2-h1*h1)
    c3, p3 = -scale*(rp**2*ap+rn**2*bn)/normalizer, 2*amplitude*((1-h)*h3-3*h1*h2)
    return [[c0, p0], [c1, p1], [c2, p2], [c3, p3]], amplitude, rn


def analytic_hopf(ctx, cell, xi):
    jet, amplitude, rn = analytic_jet(ctx, cell, xi)
    damping, restoring, epsilon, gamma = [ctx.mpf(v) for v in
        (cell.damping, cell.restoring, cell.epsilon, cell.gamma)]
    a = epsilon*gamma
    omega2 = epsilon-a*a
    critical = (a+damping+restoring*jet[1][0])/(-jet[1][1])
    f2, f3 = -restoring*jet[2][0]-critical*jet[2][1], -restoring*jet[3][0]-critical*jet[3][1]
    coefficient = (f3+a/omega2*f2*f2)/16
    slope = amplitude*(-rn)/2
    return dict(critical_risk_weight=critical, omega_squared=omega2, radial_cubic=coefficient,
        f_second=f2, f_third=f3, transversality=-jet[1][1]/2,
        unique_equilibrium_margin=damping+1/gamma-critical*slope,
        unique_equilibrium_upper_weight=(damping+1/gamma)/slope)


def qualify():
    begin, cpu = time.perf_counter(), time.process_time()
    names = ['fixed_upper_cost_20261222/fixed_upper.py',
             'fixed_upper_phase_20261222/phase.py', 'fixed_upper_phase_20261222/qualify_phase.py']
    sources = {name: digest((BASE/name).read_bytes()) for name in names}
    cell = PhaseCell()
    locations = [-.48, -.4, -.2, 0., .2, .5, 1., 1.5]
    rows, max_jet_error, max_diff_error, max_precision_change = [], 0., mp.mpf(0), mp.mpf(0)
    mp.iv.dps = 60
    for xi in locations:
        actual = cell.hopf(xi)
        with mp.workdps(80):
            reference_jet, _, _ = analytic_jet(mp, cell, xi)
            hp80 = analytic_hopf(mp, cell, xi)
            for channel in range(2):
                for order in range(1, 4):
                    derivative = mp.diff(lambda x: analytic_jet(mp, cell, x)[0][0][channel],
                                         mp.mpf(xi), order)
                    difference = abs(derivative-reference_jet[order][channel])/(1+abs(derivative))
                    max_diff_error = max(max_diff_error, difference)
            numeric = np.array([[float(value) for value in row] for row in reference_jet])
            max_jet_error = max(max_jet_error, float(np.max(np.abs(cell.jet(xi)-numeric)/(1+np.abs(numeric)))))
        with mp.workdps(160):
            hp160 = analytic_hopf(mp, cell, xi)
            change = max(abs(hp160[key]-hp80[key])/(1+abs(hp160[key])) for key in hp160)
            max_precision_change = max(max_precision_change, change)
            decimal_reference = {key: mp.nstr(value, 75) for key, value in hp160.items()}
        enclosure = analytic_hopf(mp.iv, cell, xi)
        sign = ('negative' if enclosure['radial_cubic'].b < 0 else
                'positive' if enclosure['radial_cubic'].a > 0 else 'unresolved')
        assert sign != 'unresolved'
        assert enclosure['omega_squared'].a > 0 and enclosure['transversality'].a > 0
        rows.append(dict(**actual, high_precision=decimal_reference,
                         interval_60_digits={key: str(value) for key, value in enclosure.items()},
                         interval_cubic_sign=sign))
    assert max_jet_error < 2e-12 and max_diff_error < mp.mpf('1e-55')
    assert max_precision_change < mp.mpf('1e-65')
    assert rows[0]['interval_cubic_sign'] == 'positive' and rows[4]['interval_cubic_sign'] == 'negative'

    returns, total_evaluations = [], 0
    for xi, radii in ((.2, (.01, .005, .0025)), (-.48, (.002, .001, .0005))):
        info = cell.hopf(xi)
        checks = []
        for radius in radii:
            record, _, _ = cell.poincare(xi, info['critical_risk_weight'], radius)
            total_evaluations += record['function_evaluations']
            estimate = record['displacement']/radius**3*info['omega']/(2*math.pi)
            relative = abs(estimate-info['radial_cubic'])/abs(info['radial_cubic'])
            assert estimate*info['radial_cubic'] > 0
            checks.append(dict(**record, cubic_estimate=estimate, relative_cubic_error=relative))
        assert checks[-1]['relative_cubic_error'] < .05
        returns.append(dict(xi=xi, exact_formula_cubic=info['radial_cubic'], checks=checks))

    xi = .2
    info = cell.hopf(xi)
    risk_weight = info['critical_risk_weight']+.02
    radial_linear = info['transversality_fixed_equilibrium']*.02
    predicted_radius = math.sqrt(radial_linear/(-info['radial_cubic']))
    low, high = .25*predicted_radius, 2*predicted_radius
    orbit_evaluations, cache = [], {}
    def displacement(radius):
        nonlocal total_evaluations
        if radius not in cache:
            result = cell.poincare(xi, risk_weight, radius)
            cache[radius] = result
            orbit_evaluations.append(result[0])
            total_evaluations += result[0]['function_evaluations']
        return cache[radius][0]['displacement']
    low_value, high_value = displacement(low), displacement(high)
    assert low_value > 0 and high_value < 0
    radius, root_info = brentq(displacement, low, high, xtol=2e-12, rtol=1e-12,
                              full_output=True, maxiter=60)
    displacement(radius)
    orbit, times, physical = cache[radius]
    multiplier = math.exp(orbit['divergence_integral'])
    assert root_info.converged and abs(orbit['displacement']) < 2e-11
    assert 0 < multiplier < 1
    assert orbit['minimum_sampled_x'] > cell.boundary and orbit['maximum_sampled_x'] < cell.model.upper
    jet_iv, amplitude_iv, rn_iv = analytic_jet(mp.iv, cell, xi)
    bb = mp.iv.mpf(risk_weight)
    damping, restoring, epsilon, gamma = [mp.iv.mpf(v) for v in
        (cell.damping, cell.restoring, cell.epsilon, cell.gamma)]
    unique_margin = damping+1/gamma-bb*amplitude_iv*(-rn_iv)/2
    trace = -damping-restoring*jet_iv[1][0]-bb*jet_iv[1][1]-epsilon*gamma
    determinant = epsilon*(1-gamma*(-damping-restoring*jet_iv[1][0]-bb*jet_iv[1][1]))
    assert unique_margin.a > 0 and trace.a > 0 and determinant.a > 0

    # Endpoint slopes vanish on both sides; values use the required constant
    # continuation. Higher derivatives are intentionally not asserted at joins.
    endpoint = []
    for x in (cell.boundary-1, cell.boundary, cell.model.upper, cell.model.upper+1):
        c, p, c1, p1 = cell.channels(x)
        assert c1 == 0 and p1 == 0 and 0 <= c <= 1 and 0 <= p <= cell.risk_amplitude
        endpoint.append(dict(x=x, call=c, risk=p, call_slope=c1, risk_slope=p1))
    assert sources == {name: digest((BASE/name).read_bytes()) for name in names}
    report = dict(schema='hepta.hcsn.fixed-H.two-state-phase.qualification.v1', status='passed',
        sources_sha256=sources, configuration=cell.configuration(),
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),
            python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
            mpmath=mp.__version__, platform=platform.platform(),
            git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE,text=True).strip()),
        all_exploratory_locations=rows,
        independent_derivatives=dict(maximum_scaled_binary64_jet_error=max_jet_error,
            maximum_scaled_mp_diff_error=mp.nstr(max_diff_error, 20),
            maximum_scaled_80_to_160_digit_change=mp.nstr(max_precision_change, 20)),
        critical_return_maps=returns, endpoint_constant_extension=endpoint,
        periodic_orbit=dict(**orbit, xi=xi, risk_weight=risk_weight,
            drive=cell.equilibrium_drive(xi, risk_weight), predicted_leading_radius=predicted_radius,
            section_radius=radius, nontrivial_floquet_multiplier=multiplier,
            root_iterations=root_info.iterations, initial_bracket=[low, high],
            initial_bracket_displacements=[low_value, high_value], root_evaluations=orbit_evaluations,
            interval_unique_equilibrium_margin=str(unique_margin),
            interval_equilibrium_trace=str(trace), interval_equilibrium_determinant=str(determinant)),
        work=dict(ode_function_evaluations=total_evaluations, ode_return_map_solves=6+len(orbit_evaluations),
                  real_data_training=False, discrete_bp_qualified=False),
        timing=dict(wall_seconds=time.perf_counter()-begin, cpu_seconds=time.process_time()-cpu),
        interpretation=['new two-state deterministic dynamics, not the original finance or renewal law',
            'the Hopf B family adjusts drive so the chosen equilibrium location stays fixed',
            'negative and positive cubic examples are both retained',
            'interval signs use the installed mpmath interval backend at 60 digits',
            'the periodic orbit is a floating-point return-map solve, not an interval-validated orbit',
            'C1 endpoint extension does not claim global C2 or biological spikes',
            'numerical dynamics and model-time units are not long-duration wall-clock research'])
    tensors = dict(orbit_time=times, orbit_state=physical,
        orbit_channels=np.array([cell.channels(float(x))[:2] for x in physical[:, 0]]))
    return report, tensors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    tensor_path = args.output.with_suffix('.npz')
    if args.output.exists() or tensor_path.exists():
        raise FileExistsError('use fresh output paths')
    report, tensors = qualify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(tensor_path, **tensors)
    report['tensor_artifact'] = dict(filename=tensor_path.name, sha256=digest(tensor_path.read_bytes()))
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'], derivative_error=report['independent_derivatives'],
        orbit_radius=report['periodic_orbit']['section_radius'],
        period=report['periodic_orbit']['period'],
        floquet=report['periodic_orbit']['nontrivial_floquet_multiplier'],
        wall_seconds=report['timing']['wall_seconds'])))
