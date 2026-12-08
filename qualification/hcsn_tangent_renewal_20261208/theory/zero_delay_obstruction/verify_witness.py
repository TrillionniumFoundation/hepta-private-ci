"""Exact arithmetic for the zero-delay moment contradiction.

This script does not solve a PDE, simulate particles, fit parameters, or
locate a singularity. Fraction arithmetic checks the rational witness and
the polynomial compatibility conditions used by the analytic proof.
"""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path


def derivative(coefficients):
    return {power-1: power*coefficient for power, coefficient in coefficients.items()
            if power > 0}


def evaluate(coefficients, position):
    return sum((coefficient*position**power for power, coefficient in coefficients.items()), Q(0))


def integral(coefficients, left, right):
    return sum((coefficient*(right**(power+1)-left**(power+1))/Q(power+1)
                for power, coefficient in coefficients.items()), Q(0))


def profile(power, epsilon):
    normalization = math.factorial(2*power+1)//math.factorial(power)**2
    coefficients = {power+j: Q(normalization*math.comb(power, j)*(-1)**j)
                     /epsilon**(power+j+1) for j in range(power+1)}
    first = derivative(coefficients); second = derivative(first)
    mass = integral(coefficients, Q(0), epsilon)
    moment = integral({k+1: v for k, v in coefficients.items()}, Q(0), epsilon)
    return {'power': power, 'normalizing_integer': normalization,
            'mass': str(mass), 'first_moment': str(moment),
            'left_value': str(evaluate(coefficients, Q(0))),
            'right_value': str(evaluate(coefficients, epsilon)),
            'left_first_derivative': str(evaluate(first, Q(0))),
            'right_first_derivative': str(evaluate(first, epsilon)),
            'left_second_derivative': str(evaluate(second, Q(0))),
            'right_second_derivative': str(evaluate(second, epsilon)),
            'mass_one': mass == 1, 'mean_epsilon_over_two': moment == epsilon/2,
            'initial_flux_zero': evaluate(first, Q(0)) == 0,
            'C2_zero_extension': evaluate(second, Q(0)) == 0 and evaluate(second, epsilon) == 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('RESULTS.json'))
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('Use a new output path for an independent arithmetic recheck.')
    epsilon = Q(1, 100); horizon = Q(1, 100); refractory = Q(1)
    initial_moment = epsilon/2
    q_upper = horizon+1
    # e=sum_{n=0}^5 1/n! + tail; subsequent factorial ratios are <=1/7.
    e_upper = sum((Q(1, math.factorial(n)) for n in range(6)), Q(0))+Q(7, 4320)
    mobility_from_e_upper = Q(2)/(e_upper**2+1+2)
    mobility_used = Q(1, 8)
    # sqrt(D*T)=1/10 exactly for this D=1 witness.
    sqrt_diffusion_time = Q(1, 10)
    erfc_argument = epsilon/(2*sqrt_diffusion_time)
    erfc_rational_lower = 1-2*erfc_argument  # strict bound because sqrt(pi)>1.
    absorbed_mass_used = Q(1, 2)
    required_moment = mobility_used*(absorbed_mass_used-absorbed_mass_used**2/2)
    contradiction_gap = required_moment-initial_moment
    general_supported_profile_gap = required_moment-epsilon
    profiles = [profile(power, epsilon) for power in [2, 3]]
    checks = {
        'no_reinjection_before_horizon': Q(0) < horizon < refractory,
        'strict_reset_gap': Q(3, 2)-Q(1) > 0,
        'q_bound_below_two': q_upper < 2,
        'rational_e_upper_below_three': e_upper < 3,
        'rational_e_squared_upper_below_nine': e_upper**2 < 9,
        'mobility_bound_stronger_than_one_eighth': mobility_from_e_upper > mobility_used,
        'erfc_lower_stronger_than_required_absorption': erfc_rational_lower > absorbed_mass_used,
        'both_profiles_have_mass_one_and_mean': all(row['mass_one'] and row['mean_epsilon_over_two'] for row in profiles),
        'both_profiles_have_initial_flux_zero': all(row['initial_flux_zero'] for row in profiles),
        'stronger_witness_has_C2_compatibility': profiles[1]['C2_zero_extension'],
        'quartic_is_not_misrepresented_as_C2': not profiles[0]['C2_zero_extension'],
        'strict_rational_contradiction': contradiction_gap > 0,
        'arbitrary_smooth_profile_with_same_small_support_also_contradicts': general_supported_profile_gap > 0}
    here = Path(__file__).resolve().parent
    result = {
        'scope': 'Exact rational arithmetic supporting an analytic nonexistence proof for continuous finite-flux classical solutions on a fixed horizon. No PDE simulation, numerical regularization, fit, dataset access, or estimate of the singular time.',
        'parameters_exact': {'D': '1', 'tau': '1', 'w': '1', 'lower_guard': '-1',
          'upper_guard': '1', 'reset': '3/2', 'reflecting_upper_endpoint': '2',
          'refractory': '1', 'transmission_delay': '0', 'controller_baseline': '1',
          'initial_coordinate': '0', 'initial_boundary': '0', 'history_flux': '0',
          'epsilon': str(epsilon), 'horizon': str(horizon)},
        'polynomial_profiles_exact': profiles,
        'bounds_exact': {'q_upper': str(q_upper), 'e_taylor_upper': str(e_upper),
          'mobility_lower_from_e_bound': str(mobility_from_e_upper),
          'mobility_lower_used': str(mobility_used), 'erfc_argument': str(erfc_argument),
          'strict_rational_lower_for_erfc': str(erfc_rational_lower),
          'absorbed_mass_used': str(absorbed_mass_used),
          'required_initial_moment': str(required_moment),
          'actual_polynomial_initial_moment': str(initial_moment),
          'contradiction_gap': str(contradiction_gap),
          'gap_even_for_mean_equal_to_support_endpoint': str(general_supported_profile_gap)},
        'floating_diagnostic_not_used_in_proof': {'erfc_one_twentieth': math.erfc(float(erfc_argument)),
          'mobility_at_q_upper': 2/(math.exp(float(q_upper))+math.exp(-float(q_upper))+2)},
        'checks': checks, 'all_checks_passed': all(checks.values()),
        'source_sha256': {name: hashlib.sha256((here/name).read_bytes()).hexdigest()
                          for name in ['README.md', 'verify_witness.py']},
        'limitations': ['This does not independently establish a local-existence or blow-up-continuation theorem.',
          'It does not locate a divergence time, prove a divergence rate, or choose a weak-solution jump size.',
          'It does not assert failure of the different frozen audio initial law or its numerical trajectory.',
          'The positive-transmission-delay model changes the feedback and is not contradicted by this argument.']}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result['all_checks_passed']:
        raise SystemExit('An exact-arithmetic check failed; the full receipt is preserved.')


if __name__ == '__main__':
    main()
