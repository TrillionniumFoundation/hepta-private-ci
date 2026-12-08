"""One fixed manufactured-boundary direction check; no training or PDE grid.

The theorem concerns a continuum Frechet derivative. This utility checks its
written formulas after one declared Volterra time quadrature. It does not
replace that proof or assert an independently solved fixed-forcing feedback.
"""
import argparse
from pathlib import Path
import hashlib
import json
import time

import numpy as np
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE/'PROTOCOL.json').read_text())


def phi(x):
    return np.exp(-.5*x*x)/np.sqrt(2*np.pi)


def gaussian(interval, distance, D):
    return np.exp(-distance*distance/(4*D*interval))/np.sqrt(4*np.pi*D*interval)


def Fx(interval, distance, D):
    return gaussian(interval, distance, D)/interval*(1-distance*distance/(2*D*interval))


def profile_constants(b0, p, h0):
    Z = p['L']-b0
    A = 1/(1/3+p['d']*p['D']/Z**2)
    dA = -A*A*2*p['d']*p['D']*h0/Z**3
    eta = p['D']*A/Z**2
    deta = p['D']*(dA/Z**2+2*A*h0/Z**3)
    return Z, A, dA, eta, deta


def initial_forcing(times, b, h, p):
    """Exact Gaussian integral for the compact even-reflected parabola.

    The initial physical derivative equals A*(L-y)/Z0^3 on
    [b0,2L-b0]. Its convolution gives g_initial=2D A_y.
    """
    Z, A, dA, eta, deta = profile_constants(b[0], p, h[0])
    known, direction = np.empty_like(times), np.empty_like(times)
    known[0], direction[0] = eta, deta
    t = times[1:]
    sigma = np.sqrt(2*p['D']*t)
    lower = (b[0]-b[1:])/sigma
    upper = (2*p['L']-b[0]-b[1:])/sigma
    lower_direction = (h[0]-h[1:])/sigma
    upper_direction = (-h[0]-h[1:])/sigma
    probability = ndtr(upper)-ndtr(lower)
    probability_direction = phi(upper)*upper_direction-phi(lower)*lower_direction
    integral = (p['L']-b[1:])*probability+sigma*(phi(upper)-phi(lower))
    integral_direction = (-h[1:]*probability+(p['L']-b[1:])*probability_direction
                          +sigma*(-upper*phi(upper)*upper_direction
                                  +lower*phi(lower)*lower_direction))
    coefficient = A/Z**3
    coefficient_direction = dA/Z**3+3*A*h[0]/Z**4
    known[1:] = 2*p['D']*coefficient*integral
    direction[1:] = 2*p['D']*(coefficient_direction*integral
                              +coefficient*integral_direction)
    return known, direction, (Z, A, dA, eta, deta)


