import cmath
import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
NAMES = ['training_gradient.py', 'training_gradient_experiment.py',
         'training_gradient_protocol.json', 'training_gradient_results.json']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


before = {name: sha(ROOT / name) for name in NAMES}
protocol = json.loads((ROOT / NAMES[2]).read_text())
result = json.loads((ROOT / NAMES[3]).read_text())
spec = importlib.util.spec_from_file_location('read_only_training_gradient', ROOT / NAMES[0])
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


def independent(parameters, contexts):
    """Collapse the Bernoulli moment analytically, independently of 2-atom enumeration."""
    eta, loss = protocol['risk'], protocol['failure_loss']
    excess = math.expm1(eta * loss)
    entries = []
    for x in contexts:
        h = math.tanh(parameters[0] * x)
        dh = x * (1 - h * h)
        outputs = [math.tanh(parameters[m + 1] * h + parameters[m + 5]) for m in range(4)]
        targets = [math.tanh(x * slope + bias) for slope, bias in zip([1.4, 1.1, .8, 1.7], [-.1, .1, 0, .2])]
        errors = [a - b for a, b in zip(outputs, targets)]
        total_error = math.fsum(errors)
        squares = math.fsum(v * v for v in errors)
        quality = 1 - .12 * squares - .08 * total_error * total_error
        local = [(-.24 * errors[m] - .16 * total_error) * (1 - outputs[m] ** 2) for m in range(4)]
        dquality = [dh * math.fsum(local[m] * parameters[m + 1] for m in range(4))]
        dquality += [local[m] * h for m in range(4)] + local
        failure = 1 / (1 + math.exp(-(4 * h - 3)))
        dfailure = 4 * failure * (1 - failure) * dh
        factor = 1 + failure * excess
        moment = math.exp(-eta * quality) * factor
        score = -excess * dfailure / (eta * factor)
        entries.append((moment, quality, failure, squares / 4, dquality, score))
    mass = math.fsum(row[0] for row in entries)
    path = [math.fsum(row[0] * row[4][j] for row in entries) / mass for j in range(9)]
    score = [math.fsum(row[0] * row[5] for row in entries) / mass] + [0.] * 8
    return {
        'ce': -math.log(mass / len(entries)) / eta,
        'gradient': [a + b for a, b in zip(path, score)],
        'path_gradient': path, 'score_gradient': score,
        'mean_quality': math.fsum(row[1] for row in entries) / len(entries),
        'mean_failure_probability': math.fsum(row[2] for row in entries) / len(entries),
        'mean_squared_output_error': math.fsum(row[3] for row in entries) / len(entries),
    }


def complex_ce(parameters, contexts):
    eta = protocol['risk']
    moment = 0j
    for x in contexts:
        h = cmath.tanh(parameters[0] * x)
        error = [cmath.tanh(parameters[m + 1] * h + parameters[m + 5])
                 - cmath.tanh(x * slope + bias)
                 for m, (slope, bias) in enumerate(zip([1.4, 1.1, .8, 1.7], [-.1, .1, 0, .2]))]
        quality = 1 - .12 * sum(v * v for v in error) - .08 * sum(error) ** 2
        q = 1 / (1 + cmath.exp(-(4 * h - 3)))
        moment += cmath.exp(-eta * quality) * (1 + q * math.expm1(eta * protocol['failure_loss']))
    return -cmath.log(moment / len(contexts)) / eta


def five_point_value(function, parameters, j, step):
    values = []
    for scale in (-2, -1, 1, 2):
        moved = list(parameters)
        moved[j] += scale * step
        values.append(function(moved))
    return (values[0] - 8 * values[1] + 8 * values[2] - values[3]) / (12 * step)


errors = {}


def compare(key, expected, observed, tolerance=1e-11):
    error = float(np.max(np.abs(np.asarray(expected) - np.asarray(observed))))
    errors[key] = max(errors.get(key, 0.), error)
    if error > tolerance:
        raise AssertionError((key, error, tolerance))


for name, value in protocol['source_sha256'].items():
    assert before[name] == value
assert result['source_sha256'] == protocol['source_sha256']
assert result['protocol_sha256'] == before['training_gradient_protocol.json']
assert protocol['frozen_unix_ns'] < result['started_unix_ns'] < result['finished_unix_ns']
assert model.RISK == protocol['risk'] and model.FAILURE_LOSS == protocol['failure_loss']
assert protocol['methods'] == ['full', 'frozen_probability']
assert len(result['gradient_checks']) == len(protocol['gradient_check_encoder_scales']) == 16
assert len(result['initializations']) == len(protocol['initialization_seeds']) == 8

