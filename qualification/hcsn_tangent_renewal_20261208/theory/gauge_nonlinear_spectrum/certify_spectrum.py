"""Prospective fixed-alpha interval spectrum certificate and physical BVP check.

Mathematical parameters and finite subdivision limits come only from the
frozen protocol.  This script refuses to overwrite a first result.  Its
interval calculations never wrap binary64 model constants or approximate
roots as exact parameters.
"""
import argparse
import cmath
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_bvp


HERE = Path(__file__).resolve().parent
EXPORT_DENOMINATOR = 10**30


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def endpoint_fraction(raw):
    """Exact conversion of mpmath's finite (sign,mantissa,exponent,bits)."""
    sign, mantissa, exponent, bits = raw
    if bits < 0:
        raise ArithmeticError('A nonfinite interval endpoint cannot certify a bound.')
    value = Fraction(-int(mantissa) if sign else int(mantissa))
    return value*(2**int(exponent)) if exponent >= 0 else value/Fraction(2**int(-exponent))


def lower(value):
    return endpoint_fraction(value._mpi_[0])


def upper(value):
    return endpoint_fraction(value._mpi_[1])


def directed_pair(value):
    lo, hi = lower(value), upper(value)
    lo_n = lo.numerator*EXPORT_DENOMINATOR//lo.denominator
    hi_n = -((-hi.numerator*EXPORT_DENOMINATOR)//hi.denominator)
    return {'lower': str(Fraction(lo_n, EXPORT_DENOMINATOR)),
            'upper': str(Fraction(hi_n, EXPORT_DENOMINATOR))}


def strict_sign(value):
    if lower(value) > 0:
        return 1
    if upper(value) < 0:
        return -1
    return 0


class IntervalModel:
    def __init__(self, protocol):
        self.protocol = protocol
        mp.iv.dps = protocol['interval_arithmetic']['decimal_precision']
        self.iv = mp.iv
        self.exact = {name: Fraction(value) for name, value in protocol['parameters_exact_rational'].items()}
        self.p = {name: self.rat(value) for name, value in self.exact.items()}
        self.kappa = self.iv.sqrt(self.p['alpha'])

    def rat(self, value):
        value = Fraction(value)
        return self.iv.mpf(value.numerator)/self.iv.mpf(value.denominator)

    def interval(self, lo, hi):
        if Fraction(lo) > Fraction(hi):
            raise ValueError('Reversed exact interval.')
        return self.iv.mpf([self.rat(lo), self.rat(hi)])

    def ch(self, x):
        return (self.iv.exp(x)+self.iv.exp(-x))/2

    def sh(self, x):
        return (self.iv.exp(x)-self.iv.exp(-x))/2

    def th(self, x):
        return self.sh(x)/self.ch(x)

    def stationary(self, b):
        p = self.p
        Z, Za = p['L']-b, p['L']-p['a']
        Hb, Ha = self.ch(self.kappa*Z), self.ch(self.kappa*Za)
        az = self.th(self.kappa*Z)
        TL = Z*az/(2*p['D']*self.kappa)
        Ta = TL-Za*self.th(self.kappa*Za)/(2*p['D']*self.kappa)
        B0 = p['d']+Ta
        J = 1/B0
        Q0 = (az+self.kappa*Z/Hb**2)/(2*p['D']*self.kappa)
        M2 = p['d']**2+2*p['d']*Ta+2*TL*Ta
        mobility = (b-p['ell'])*(p['u']-b)/(p['u']-p['ell'])
        return dict(b=b, Z=Z, Za=Za, Hb=Hb, Ha=Ha, Ta=Ta, TL=TL,
                    B0=B0, J=J, Q0=Q0, M2=M2, aH=-self.kappa*az,
                    gain=p['w']*J**2*Q0, mobility=mobility)

    def stationary_residual(self, b):
        v = self.stationary(b)
        return self.p['baseline']+self.p['w']*v['J']-b

    def ccosh(self, real, imag):
        return (self.ch(real)*self.iv.cos(imag),
                self.sh(real)*self.iv.sin(imag))

    def cdivide(self, numerator, denominator):
        a, b = numerator
        c, d = denominator
        norm2 = c**2+d**2
        if lower(norm2) <= 0:
            raise ArithmeticError('Complex denominator rectangle does not exclude zero.')
        return ((a*c+b*d)/norm2, (b*c-a*d)/norm2)

    def B_imaginary(self, omega, v):
        om = self.rat(omega)
        alpha, D = self.p['alpha'], self.p['D']
        radial = self.iv.sqrt(alpha**2+(om/D)**2)
        x = self.iv.sqrt((radial+alpha)/2)
        y = (om/D)/(2*x)
        numerator = self.ccosh(x*v['Za'], y*v['Za'])
        denominator = self.ccosh(x*v['Z'], y*v['Z'])
        hr, hi = self.cdivide(numerator, denominator)
        hr, hi = hr*v['Hb']/v['Ha'], hi*v['Hb']/v['Ha']
        cr, ci = self.iv.cos(om*self.p['d']), -self.iv.sin(om*self.p['d'])
        kr, ki = cr*hr-ci*hi, cr*hi+ci*hr
        return (-ki/om, (kr-1)/om)

    def complex_abs(self, pair):
        return self.iv.sqrt(pair[0]**2+pair[1]**2)

    def real_chi(self, spectral, v):
        s = self.rat(spectral)
        if Fraction(spectral) == 0:
            return v['J']**2*v['Q0']
        k = self.iv.sqrt(s/self.p['D']+self.p['alpha'])
        hit = v['Hb']/v['Ha']*self.ch(k*v['Za'])/self.ch(k*v['Z'])
        den = 1-self.iv.exp(-s*self.p['d'])*hit
        if lower(den) <= 0:
            raise ArithmeticError('Positive-real renewal denominator failed its interval bound.')
        return v['J']*(k*self.th(k*v['Z'])+v['aH'])/den


def isolate_root(model, index, output):
    spec = model.protocol['stationary_roots']
    lo, hi = map(Fraction, spec['ordered_initial_brackets_exact_rational'][index])
    expected_lo, expected_hi = spec['required_endpoint_signs'][index]
    output.update(index=index, initial_bracket=[str(lo), str(hi)],
                  retained_bracket=[str(lo), str(hi)], current_midpoint=None,
                  initial_residual_enclosures=[], bisection_trace=[], certified=False)
    fl = model.stationary_residual(model.rat(lo))
    output['initial_residual_enclosures'].append(directed_pair(fl))
    fh = model.stationary_residual(model.rat(hi))
    output['initial_residual_enclosures'].append(directed_pair(fh))
    if strict_sign(fl) != expected_lo or strict_sign(fh) != expected_hi:
        output['failure'] = 'A prescribed initial bracket sign was not certified; bracket unchanged.'
        return output
    target = Fraction(spec['target_enclosure_width_exact_rational'])
    for iteration in range(spec['maximum_bisections_per_root']):
        if hi-lo <= target:
            break
        mid = (lo+hi)/2
        output['current_midpoint'] = str(mid)
        fm = model.stationary_residual(model.rat(mid))
        sign = strict_sign(fm)
        output['bisection_trace'].append(dict(iteration=iteration, midpoint=str(mid),
                                               residual=directed_pair(fm), sign=sign))
        if sign == 0:
            output['failure'] = 'A midpoint sign was unresolved at the fixed precision.'
            output['retained_bracket'] = [str(lo), str(hi)]
            return output
        if sign == expected_lo:
            lo = mid
        else:
            hi = mid
        output['retained_bracket'] = [str(lo), str(hi)]
    if hi-lo > target:
        output['failure'] = 'The fixed root-bisection limit was reached.'
        output['retained_bracket'] = [str(lo), str(hi)]
        return output
    values = model.stationary(model.interval(lo, hi))
    dc = upper(values['gain']) < 1 if index != 1 else lower(values['gain']) > 1
    output.update(certified=True, bracket=[str(lo), str(hi)], width=str(hi-lo), current_midpoint=None,
                  stationary={key: directed_pair(values[key])
                              for key in ['Ta', 'TL', 'J', 'Q0', 'B0', 'M2', 'gain', 'mobility']},
                  dc_classification='outer_gain_below_one' if index != 1 else 'middle_gain_above_one',
                  dc_gate=bool(dc), binary64_midpoint_for_BVP_only=float((lo+hi)/2))
    return output


def outer_certificate(model, root, output):
    spec = model.protocol['outer_branch_certificate']
    lo, hi = map(Fraction, root['bracket'])
    v = model.stationary(model.interval(lo, hi))
    p, iv = model.p, model.iv
    epsilon = Fraction(spec['low_frequency_endpoint_exact_rational'])
    radius = Fraction(spec['high_frequency_radius_exact_rational'])
    comparison_tau = Fraction(spec['comparison_controller_time_exact_rational'])
    target = Fraction(spec['target_strict_upper_bound_exact_rational'])
    target_iv = model.rat(target)
    output.update(root_index=root['index'], root_bracket=root['bracket'],
                  certified=False, intervals=[], unprocessed_intervals=[], current_segment=None,
                  epsilon=str(epsilon), radius=str(radius), target=str(target),
                  processed_segments=0, maximum_depth_used=0)

    lowden = v['B0']-model.rat(epsilon)*v['M2']/2
    output['low_denominator'] = directed_pair(lowden)
    if lower(lowden) > 0:
        low = p['w']*v['J']*v['Q0']/lowden
        output['low_frequency_bound'] = directed_pair(low)
        low_pass = upper(low) < target
    else:
        output['low_frequency_bound'] = None
        low_pass = False
    output['low_frequency_pass'] = bool(low_pass)

    xR = iv.sqrt(model.rat(radius)/(4*p['D']))
    hbound = v['Hb']/v['Ha']*2*iv.exp(-xR*(p['a']-v['b']))/(1-iv.exp(-2*xR*v['Z']))
    output['high_frequency_hitting_bound'] = directed_pair(hbound)
    if upper(hbound) < 1:
        high = (p['w']*v['J']*(iv.sqrt(model.rat(radius)/p['D']+p['alpha'])
                               *model.ch(xR*v['Z'])/model.sh(xR*v['Z'])-v['aH'])
                /(model.rat(comparison_tau*radius)*(1-hbound)))
        output['high_frequency_bound'] = directed_pair(high)
        high_pass = upper(high) < target
    else:
        output['high_frequency_bound'] = None
        high_pass = False
    output['high_frequency_pass'] = bool(high_pass)

    pending = [(epsilon, radius, 0)]
    accepted = output['intervals']
    middle_failure = None
    while pending:
        if output['processed_segments'] >= spec['maximum_processed_segments_per_outer_root']:
            middle_failure = 'Fixed processed-segment cap reached.'
            break
        left, right, depth = pending.pop()
        output['current_segment'] = [str(left), str(right), depth]
        output['unprocessed_intervals'] = [[str(l), str(u), dep] for l, u, dep in pending]
        output['processed_segments'] += 1
        output['maximum_depth_used'] = max(depth, output['maximum_depth_used'])
        midpoint, half = (left+right)/2, (right-left)/2
        bc = model.complex_abs(model.B_imaginary(midpoint, v))
        lip1 = upper(v['M2']/2)
        lip2 = upper(v['B0']/model.rat(left)+2/model.rat(left)**2)
        lip = min(lip1, lip2)
        # bc.a is its exact lower endpoint, represented as a singleton interval.
        den = model.rat(lower(bc))-model.rat(lip*half)
        bound = None
        if lower(den) > 0:
            bound = p['w']*v['J']*v['Q0']/(den*iv.sqrt(1+model.rat(comparison_tau*left)**2))
        if bound is not None and upper(bound) < lower(target_iv):
            if len(accepted) >= spec['maximum_accepted_segments_per_outer_root']:
                middle_failure = 'Fixed accepted-segment cap reached.'
                pending.append((left, right, depth))
                break
            accepted.append(dict(left=str(left), right=str(right), midpoint=str(midpoint), depth=depth,
                                 midpoint_abs_B=directed_pair(bc), B_lipschitz_upper_exact=str(lip),
                                 B_whole_interval_lower=directed_pair(den), loop_bound=directed_pair(bound)))
        else:
            if depth >= spec['maximum_subdivision_depth']:
                middle_failure = 'Fixed maximum subdivision depth reached.'
                pending.append((left, right, depth))
                break
            pending.extend([(midpoint, right, depth+1), (left, midpoint, depth+1)])
    accepted.sort(key=lambda row: Fraction(row['left']))
    coverage = middle_failure is None
    cursor = epsilon
    for row in accepted:
        if Fraction(row['left']) != cursor:
            coverage = False
        cursor = Fraction(row['right'])
    coverage = coverage and cursor == radius
    output['exact_coverage_verified'] = bool(coverage)
    output['middle_failure'] = middle_failure
    output['unprocessed_intervals'] = [[str(l), str(u), depth] for l, u, depth in pending]
    output['current_segment'] = None
    output['accepted_segments'] = len(accepted)
    if coverage:
        middle_upper = max(Fraction(row['loop_bound']['upper']) for row in accepted)
        output['middle_frequency_rational_upper'] = str(middle_upper)
    else:
        middle_upper = None
        output['middle_frequency_rational_upper'] = None
    if low_pass and high_pass and coverage and middle_upper < target:
        whole = max(Fraction(output['low_frequency_bound']['upper']),
                    Fraction(output['high_frequency_bound']['upper']), middle_upper)
        output['whole_loop_rational_upper'] = str(whole)
        output['certified_gap_to_one_exact_rational'] = str(1-whole)
        output['certified'] = bool(whole < target)
    else:
        output['whole_loop_rational_upper'] = None
        output['certified_gap_to_one_exact_rational'] = None
    return output


def middle_instability(model, root, output):
    lo, hi = map(Fraction, root['bracket'])
    v = model.stationary(model.interval(lo, hi))
    spec = model.protocol['middle_branch_instability']
    left, right = map(Fraction, spec['positive_real_root_bracket_exact_rational'])
    output.update(root_index=root['index'], bracket=[str(left), str(right)],
                  certified_positive_real_root=False)
    if left != 0:
        raise ValueError('The fixed middle-root bracket must begin at its removable DC value.')
    C0 = 1-v['gain']
    output['characteristic_at_zero'] = directed_pair(C0)
    r = model.rat(right)
    Cr = (1+model.p['guard_controller_tau']/v['mobility']*r
          -model.p['w']*model.iv.exp(-r*model.p['transmission_delta'])*model.real_chi(right, v))
    output.update(characteristic_at_right=directed_pair(Cr),
                  certified_positive_real_root=bool(upper(C0) < 0 and lower(Cr) > 0))
    return output


def independent_bvp(protocol, root, output):
    p = {name: float(Fraction(value)) for name, value in protocol['parameters_exact_rational'].items()}
    spec = protocol['independent_response_bvp']
    b = root['binary64_midpoint_for_BVP_only']
    output.update(root_index=root['index'], boundary_binary64=b, frequencies=[],
                  current_frequency=None, all_pass=False)
    D, L, a, d, alpha = [p[name] for name in ['D', 'L', 'a', 'd', 'alpha']]
    kappa = math.sqrt(alpha)
    Z, Za = L-b, L-a
    T = (Z*math.tanh(kappa*Z)-Za*math.tanh(kappa*Za))/(2*D*kappa)
    J = 1/(d+T)
    Hb, Ha = math.cosh(kappa*Z), math.cosh(kappa*Za)
    aH = -kappa*math.tanh(kappa*Z)

    def mu(y):
        return -2*D*kappa*np.tanh(kappa*(L-y))

    def muy(y):
        return 2*D*alpha/np.cosh(kappa*(L-y))**2

    mesh = np.linspace(0, 1, spec['initial_nodes_per_piece'])
    outcomes = output['frequencies']
    for frequency in spec['frequencies_exact_rational']:
        output['current_frequency'] = frequency
        row = dict(frequency_exact=frequency, status=None, message=None, nodes=None,
                   analytic_response=None, physical_bvp_response=None,
                   scaled_response_error=None, boundary_residual=None,
                   passed=False, failure='This prescribed frequency has not completed.')
        outcomes.append(row)
        omega = float(Fraction(frequency))
        spectral = 1j*omega
        delay = cmath.exp(-spectral*d)

        def ode(x, value, unknown):
            yl, yr = b+(a-b)*x, a+(L-a)*x
            # Forward L*: D u''-mu u'-mu' u, rather than the backward generator.
            return np.vstack(((a-b)*value[1],
                              (a-b)*((spectral+muy(yl))*value[0]+mu(yl)*value[1])/D,
                              (L-a)*value[3],
                              (L-a)*((spectral+muy(yr))*value[2]+mu(yr)*value[3])/D))

        def boundary(v0, v1, unknown):
            j = unknown[0]
            return np.asarray([v0[0]+J/D, v1[3], v1[0]-v0[2],
                               v0[3]-v1[1]+delay*j/D,
                               j-D*v0[1]-float(mu(b))*J/D], dtype=complex)

        sol = solve_bvp(ode, boundary, mesh,
                        np.zeros((4, len(mesh)), dtype=complex),
                        p=np.zeros(1, dtype=complex), tol=spec['tolerance'],
                        max_nodes=spec['maximum_nodes'])
        row.update(status=int(sol.status), message=str(sol.message), nodes=len(sol.x))
        finite_param = np.isfinite(sol.p)
        finite_state = np.isfinite(sol.y)
        if not np.all(finite_param) or not np.all(finite_state):
            row.update(failure='The independent BVP returned a nonfinite solution; no fallback.',
                       nonfinite_parameter_entries=int(np.count_nonzero(~finite_param)),
                       nonfinite_state_entries=int(np.count_nonzero(~finite_state)))
            continue
        k = cmath.sqrt(spectral/D+alpha)
        hit = Hb/Ha*cmath.cosh(k*Za)/cmath.cosh(k*Z)
        exact = J*(k*cmath.tanh(k*Z)+aH)/(1-delay*hit)
        actual = complex(sol.p[0])
        if not np.all(np.isfinite([exact.real, exact.imag, actual.real, actual.imag])):
            row['failure'] = 'A response was nonfinite; no fallback or nonfinite JSON value retained.'
            continue
        error = abs(actual-exact)/(1+abs(exact))
        bc_values = boundary(sol.y[:, 0], sol.y[:, -1], sol.p)
        if not np.isfinite(error) or not np.all(np.isfinite(bc_values)):
            row.update(analytic_response=[exact.real, exact.imag],
                       physical_bvp_response=[actual.real, actual.imag],
                       failure='A response error or BVP boundary residual was nonfinite; no fallback.')
            continue
        bc_error = float(np.max(np.abs(bc_values)))
        if not np.isfinite(bc_error):
            row.update(analytic_response=[exact.real, exact.imag],
                       physical_bvp_response=[actual.real, actual.imag],
                       failure='The BVP boundary-residual norm overflowed; no fallback.')
            continue
        passed = bool(sol.status == 0 and error <= spec['maximum_scaled_response_error'])
        row.update(analytic_response=[exact.real, exact.imag],
                   physical_bvp_response=[actual.real, actual.imag], scaled_response_error=float(error),
                   boundary_residual=bc_error,
                   failure=None if passed else 'The fixed BVP convergence/response gate failed; no fallback.',
                   passed=passed)
    output.update(current_frequency=None, all_pass=all(row['passed'] for row in outcomes))
    return output


def save_first_result(output, result):
    """Retain a partial file on storage failure and never replace a first result."""
    temporary = output.with_name(output.name+'.partial')
    with temporary.open('x') as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    # Same-directory hard linking publishes the complete file without replacing
    # any concurrent existing result. A failure leaves the partial name intact.
    os.link(temporary, output)
    temporary.unlink()


def run(output):
    if output.exists() or output.with_name(output.name+'.partial').exists():
        raise FileExistsError('Refuse to recompute or overwrite an existing first/partial scientific result.')
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    for role in ['manifest', 'analytic_core', 'theory']:
        reference = HERE/protocol['frozen_parent'][role]
        if sha(reference) != protocol['frozen_parent'][role+'_sha256']:
            raise ValueError('The frozen parent identity changed: '+role)
    wall, cpu = time.perf_counter(), time.process_time()
    result = dict(schema='hcsn-gauge-nonlinear-spectrum-result-v1',
                  source_sha256={name: sha(HERE/name) for name in ['PROTOCOL.json', 'CERTIFICATION_SCHEME.md', 'certify_spectrum.py']},
                  parameter_source='Exact rational constants from the one fixed prospective protocol.',
                  libraries=dict(mpmath=mp.__version__, numpy=np.__version__, scipy=scipy.__version__),
                  roots=[], outer_certificates=[], middle_instability=None,
                  independent_response_bvp=[], complete=False, all_gates_pass=False,
                  current_phase='interval_model_initialization', exception=None)
    try:
        model = IntervalModel(protocol)
        for index in range(3):
            result['current_phase'] = 'stationary_root_'+str(index)
            root = {'index': index, 'certified': False}
            result['roots'].append(root)
            isolate_root(model, index, root)
            print(json.dumps(dict(phase='stationary_root', index=index,
                                  certified=root['certified'], bracket=root.get('bracket')), allow_nan=False), flush=True)
        for root in result['roots']:
            if not root['certified']:
                continue
            if root['index'] == 1:
                result['current_phase'] = 'middle_instability'
                result['middle_instability'] = {'root_index': root['index']}
                middle_instability(model, root, result['middle_instability'])
            else:
                result['current_phase'] = 'outer_certificate_'+str(root['index'])
                certificate = {}
                result['outer_certificates'].append(certificate)
                outer_certificate(model, root, certificate)
                print(json.dumps(dict(phase='outer_certificate', index=root['index'],
                                      certified=certificate['certified'], accepted_segments=certificate['accepted_segments'],
                                      whole_loop_rational_upper=certificate['whole_loop_rational_upper']), allow_nan=False), flush=True)
            result['current_phase'] = 'physical_response_BVP_'+str(root['index'])
            bvp_record = {'root_index': root['index']}
            result['independent_response_bvp'].append(bvp_record)
            independent_bvp(protocol, root, bvp_record)
        all_roots = len(result['roots']) == 3 and all(r['certified'] and r['dc_gate'] for r in result['roots'])
        all_outer = len(result['outer_certificates']) == 2 and all(r['certified'] for r in result['outer_certificates'])
        middle = result['middle_instability'] is not None and result['middle_instability']['certified_positive_real_root']
        all_bvp = len(result['independent_response_bvp']) == 3 and all(r['all_pass'] for r in result['independent_response_bvp'])
        result['gates'] = dict(three_isolated_roots_and_dc=all_roots, both_outer_full_RHP_certificates=all_outer,
                               middle_positive_real_root=middle, all_fixed_physical_response_bvps=all_bvp)
        result['all_gates_pass'] = all(result['gates'].values())
        result['complete'] = True
        result['current_phase'] = 'complete'
    except (Exception, KeyboardInterrupt) as exc:
        result['exception'] = dict(type=type(exc).__name__, message=str(exc))
        result['all_gates_pass'] = False
        raise
    finally:
        result['cpu_seconds'] = time.process_time()-cpu
        result['wall_seconds'] = time.perf_counter()-wall
        result['not_attempted_root_indices'] = [i for i in range(3) if i not in {r['index'] for r in result['roots']}]
        result['not_attempted_BVP_root_indices'] = [i for i in range(3) if i not in {r['root_index'] for r in result['independent_response_bvp']}]
        result['scope'] = ('One fixed nonzero-alpha model; interval characteristic-spectrum bounds conditional on outward '
                           'rounding. Physical BVP comparisons are numerical. No nonlinear attraction, complete-state '
                           'finite closure, actual audio fit or training-speed claim.')
        try:
            save_first_result(output, result)
        except BaseException as storage:
            print(json.dumps(dict(result_storage_failure=type(storage).__name__,
                                  current_phase=result['current_phase'],
                                  partial_result_name=output.name+'.partial'), allow_nan=False), file=sys.stderr, flush=True)
            raise
    print(json.dumps(dict(output=str(output), all_gates_pass=result['all_gates_pass'],
                          cpu_seconds=result['cpu_seconds'], wall_seconds=result['wall_seconds']), allow_nan=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=HERE/'RESULTS.json')
    run(parser.parse_args().output)