def solve(epsilon=0., tangent=True):
    p = PROTOCOL['parameters']
    times = np.linspace(0., p['T'], p['time_steps']+1)
    dt = p['T']/p['time_steps']
    refractory_steps = int(round(p['d']/dt))
    transmission_steps = int(round(p['delta']/dt))
    if not (refractory_steps >= 1 and transmission_steps >= 1
            and abs(refractory_steps*dt-p['d']) < 1e-14
            and abs(transmission_steps*dt-p['delta']) < 1e-14):
        raise ValueError('The declared physical delays must be exact integer grid shifts.')
    h = .04+.03*times+.02*np.sin(3*np.pi*times/p['T'])
    hprime = .03+.02*3*np.pi/p['T']*np.cos(3*np.pi*times/p['T'])
    b = -.7+.12*np.sin(2*np.pi*times/p['T'])+.05*times+epsilon*h
    bprime = .12*2*np.pi/p['T']*np.cos(2*np.pi*times/p['T'])+.05+epsilon*hprime
    if np.any(b <= p['ell']) or np.any(b >= p['u']):
        raise ValueError('The prescribed perturbed boundary left its strict guard.')
    initial, dinitial, constants = initial_forcing(times, b, h, p)
    Z, A, dA, eta, deta = constants
    flux, dflux = np.empty_like(times), np.empty_like(times)
    flux[0], dflux[0] = eta, deta
    known, dknown = initial.copy(), dinitial.copy()
    minimum_diagonal = 1.
    for i in range(1, len(times)):
        interval = times[i]-times[:i]
        difference = b[i]-b[:i]
        image = b[i]+b[:i]-2*p['L']
        kernel = ((difference/interval)*gaussian(interval, difference, p['D'])
                  +(image/interval)*gaussian(interval, image, p['D']))
        weighted = np.sqrt(interval)*kernel
        dweighted = np.sqrt(interval)*(
            Fx(interval, difference, p['D'])*(h[i]-h[:i])
            +Fx(interval, image, p['D'])*(h[i]+h[:i]))

        # Reset-source kernel is smooth at its t=s endpoint because a-b has a gap.
        source_index = np.arange(i)-refractory_steps
        source_values = np.full(i, eta)
        source_directions = np.full(i, deta)
        nonnegative = source_index >= 0
        source_values[nonnegative] = flux[source_index[nonnegative]]
        source_directions[nonnegative] = dflux[source_index[nonnegative]]
        source_direct = b[i]-p['a']
        source_image = b[i]+p['a']-2*p['L']
        source_kernel = (-(source_direct/interval)*gaussian(interval, source_direct, p['D'])
                         -(source_image/interval)*gaussian(interval, source_image, p['D']))
        source_kernel_direction = -h[i]*(Fx(interval, source_direct, p['D'])
                                         +Fx(interval, source_image, p['D']))
        source_weights = np.ones(i)
        source_weights[0] = .5
        known[i] += dt*np.sum(source_weights*source_kernel*source_values)
        dknown[i] += dt*np.sum(source_weights*(source_kernel_direction*source_values
                                              +source_kernel*source_directions))

        # Integrate 1/sqrt(t-s) exactly and linearly interpolate its smooth factor.
        root_left = np.sqrt(times[i]-times[:i])
        root_right = np.sqrt(times[i]-times[1:i+1])
        width = np.diff(times[:i+1])
        total_root = root_left+root_right
        root_difference = width/total_root
        left = (2/3)*root_difference*(root_left+2*root_right)/total_root
        right = (2/3)*root_difference*(2*root_left+root_right)/total_root
        diagonal_weighted = bprime[i]/np.sqrt(4*np.pi*p['D'])
        ddiagonal_weighted = hprime[i]/np.sqrt(4*np.pi*p['D'])
        diagonal = 1-right[-1]*diagonal_weighted
        if not np.isfinite(diagonal) or diagonal <= 0:
            raise ArithmeticError('Nonpositive collocation diagonal; no adaptive mesh change.')
        minimum_diagonal = min(minimum_diagonal, float(diagonal))
        numerator = (known[i]+np.sum(left*weighted*flux[:i])
                     +np.sum(right[:-1]*weighted[1:]*flux[1:i]))
        flux[i] = numerator/diagonal
        derivative_numerator = (dknown[i]
            +np.sum(left*(dweighted*flux[:i]+weighted*dflux[:i]))
            +np.sum(right[:-1]*(dweighted[1:]*flux[1:i]+weighted[1:]*dflux[1:i]))
            +right[-1]*ddiagonal_weighted*flux[i])
        dflux[i] = derivative_numerator/diagonal

    delayed_index = np.arange(len(times))-transmission_steps
    delayed_flux = np.full_like(times, eta)
    delayed_direction = np.full_like(times, deta)
    nonnegative = delayed_index >= 0
    delayed_flux[nonnegative] = flux[delayed_index[nonnegative]]
    delayed_direction[nonnegative] = dflux[delayed_index[nonnegative]]
    mobility = (b-p['ell'])*(p['u']-b)/(p['u']-p['ell'])
    mobility_b = (p['ell']+p['u']-2*b)/(p['u']-p['ell'])
    qprime = bprime/mobility
    dqprime = hprime/mobility-bprime*mobility_b*h/mobility**2
    forcing = p['tau']*qprime-p['beta']-p['B']*b-p['W']*delayed_flux+b
    forcing_direction = p['tau']*dqprime+(1-p['B'])*h-p['W']*delayed_direction
    for array in (flux, dflux, forcing, forcing_direction):
        if not np.all(np.isfinite(array)):
            raise ArithmeticError('Nonfinite directional quadrature output.')
    return {'times': times, 'b': b, 'bprime': bprime, 'h': h, 'hprime': hprime,
            'J': flux, 'j': dflux, 'forcing': forcing, 'forcing_direction': forcing_direction,
            'known': known, 'known_direction': dknown,
            'eta': eta, 'eta_direction': deta,
            'initial_amplitude': A, 'initial_amplitude_direction': dA,
            'initial_mass': A/3+p['d']*eta,
            'initial_mass_direction': dA/3+p['d']*deta,
            'minimum_collocation_diagonal': minimum_diagonal,
            'refractory_steps': refractory_steps, 'transmission_steps': transmission_steps}