gradient_rows = []
for scale, check in zip(protocol['gradient_check_encoder_scales'], result['gradient_checks']):
    p = [scale, .8, 1., .9, 1.1, -.05, .05, 0., .1]
    compare('check_parameter_rows', p, check['parameters'], 0.)
    independent_result = independent(p, protocol['train_contexts'])
    direct = model.evaluate(np.array(p), protocol['train_contexts'])
    for key in independent_result:
        compare('check_' + key, independent_result[key], check['exact'][key])
        compare('source_readonly_' + key, direct[key], check['exact'][key])
    source_fd = model.numerical_gradient(np.array(p), protocol['train_contexts'])
    compare('recorded_five_point_replay', source_fd, check['five_point_gradient'], 1e-10)
    for j in range(9):
        finite = five_point_value(lambda theta: independent(theta, protocol['train_contexts'])['ce'], p, j, 1e-5)
        complex_parameters = [complex(v) for v in p]
        complex_parameters[j] += 1e-20j
        complex_derivative = complex_ce(complex_parameters, protocol['train_contexts']).imag / 1e-20
        analytic = check['exact']['gradient'][j]
        compare('independent_five_point_vs_analytic', finite, analytic, protocol['gradient_tolerance'])
        compare('independent_complex_step_vs_analytic', complex_derivative, analytic, 1e-11)
        gradient_rows.append({'encoder_scale': scale, 'coordinate': j, 'recorded_analytic': analytic,
                              'independent_five_point': finite, 'independent_complex_step': complex_derivative,
                              'five_point_absolute_error': abs(finite - analytic),
                              'complex_step_absolute_error': abs(complex_derivative - analytic)})
    recorded_error = max(abs(a - b) for a, b in zip(check['exact']['gradient'], check['five_point_gradient']))
    compare('recorded_max_gradient_error', recorded_error, check['max_absolute_error'], 0.)

lower, upper = [.05] + [.25] * 4 + [-1.] * 4, [2.] + [4.] * 4 + [1.] * 4
compare('source_lower_bounds', lower, model.LOWER, 0.)
compare('source_upper_bounds', upper, model.UPPER, 0.)
trajectory_count, state_count, update_count = 0, 0, 0
paired = []
independent_finals = {'full': [], 'frozen_probability': []}
for seed, row in zip(protocol['initialization_seeds'], result['initializations']):
    assert row['seed'] == seed
    rng = np.random.default_rng(seed)
    initial = np.concatenate((rng.uniform(.3, .7, 1), rng.uniform(.6, 1., 4), rng.uniform(-.1, .1, 4))).tolist()
    compare('initial_seed_replay', initial, row['initial_parameters'], 0.)
    for scope in ['train', 'evaluation']:
        fresh = independent(initial, protocol[scope + '_contexts'])
        for key, value in fresh.items():
            compare('initial_' + scope + '_' + key, value, row['initial_' + scope][key])
    for method in protocol['methods']:
        arm = row['methods'][method]
        assert len(arm['trajectory']) == protocol['steps'] + 1
        p = list(initial)
        for iteration, state in enumerate(arm['trajectory']):
            assert state['iteration'] == iteration
            compare('independent_trajectory_parameters', p, state['parameters'])
            current = independent(p, protocol['train_contexts'])
            compare('independent_trajectory_ce', current['ce'], state['ce'])
            state_count += 1
            if iteration != protocol['steps']:
                gradient = current['gradient' if method == 'full' else 'path_gradient']
                p = [min(upper[j], max(lower[j], p[j] + protocol['learning_rate'] * gradient[j])) for j in range(9)]
                update_count += 1
        compare('independent_final_parameters', p, arm['parameters'])
        for scope in ['train', 'evaluation']:
            fresh = independent(p, protocol[scope + '_contexts'])
            for key, value in fresh.items():
                compare('final_' + scope + '_' + key, value, arm[scope][key])
            if scope == 'evaluation':
                independent_finals[method].append(fresh)
        trajectory_count += 1
    full, omitted = independent_finals['full'][-1], independent_finals['frozen_probability'][-1]
    paired.append({'seed': seed, 'full_ce': full['ce'], 'omitted_score_ce': omitted['ce'],
                   'ce_difference': full['ce'] - omitted['ce'],
                   'full_mean_quality': full['mean_quality'], 'omitted_score_mean_quality': omitted['mean_quality'],
                   'quality_difference': full['mean_quality'] - omitted['mean_quality'],
                   'full_failure_probability': full['mean_failure_probability'],
                   'omitted_score_failure_probability': omitted['mean_failure_probability']})

