"""The single prospective BVP/gauge/alpha experiment in PROTOCOL.json.

The direct physical forward solver below is written for this verification and
does not call a previous population solver or evolve a gauge-transformed state.
"""
from dataclasses import replace
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.integrate import quad, solve_bvp
from scipy.sparse import diags
from scipy.sparse.linalg import expm_multiply

import gauge_channels as analytic


HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def convert(obj):
    if isinstance(obj, dict):
        return {key: convert(value) for key, value in obj.items()}
    if isinstance(obj, (tuple, list)):
        return [convert(value) for value in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.generic):
        return obj.item()
    return obj


def physical_H(y, p):
    """Independent elementary branch evaluation used only by the verifier."""
    z = p.L-np.asarray(y)
    if p.alpha > 0:
        return np.cosh(np.sqrt(p.alpha)*z)
    if p.alpha < 0:
        return np.cos(np.sqrt(-p.alpha)*z)
    return np.ones_like(z)


def physical_mu(y, p):
    z = p.L-np.asarray(y)
    if p.alpha > 0:
        k = np.sqrt(p.alpha)
        return -2*p.D*k*np.tanh(k*z)
    if p.alpha < 0:
        k = np.sqrt(-p.alpha)
        return 2*p.D*k*np.tan(k*z)
    return np.zeros_like(z)