def run():
    started = time.perf_counter()
    if hashlib.sha256((HERE/'THEORY.md').read_bytes()).hexdigest() != PROTOCOL['analytic_draft_sha256']:
        raise RuntimeError('The initial analytic draft identity changed before its fixed check.')
    base = solve()
    records = []
    for epsilon in PROTOCOL['finite_difference_steps']:
        plus, minus = solve(epsilon, False), solve(-epsilon, False)
        flux_fd = (plus['J']-minus['J'])/(2*epsilon)
        forcing_fd = (plus['forcing']-minus['forcing'])/(2*epsilon)
        records.append({'epsilon': epsilon,
            'flux_fd_max_error': float(np.max(np.abs(flux_fd-base['j']))),
            'forcing_fd_max_error': float(np.max(np.abs(forcing_fd-base['forcing_direction']))),
            'flux_first_order_remainder_over_epsilon': float(np.max(np.abs(
                plus['J']-base['J']-epsilon*base['j']))/epsilon),
            'known_initial_plus_source_fd_max_error': float(np.max(np.abs(
                (plus['known']-minus['known'])/(2*epsilon)-base['known_direction']))),
            'plus_initial_mass_error': abs(plus['initial_mass']-1),
            'minus_initial_mass_error': abs(minus['initial_mass']-1),
            'plus_flux': plus['J'].tolist(), 'minus_flux': minus['J'].tolist()})
    checks = {
        'flux_directional_fd': max(r['flux_fd_max_error'] for r in records) < 2e-7,
        'manufactured_controller_forcing_directional_fd': max(r['forcing_fd_max_error'] for r in records) < 2e-7,
        'compatible_normalized_initial_family': max(abs(base['initial_mass']-1),
            abs(base['initial_mass_direction']), abs(base['J'][0]-base['eta']),
            abs(base['j'][0]-base['eta_direction']),
            *[r[key] for r in records for key in ('plus_initial_mass_error','minus_initial_mass_error')]) < 1e-12,
        'positive_collocation_diagonal': base['minimum_collocation_diagonal'] > 0,
        'nonmonotone_base_boundary': base['bprime'].min() < 0 < base['bprime'].max(),
        'nonzero_initial_boundary_variation': base['h'][0] != 0,
        'positive_distinct_refractory_and_transmission_delays': base['refractory_steps'] > base['transmission_steps'] > 0}
    return {'scope': PROTOCOL['purpose'], 'all_checks_passed': bool(all(checks.values())),
            'checks': {key: bool(value) for key,value in checks.items()},
            'parameters': PROTOCOL['parameters'],
            'records': records,
            'base': {key: value.tolist() if isinstance(value,np.ndarray) else value
                     for key,value in base.items()},
            'number_of_parameter_families': 1, 'number_of_meshes': 1,
            'number_of_new_training_runs': 0,
            'source_sha256': {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                              for name in ['THEORY.md','PROTOCOL.json','verify_directional.py']},
            'wall_seconds': time.perf_counter()-started}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(HERE/'DIRECTIONAL_RESULT.json'))
    arguments = parser.parse_args()
    output = Path(arguments.output)
    if output.exists():
        raise FileExistsError('Refusing to overwrite a directional-check receipt.')
    result = run()
    output.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print({'all_checks_passed':result['all_checks_passed'], 'checks':result['checks'],
           'errors':[{key:record[key] for key in ['epsilon','flux_fd_max_error',
                      'forcing_fd_max_error','flux_first_order_remainder_over_epsilon']}
                      for record in result['records']], 'wall_seconds':result['wall_seconds']})