metrics = ['ce', 'mean_quality', 'mean_failure_probability', 'mean_squared_output_error']
summary = {method: {key: math.fsum(row[key] for row in rows) / len(rows) for key in metrics}
           for method, rows in independent_finals.items()}
for method, values in summary.items():
    for key, value in values.items():
        compare('summary_' + method + '_' + key, value, result['summary'][method][key])
compare('paired_ce_differences', [row['ce_difference'] for row in paired], result['paired_evaluation_ce_difference'])
assert result['all_initializations_full_ce_greater'] == all(row['ce_difference'] > 0 for row in paired)


def binary_value(theta):
    q = 1 / (1 + math.exp(-10 * theta))
    return theta - math.log((1 - q) + q * math.e)


binary_derivative = 1 - 5 * (math.e - 1) / (math.e + 1)
binary_fd = five_point_value(lambda value: binary_value(value[0]), [0.], 0, 1e-5)
compare('binary_analytic_formula', binary_derivative, 1 - 5 * math.tanh(.5), 1e-14)
compare('binary_five_point_vs_analytic', binary_fd, binary_derivative, 1e-9)
step = protocol['binary_step']
binary_expected = {'theta': 0., 'eta': 1., 'q': .5, 'outcomes': [0., -1.], 'path_gradient': 1.,
                   'complete_gradient': binary_derivative, 'before_ce': binary_value(0.),
                   'path_step_ce': binary_value(step), 'complete_step_ce': binary_value(step * binary_derivative)}
for key, value in binary_expected.items():
    compare('binary_' + key, value, result['binary_counterexample'][key])
