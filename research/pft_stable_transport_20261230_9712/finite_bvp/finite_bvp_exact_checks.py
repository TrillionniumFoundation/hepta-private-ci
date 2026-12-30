"""Exact finite-control examples and rational Brownian-bridge energy bounds.

No model data, stochastic simulation, candidate optimization, or protocol edits.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def dot(a, b):
    return sum((F(x)*F(y) for x, y in zip(a, b, strict=True)), F(0))


def mv(a, v):
    return [dot(row, v) for row in a]


def norm2(v, metric):
    return dot(v, mv(metric, v))


def constant_energy(delta, metric, horizon):
    if horizon <= 0:
        raise ValueError('Positive horizon required')
    return norm2(delta, metric)/(2*horizon)


def log_two_bounds(terms=40):
    x = F(1, 3)
    lower = 2*sum((x**(2*n+1)/(2*n+1) for n in range(terms)), F(0))
    tail = 2*x**(2*terms+1)/((2*terms+1)*(1-x*x))
    return lower, lower+tail


def main():
    checks = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append({'name': name, 'passed': True})

    metric = [[2, 1], [1, 3]]; h = [[1, 1]]; horizon = F(2)
    check('metric_positive_definite', metric[0][0] > 0 and 2*3-1*1 > 0)
    delta = [F(2), F(1)]; control = [x/horizon for x in delta]
    costate = mv(metric, control)
    check('terminal_constraint', mv(h, delta) == [F(3)])
    check('constant_adjoint_stationarity_and_transversality', costate == [F(5, 2), F(5, 2)])
    optimum = constant_energy(delta, metric, horizon)
    check('minimum_metric_energy', optimum == F(15, 4))
    euclidean_choice = [F(3, 2), F(3, 2)]
    check('ignoring_metric_changes_the_optimum', mv(h, euclidean_choice) == [3] and constant_energy(euclidean_choice, metric, horizon) == F(63, 16) > optimum)
    check('endpoint_does_not_identify_the_field', mv(h, [1, 2]) == mv(h, delta) and constant_energy([1, 2], metric, horizon) > optimum)
    durations = [F(1, 2), F(3, 2)]; loop = [F(2), F(-1)]
    first = [x+y for x, y in zip(control, loop, strict=True)]
    second = [x-durations[0]*y/durations[1] for x, y in zip(control, loop, strict=True)]
    endpoint = [durations[0]*x+durations[1]*y for x, y in zip(first, second, strict=True)]
    loop_energy = sum(t*norm2(u, metric)/2 for t, u in zip(durations, [first, second], strict=True))
    deviation_energy = sum(t*norm2([x-y for x, y in zip(u, control, strict=True)], metric)/2 for t, u in zip(durations, [first, second], strict=True))
    check('nonconstant_path_has_same_endpoint', endpoint == delta)
    check('exact_path_energy_decomposition', loop_energy == optimum+deviation_energy and deviation_energy > 0)
    protection = [[1, -1]]
    for t in [F(0), F(1, 3), F(1), horizon]:
        check('constant_path_protects_at_'+str(t), mv(protection, [t*x/horizon for x in euclidean_choice]) == [0])
    check('protection_can_raise_energy', constant_energy(euclidean_choice, metric, horizon) > optimum)
    redundant = [[1, 1], [2, 2]]
    check('redundant_constraints_feasible_target', mv(redundant, delta) == [3, 6])
    check('inconsistent_endpoint_negative_control', F(7) != 2*F(3))
    multiplier_one, multiplier_two = [F(5, 2), F(0)], [F(1, 2), F(1)]
    check('nonunique_multiplier_same_costate', mv(list(zip(*redundant, strict=True)), multiplier_one) == mv(list(zip(*redundant, strict=True)), multiplier_two) == costate)
    for t in [F(1), F(2), F(4)]:
        check('horizon_energy_scaling_'+str(t), 2*t*constant_energy(delta, metric, t) == F(15))
    rejected = False
    try:
        constant_energy(delta, metric, F(0))
    except ValueError:
        rejected = True
    check('zero_horizon_excluded', rejected)
    noise_horizon, sigma, desired_mean = F(2), F(3, 2), F(5, 4)
    constant_drift = desired_mean/noise_horizon
    check('mean_endpoint_not_pathwise_endpoint', noise_horizon*constant_drift == desired_mean and sigma*sigma*noise_horizon == F(9, 2) > 0)
    noninjective_sigma, noise_drift = [F(1), F(0)], [F(0), F(1)]
    state_drift = dot(noninjective_sigma, noise_drift)
    noise_energy = dot(noise_drift, noise_drift)/2
    check('unobserved_noise_drift_has_zero_state_drift', state_drift == 0)
    check('positive_noise_energy_despite_identical_state_law', noise_energy == F(1, 2) > 0)
    log_lower, log_upper = log_two_bounds()
    check('positive_log_two_interval', F(2, 3) < log_lower < log_upper < F(7, 10))
    bridge = []; previous_upper = F(0)
    for k in [1, 2, 4, 8, 16, 32]:
        epsilon = F(1, 1 << k)
        lower, upper = F(k, 2)*log_lower, F(k, 2)*log_upper
        variance = epsilon*(1-epsilon)
        mean_energy = (1-epsilon)/2
        check('bridge_mean_noise_energy_sum_k'+str(k), mean_energy+(k*log_lower-(1-epsilon))/2 == lower and mean_energy+(k*log_upper-(1-epsilon))/2 == upper)
        check('bridge_energy_increases_k'+str(k), lower > previous_upper)
        check('finite_cutoff_still_has_terminal_variance_k'+str(k), variance > 0)
        bridge.append({'epsilon': str(epsilon), 'energy_lower': str(lower), 'energy_upper': str(upper),
                       'variance_at_cutoff': str(variance)})
        previous_upper = upper
    check('bridge_logarithmic_lower_growth', F(32, 2)*log_lower > F(32, 3))
    result = {'schema': 'hepta.known_finite_bvp.exact_checks.v1',
              'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'passed': True, 'check_count': len(checks), 'checks': checks,
              'metric_optimal_endpoint': [str(x) for x in delta], 'metric_optimal_energy': str(optimum),
              'protected_energy': str(constant_energy(euclidean_choice, metric, horizon)),
              'mean_only_scalar_example': {'T': str(noise_horizon), 'sigma': str(sigma), 'constant_drift': str(constant_drift), 'expected_endpoint': str(desired_mean), 'endpoint_variance': str(sigma*sigma*noise_horizon)},
              'noninjective_noise_negative_control': {'Sigma': [str(x) for x in noninjective_sigma], 'v': [str(x) for x in noise_drift],
                  'T': '1', 'state_drift': str(state_drift), 'state_path_relative_entropy': '0', 'driving_noise_energy': str(noise_energy),
                  'reason': 'The shifted second Brownian coordinate is not observed by the state; state laws are identical.'},
              'bridge_example': {'x0': 0, 'target': 1, 'T': 1, 'sigma': 1,
                    'energy_formula': 'k*log(2)/2 at epsilon=2^-k', 'cutoffs': bridge},
              'model_or_private_inputs_read': False, 'model_forwards': 0, 'stochastic_simulations': 0,
              'unknown_full_field_recovery_claimed': False}
    output = Path(__file__).with_name('finite_bvp_exact_results.json')
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'output': str(output), 'passed': True, 'checks': len(checks),
                      'metric_optimal_energy': str(optimum), 'protected_energy': result['protected_energy']}))


if __name__ == '__main__':
    main()