def load_old_channels():
    path = HERE.parent/'dual_channel_closed_form'/'analytic_channels.py'
    spec = importlib.util.spec_from_file_location('frozen_linear_channels_for_gauge_check', path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod, path


def static_check(p, b, protocol):
    spec = protocol['static']
    mesh = np.linspace(b, p.L, spec['bvp_initial_nodes'])
    sites = np.linspace(b, p.L, spec['comparison_sites'])
    options = dict(tol=spec['bvp_tolerance'], max_nodes=spec['bvp_max_nodes'])

    def value_ode(y, v):
        return np.vstack((v[1], (p.r*v[0]-(y-p.c)-physical_mu(y, p)*v[1])/p.D))

    def hit_ode(y, v):
        return np.vstack((v[1], (p.r*v[0]-physical_mu(y, p)*v[1])/p.D))

    def mean_ode(y, v):
        return np.vstack((v[1], (-1-physical_mu(y, p)*v[1])/p.D))

    value = solve_bvp(value_ode, lambda vl, vr: np.asarray([vl[1], vr[1]]),
                      mesh, np.zeros((2, len(mesh))), **options)
    hit_guess = np.vstack((np.linspace(1., .5, len(mesh)), np.zeros_like(mesh)))
    hit = solve_bvp(hit_ode, lambda vl, vr: np.asarray([vl[0]-1, vr[1]]),
                    mesh, hit_guess, **options)
    mean = solve_bvp(mean_ode, lambda vl, vr: np.asarray([vl[0], vr[1]]),
                     mesh, np.zeros((2, len(mesh))), **options)
    e = analytic.evaluate(b, sites, p)
    endpoints = analytic.evaluate(b, np.asarray([b, p.L]), p)
    comp = analytic.compile_boundary(b, p, require_positive_cost=False)
    if float(comp['K']) > 0:
        recovered = analytic.solve_boundary_for_cost(float(comp['K']), spec['cost_inverse_bracket'], p)
    else:
        recovered = None
    mu = physical_mu(sites, p)
    residual_u = p.D*e['dyy']['U']+mu*e['dy']['U']-p.r*e['U']+sites-p.c
    residual_h = p.D*e['dyy']['h']+mu*e['dy']['h']-p.r*e['h']
    lower_sites = np.linspace(p.ell, b, spec['comparison_sites'])
    action_pde = lower_sites-p.c-p.r*float(e['U_at_b'])
    qvi_max = max(0., float(np.max(residual_u)), float(np.max(-e['C'])), float(np.max(action_pde)))
    mass = (quad(lambda y: float(analytic.stationary_density(b, y, p)), b, p.a,
                 epsabs=1e-11, epsrel=1e-11)[0]
            +quad(lambda y: float(analytic.stationary_density(b, y, p)), p.a, p.L,
                  epsabs=1e-11, epsrel=1e-11)[0]+p.d*float(e['rate']))
    alpha_fd = []
    for eps in spec['alpha_fd_epsilons']:
        plus = analytic.evaluate(b, sites, replace(p, alpha=p.alpha+eps))
        minus = analytic.evaluate(b, sites, replace(p, alpha=p.alpha-eps))
        errs = {}
        for name in spec['derivative_channels']:
            fd = (np.asarray(plus[name])-np.asarray(minus[name]))/(2*eps)
            tangent = np.asarray(e['dalpha'][name])
            errs[name] = float(np.max(np.abs(fd-tangent)/(1+np.abs(tangent))))
        alpha_fd.append(dict(epsilon=eps, scaled_max_errors=errs, maximum=max(errs.values())))
    g = analytic.gauge(np.linspace(p.ell, p.L, spec['comparison_sites']), p)
    cost_bracket = [float(analytic.compile_boundary(v, p, False)['K'])
                    for v in spec['cost_inverse_bracket']]
    return dict(
        alpha=p.alpha,
        bvp_statuses=[int(value.status), int(hit.status), int(mean.status)],
        bvp_nodes=[len(value.x), len(hit.x), len(mean.x)],
        bvp_messages=[value.message, hit.message, mean.message],
        value_bvp_max_abs_error=float(np.max(np.abs(value.sol(sites)[0]-e['U']))),
        hit_bvp_max_abs_error=float(np.max(np.abs(hit.sol(sites)[0]-e['h']))),
        mean_hit_bvp_max_abs_error=abs(float(mean.sol(p.a)[0])-float(e['mean_hit'])),
        equation_boundary_max_abs_residual=max(float(np.max(np.abs(residual_u))),
                                              float(np.max(np.abs(residual_h))),
                                              float(np.max(np.abs(endpoints['dy']['U']))),
                                              abs(float(endpoints['dy']['h'][-1]))),
        min_continuation=float(np.min(e['C'])),
        min_interior_U_derivative=float(np.min(e['dy']['U'][1:-1])),
        lower_smoothfit_curvature=float(e['Uyy_at_b']),
        qvi_max_positive_residual=qvi_max,
        compiled=comp,
        recovered_boundary=recovered,
        cost_inverse_abs_error=None if recovered is None else abs(recovered-b),
        costs_at_fixed_bracket=cost_bracket,
        mean_hit=float(e['mean_hit']), rate=float(e['rate']),
        stationary_total_mass=mass, stationary_mass_abs_error=abs(mass-1),
        alpha_finite_differences=alpha_fd,
        admissibility=dict(H_min=float(np.min(g['H'])), mu_prime_max=float(np.max(g['muy'])),
                           r_plus_lambda=p.r+p.D*p.alpha, maximum_mu_identity_residual=float(
                               np.max(np.abs(p.D*g['muyy']+g['mu']*g['muy'])))),
        sites=sites, U=e['U'], h=e['h'], N=e['N'],
        bvp_U=value.sol(sites)[0], bvp_h=hit.sol(sites)[0])


def gaussian_y(t, y, z, D, L):
    def derivative(x):
        return -x/(2*D*t)*np.exp(-x*x/(4*D*t))/np.sqrt(4*np.pi*D*t)
    return derivative(y-z)+derivative(y+z-2*L)


def bernoulli(x):
    x = np.asarray(x, dtype=float)
    small = np.abs(x) < 1e-5
    out = np.empty_like(x)
    z = x[small]
    out[small] = 1-z/2+z*z/12-z**4/720
    out[~small] = x[~small]/np.expm1(x[~small])
    return out


def gauge_check(p, b, protocol):
    spec = protocol['gauge']
    nu = np.pi/(2*(p.L-b))
    norm = quad(lambda y: float(physical_H(y, p))*np.sin(nu*(y-b)), b, p.L,
                epsabs=1e-12, epsrel=1e-12)[0]
    amplitude = 1/norm
    decay = p.D*(nu*nu+p.alpha)
    Hb = float(physical_H(b, p))
    exact_flux = lambda t: p.D*amplitude*Hb*nu*np.exp(-decay*t)
    volterra = []
    for t in spec['volterra_identity_times']:
        init_d = quad(lambda z: gaussian_y(t, b, z, p.D, p.L)*amplitude*np.sin(nu*(z-b)),
                      b, p.L, epsabs=spec['quadrature_abs_rel_tolerance'],
                      epsrel=spec['quadrature_abs_rel_tolerance'])[0]
        g = 2*p.D*Hb*np.exp(-p.D*p.alpha*t)*init_d

        def integrand(s):
            if s == t:
                return 0.
            factor = float(analytic.physical_kernel_factor(t, s, b, b, p)['value'])
            return factor*(-2*p.D*gaussian_y(t-s, b, b, p.D, p.L))*exact_flux(s)

        convolution = quad(integrand, 0., t,
                           epsabs=spec['quadrature_abs_rel_tolerance'],
                           epsrel=spec['quadrature_abs_rel_tolerance'])[0]
        volterra.append(dict(time=t, exact_flux=exact_flux(t), initial_term=g,
                             sink_convolution=convolution,
                             residual=exact_flux(t)-g-convolution))

    direct = []
    roots, weights = leggauss(spec['initial_cell_mass_quadrature_order'])
    T = spec['direct_physical_fp_time']
    for n in spec['direct_physical_fp_cells']:
        width = (p.L-b)/n
        faces = b+width*np.arange(n+1)
        pe = physical_mu(faces[1:-1], p)*width/p.D
        right_rates = p.D/width**2*bernoulli(-pe)
        left_rates = p.D/width**2*bernoulli(pe)
        lower_loss_rate = float(2*p.D/width**2*bernoulli(physical_mu(b, p)*width/(2*p.D)))
        diagonal = np.zeros(n)
        diagonal[:-1] -= right_rates
        diagonal[1:] -= left_rates
        diagonal[0] -= lower_loss_rate
        generator = diags([right_rates, diagonal, left_rates], [-1, 0, 1], shape=(n, n), format='csc')
        sites = (faces[:-1, None]+faces[1:, None])/2+width/2*roots[None, :]
        initial = (amplitude*physical_H(sites, p)*np.sin(nu*(sites-b)))@(weights*width/2)
        actual = expm_multiply(generator*T, initial)
        exact = np.exp(-decay*T)*initial
        numerical_flux = lower_loss_rate*actual[0]
        direct.append(dict(cells=n, initial_total_mass=float(np.sum(initial)),
                           min_final_cell_mass=float(np.min(actual)),
                           final_total_mass=float(np.sum(actual)), exact_final_mass=float(np.sum(exact)),
                           relative_cell_mass_l1_error=float(np.sum(np.abs(actual-exact))/np.sum(exact)),
                           numerical_flux=float(numerical_flux), exact_flux=float(exact_flux(T)),
                           relative_flux_error=float(abs(numerical_flux-exact_flux(T))/exact_flux(T)),
                           initial_cell_masses=initial, final_cell_masses=actual, exact_final_cell_masses=exact))
    return dict(alpha=p.alpha, normalized_amplitude=amplitude, decay_rate=decay,
                volterra_identity=volterra, direct_physical_fp=direct)


def run(output):
    if output.exists():
        raise FileExistsError('Refuse to overwrite an existing scientific result.')
    wall, cpu = time.perf_counter(), time.process_time()
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    ps = protocol['parameters']
    fixed = {key: ps[key] for key in ['D', 'r', 'c', 'ell', 'L', 'a', 'd']}
    static, forward = [], []
    for alpha in ps['alphas']:
        p = analytic.Parameters(**fixed, alpha=alpha)
        static.append(static_check(p, ps['b'], protocol))
        forward.append(gauge_check(p, ps['b'], protocol))
    old, old_path = load_old_channels()
    old_p = old.Parameters(**{key: ps[key] for key in ['D', 'r', 'c', 'L', 'a', 'd']})
    sites = np.linspace(ps['b'], ps['L'], protocol['static']['comparison_sites'])
    old_e = old.evaluate(ps['b'], sites, old_p)
    new_e = analytic.evaluate(ps['b'], sites, analytic.Parameters(**fixed, alpha=0.))
    zero_errors = {key: float(np.max(np.abs(np.asarray(old_e[key])-np.asarray(new_e[key]))))
                   for key in ['U', 'C', 'h', 'N', 'K']}
    g = protocol['gates']
    flat_fd = [item['maximum'] for v in static for item in v['alpha_finite_differences']]
    gates = {
        'all_bvps_success': all(v['bvp_statuses'] == [0, 0, 0] for v in static),
        'value_bvp_max_abs_error': max(v['value_bvp_max_abs_error'] for v in static) <= g['value_bvp_max_abs_error'],
        'hit_bvp_max_abs_error': max(v['hit_bvp_max_abs_error'] for v in static) <= g['hit_bvp_max_abs_error'],
        'mean_hit_bvp_max_abs_error': max(v['mean_hit_bvp_max_abs_error'] for v in static) <= g['mean_hit_bvp_max_abs_error'],
        'analytic_equation_boundary_max_abs_residual': max(v['equation_boundary_max_abs_residual'] for v in static) <= g['analytic_equation_boundary_max_abs_residual'],
        'positive_compiled_cost': all(v['compiled']['K'] > 0 for v in static),
        'cost_inverse_max_abs_error': all(v['cost_inverse_abs_error'] is not None and v['cost_inverse_abs_error'] <= g['cost_inverse_max_abs_error'] for v in static),
        'qvi_max_positive_residual': max(v['qvi_max_positive_residual'] for v in static) <= g['qvi_max_positive_residual'],
        'stationary_mass_max_abs_error': max(v['stationary_mass_abs_error'] for v in static) <= g['stationary_mass_max_abs_error'],
        'alpha_zero_existing_channel_max_abs_error': max(zero_errors.values()) <= g['alpha_zero_existing_channel_max_abs_error'],
        'all_alpha_fd_scaled_max_error': max(flat_fd) <= g['all_alpha_fd_scaled_max_error'],
        'gauge_volterra_max_abs_residual': max(abs(t['residual']) for v in forward for t in v['volterra_identity']) <= g['gauge_volterra_max_abs_residual'],
        'direct_fp_finest_relative_cell_mass_l1_error': max(v['direct_physical_fp'][-1]['relative_cell_mass_l1_error'] for v in forward) <= g['direct_fp_finest_relative_cell_mass_l1_error'],
        'direct_fp_finest_relative_flux_error': max(v['direct_physical_fp'][-1]['relative_flux_error'] for v in forward) <= g['direct_fp_finest_relative_flux_error'],
        'direct_fp_error_strictly_decreases_on_all_retained_grids': all(
            all(v['direct_physical_fp'][i+1][metric] < v['direct_physical_fp'][i][metric]
                for i in range(len(v['direct_physical_fp'])-1))
            for v in forward for metric in ['relative_cell_mass_l1_error', 'relative_flux_error']),
        'direct_fp_min_cell_mass_lower_tolerance': min(z['min_final_cell_mass'] for v in forward for z in v['direct_physical_fp']) >= g['direct_fp_min_cell_mass_lower_tolerance']
    }
    result = dict(schema='hcsn-gauge-nonlinear-generator-result-v1',
                  scientific_run='first fixed-protocol run; all specified parameters, epsilons and grids retained',
                  source_sha256={name: sha(HERE/name) for name in ['PROTOCOL.json', 'gauge_channels.py', 'verify_gauge.py']},
                  frozen_reference_sha256={str(old_path.relative_to(HERE.parent)): sha(old_path)},
                  static=static, gauge_forward=forward, alpha_zero_existing_channel_errors=zero_errors,
                  gates=gates, all_gates_pass=all(gates.values()),
                  cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
                  limitations=protocol['scope'])
    output.write_text(json.dumps(convert(result), indent=2, allow_nan=False)+'\n')
    print(json.dumps(convert(dict(output=str(output), gates=gates, all_gates_pass=all(gates.values()),
                                  cpu_seconds=result['cpu_seconds'], wall_seconds=result['wall_seconds'])), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=HERE/'RESULTS.json')
    run(parser.parse_args().output)