assert binary_expected['path_step_ce'] < binary_expected['before_ce'] < binary_expected['complete_step_ce']
after = {name: sha(ROOT / name) for name in NAMES}
assert before == after
review = {
    'schema': 'hepta.ndu.finite-generator-gradient-independent-review.v1',
    'reviewed_unix_ns': time.time_ns(),
    'reviewer': 'hia_runtime',
    'verdict': 'pass_with_explicit_finite_model_and_quality_tradeoff_scope',
    'frozen_files_read_only': before == after,
    'reviewed_file_sha256': before,
    'frozen_source_hashes_match': True,
    'results_bind_exact_protocol_bytes': True,
    'chronology': {
        'frozen_unix_ns': protocol['frozen_unix_ns'], 'started_unix_ns': result['started_unix_ns'],
        'finished_unix_ns': result['finished_unix_ns'], 'frozen_before_recorded_start': True,
        'freeze_to_start_seconds': (result['started_unix_ns'] - protocol['frozen_unix_ns']) / 1e9,
        'evidence_kind': 'recorded protocol/run timestamps plus exact source/protocol byte hashes',
        'limit': 'Files alone do not independently timestamp preregistration or prove absence of unrecorded earlier explorations/runs.',
    },
    'mathematical_review': {
        'ce_definition': 'C(theta)=-log(sum_i p_i(theta)*exp(-eta*R_i(theta)))/eta',
        'tilted_probability': 'w_i=p_i*exp(-eta*R_i)/sum_j p_j*exp(-eta*R_j)',
        'complete_gradient': 'sum_i w_i*dR_i - sum_i w_i*dlog(p_i)/eta',
        'path_and_score_sign_correct': True,
        'quality_output_derivative': '-0.24*(y_m-target_m)-0.16*sum_n(y_n-target_n)',
        'encoder_derivative': 'sum_m local_m*w_m*x*(1-h^2)',
        'decoder_weight_derivative': 'local_m*h',
        'decoder_bias_derivative': 'local_m',
        'failure_probability_derivative': '4*q*(1-q)*x*(1-h^2)',
        'log_probability_derivatives': ['-dq/(1-q)', 'dq/q'],
        'encoder_decoder_chain_rule_correct': True,
        'independent_reference': 'Analytically marginalize failure: E[exp(-eta*R)|x]=exp(-eta*Q(x))*(1+q(x)*expm1(eta*loss)); independently differentiate the context sum using Python scalar math.',
        'ablation_semantics': 'frozen_probability omits dlogp at each step but recomputes probability values at current parameters; it does not hold the initial probability law fixed throughout training.',
    },
    'gradient_qualification': {
        'parameter_vectors': 16, 'coordinates_per_vector': 9, 'coordinates_checked': len(gradient_rows),
        'five_point_step': 1e-5, 'five_point_stencil': '(f(x-2h)-8f(x-h)+8f(x+h)-f(x+2h))/(12h)',
        'protocol_absolute_tolerance': protocol['gradient_tolerance'],
        'reported_max_five_point_error': max(row['max_absolute_error'] for row in result['gradient_checks']),
        'independent_five_point_max_absolute_error': errors['independent_five_point_vs_analytic'],
        'independent_complex_step': 1e-20,
        'independent_complex_step_max_absolute_error': errors['independent_complex_step_vs_analytic'],
        'coordinate_observations': gradient_rows,
    },
    'training_replay': {
        'paired_initializations': len(paired), 'arms_per_initialization': 2,
        'steps_per_arm': protocol['steps'], 'learning_rate': protocol['learning_rate'],
        'trajectories_replayed': trajectory_count, 'trajectory_states_checked': state_count,
        'projected_gradient_updates_checked': update_count,
        'initial_seeds_and_both_arm_start_states_match': True,
        'all_recorded_parameters_objectives_and_final_gradients_match_independent_replay': True,
        'numpy_version_recorded': result['numeric_profile']['numpy'],
        'numpy_version_reviewer': np.__version__,
        'mean_evaluation_metrics_recomputed': summary,
        'paired_evaluation_observations': paired,
        'all_8_full_ce_greater': all(row['ce_difference'] > 0 for row in paired),
        'all_8_full_raw_quality_lower': all(row['quality_difference'] < 0 for row in paired),
        'mean_metric_differences_full_minus_omitted': {key: summary['full'][key] - summary['frozen_probability'][key] for key in metrics},
    },
    'binary_counterexample_review': {
        'definition': 'q(theta)=sigmoid(10*theta), R0=theta, R1=theta-1, eta=1',
        'derivative_at_zero_formula': '1-5*tanh(0.5)=1-5*(e-1)/(e+1)',
        'independent_derivative': binary_derivative, 'independent_five_point': binary_fd,
        'recorded_values_match': True, 'path_step_decreases_ce': True,
        'complete_gradient_step_increases_ce': True, 'values': binary_expected,
    },
    'comparison_max_absolute_errors': errors,
    'scope': {
        'outputs': 'four scalar deterministic decoder channels plus one shared Bernoulli failure outcome',
        'parameters': 9, 'encoder_latent_dimension': 1,
        'train_contexts': 4, 'evaluation_contexts': 4, 'atoms_per_context': 2,
        'evaluation_is_fixed_finite_enumeration': True, 'population_holdout_or_generalization_claim': False,
        'natural_media_or_full_multimodal_model_claim': False, 'global_optimum_claim': False,
        'quality_tradeoff_must_remain_reported': 'CE improves while raw quality falls and squared output error rises; lower failure probability is part of the declared objective tradeoff.',
        'numeric_scope': 'analytic finite-sum derivatives evaluated in binary64; numerical checks are not formal floating-point proofs',
    },
    'issues_found': [],
}
destination = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'training_gradient_independent_review_replay.json'
if destination.exists():
    raise ValueError('refusing to overwrite an independent review')
destination.write_text(json.dumps(review, indent=2, sort_keys=True, allow_nan=False) + '\n')
print(json.dumps({'verdict': review['verdict'], 'coordinates': len(gradient_rows),
                  'five_point_max_error': errors['independent_five_point_vs_analytic'],
                  'complex_step_max_error': errors['independent_complex_step_vs_analytic'],
                  'trajectory_states': state_count, 'updates': update_count,
                  'max_trajectory_parameter_error': errors['independent_trajectory_parameters'],
                  'max_trajectory_ce_error': errors['independent_trajectory_ce'],
                  'summary': summary,
                  'metric_difference': review['training_replay']['mean_metric_differences_full_minus_omitted'],
                  'chronology': review['chronology'], 'frozen_files_read_only': True,
                  'binary_derivative': binary_derivative, 'review_sha256': sha(destination)}, indent=2))
