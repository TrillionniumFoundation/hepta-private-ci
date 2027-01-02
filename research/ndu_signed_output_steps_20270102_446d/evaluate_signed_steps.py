import csv, hashlib, json, pathlib, platform, sys, time
from fractions import Fraction as Q

ROOT = pathlib.Path(__file__).resolve().parent
PINS = {
    'OOF_RESULT.json': (96878, '9f4130b61baa597bf116cd07c17b19e87fb551a298a933816b9360531d4f7adc'),
    'OOF_INDEPENDENT_READBACK_V3.json': (30101, '2cc29acd1da433c803f7c6f3389ff89405795b432d54b8fd0320262b26ba9d9b'),
}
FREEZE = 'fc18bc5c0bbdb16d2872fce212cb53996cd66a68699ac81439ee18b1125ec4d6'
BETA = Q(3602879701896397, 36028797018963968)
AH = Q(2296835809958953, 2251799813685248)

def fraction(value):
    assert set(value) == {'numerator', 'denominator'}
    a, b = int(value['numerator']), int(value['denominator'])
    assert b > 0 and max(abs(a).bit_length(), b.bit_length()) <= 65536
    return Q(a, b)

def encode(value):
    if isinstance(value, Q):
        assert max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 65536
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if isinstance(value, dict): return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [encode(x) for x in value]
    return value

def pinned(name):
    raw = (ROOT / name).read_bytes()
    size, digest = PINS[name]
    assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    return raw

started = time.perf_counter()
assert not (ROOT / 'SIGNED_STEP_RESULT.json').exists(), 'one arithmetic execution only'
source = pathlib.Path(__file__).read_bytes()
source_sha = hashlib.sha256(source).hexdigest()
with (ROOT / 'SIGNED_STEP_RUN_STARTED.json').open('x') as handle:
    json.dump({'schema': 'signed-output-aggregate-arithmetic-start-v1', 'driver_sha256': source_sha,
               'source_freeze': FREEZE, 'input_pins': PINS, 'coordinate_replay': False}, handle, indent=2)
    handle.write('\n')
inputs = {name: pinned(name) for name in PINS}
original = json.loads(inputs['OOF_RESULT.json'])
reader = json.loads(inputs['OOF_INDEPENDENT_READBACK_V3.json'])
assert original['source_freeze_sha256'] == reader['actual_source_freeze_sha256'] == FREEZE
assert original['functional_completion'] and original['error'] is None and reader['passed']
assert reader['check_count'] == 81 and original['primary_support'] == 'original_common_value_guard'
assert len(original['reports']) == len(reader['ray_summaries']) == 4
rows = []
for index, (report, aggregate) in enumerate(zip(original['reports'], reader['ray_summaries'])):
    assert time.perf_counter()-started < 10.0
    assert report['index'] == aggregate['index'] == index
    d = report['direction']
    assert fraction(d['beta_word_exact']) == BETA and fraction(d['a_H_word_exact']) == AH
    assert d['support_key'] == 'original_common_value_guard'
    assert [fraction(x) for x in d['image_support']] == [Q(-4), Q(0)]
    assert fraction(d['image_mass']) == Q(1,2)
    lo, hi = [fraction(x) for x in d['F_direction_interval']]
    assert [lo, hi] == [fraction(x) for x in aggregate['F_direction_interval']] and lo <= hi < 0
    A, qbar = fraction(aggregate['A']), fraction(aggregate['speech_weighted_output_square'])
    assert A == fraction(d['A']) and A < 0 and 0 < qbar <= Q(1,2)
    gamma, curvature = -hi, (1+8*BETA)*qbar
    cap = min(Q(1), gamma/curvature, -A/qbar)
    assert cap >= Q(1, 1 << 1074), 'no positive representable dyadic candidate'
    alpha, exponent = Q(1), 0
    while alpha > cap:
        alpha /= 2
        exponent += 1
        assert exponent <= 1074
    assert 0 < alpha <= cap <= 1 and (alpha == 1 or 2*alpha > cap)
    F_lower = alpha*gamma-curvature*alpha*alpha/2
    half_tangent = alpha*gamma/2
    mse_decrease, mse_lower = -4*alpha*A-2*alpha*alpha*qbar, -2*alpha*A
    assert F_lower >= half_tangent > 0 and mse_decrease >= mse_lower > 0
    cost_upper = F_lower/(1+4*BETA)
    assert F_lower-(1+4*BETA)*(cost_upper/2)-F_lower/4 == F_lower/4
    row = {'index': index, 'ridge_label': report['ridge'],
           'original_F_direction_interval': [lo, hi], 'negative_ray_direction_lower': gamma,
           'speech_weighted_A': A, 'speech_weighted_Q': qbar, 'curvature_bound': curvature,
           'alpha_cap': cap, 'alpha': alpha, 'alpha_power_of_two_exponent': -exponent,
           'F_gain_lower': F_lower, 'half_tangent_F_lower': half_tangent,
           'conditional_U_gain_lower': F_lower/AH, 'mean_speech_MSE_decrease_exact': mse_decrease,
           'mean_speech_MSE_decrease_lower': mse_lower,
           'expected_additional_quality_cost_strict_upper': cost_upper,
           'expected_additional_quality_cost_half_budget': cost_upper/2,
           'rounding_F_error_quarter_budget': F_lower/4,
           'joint_cost_and_rounding_net_F_lower': F_lower/4,
           'joint_cost_and_rounding_net_U_lower': F_lower/(4*AH),
           'display_values_are_approximations': True}
    row['display'] = {key: format(float(row[key]), '.17g') for key in (
        'negative_ray_direction_lower', 'speech_weighted_Q', 'curvature_bound', 'alpha_cap', 'alpha',
        'F_gain_lower', 'conditional_U_gain_lower', 'mean_speech_MSE_decrease_exact',
        'mean_speech_MSE_decrease_lower', 'expected_additional_quality_cost_strict_upper',
        'joint_cost_and_rounding_net_F_lower')}
    rows.append(row)
for name, raw in inputs.items(): assert pinned(name) == raw
assert pathlib.Path(__file__).read_bytes() == source
result = {'schema': 'hepta.signed-output-four-ray-aggregate-steps.v1',
          'source_commit': '3f5d53f69a584709cfc268a554e249d1ee4c7c1c',
          'original_source_freeze_sha256': FREEZE, 'driver_sha256': source_sha,
          'input_pins': PINS, 'input_identity_before_after_equal': True,
          'constants': {'beta': BETA, 'a_H': AH, 'coordinate_quality_lipschitz': 1+4*BETA},
          'all_four_signed_ray_lower_bounds_positive': True, 'rows': rows,
          'work': {'new_aggregate_ray_arithmetic_evaluations': 4, 'new_coordinate_dot_products': 0,
                   'new_saved_row_aggregate_reductions': 0, 'new_model_calls': 0, 'new_tanh_calls': 0,
                   'new_fits': 0, 'new_inverse_roots': 0, 'new_validation_test_reads': 0,
                   'new_image_atom_reads': 0, 'prediction_arrays_written': 0, 'model_weights_written': 0},
          'qualification': {'fixed_saved_empirical_objective_only': True,
                            'uniform_over_original_admissible_fixed_image_laws': True,
                            'signed_output_candidates_constructed': 4,
                            'single_ridge_selected_for_adoption': False,
                            'native_rounded_execution_verified': False,
                            'actual_added_costs_measured': False,
                            'fresh_cross_source_acceptance_verified': False,
                            'production_adoption_authorized': False,
                            'prior_failed_fullfit_validation_changed': False},
          'runtime': {'implementation': platform.python_implementation(), 'python': sys.version,
                      'elapsed_seconds': time.perf_counter()-started}, 'passed': True}
with (ROOT / 'SIGNED_STEP_RESULT.json').open('x') as handle:
    json.dump(encode(result), handle, ensure_ascii=False, indent=2);handle.write('\n')
fields = ['index', 'ridge_label', 'alpha_power_of_two_exponent', 'alpha', 'F_gain_lower',
          'conditional_U_gain_lower', 'mean_speech_MSE_decrease_exact', 'expected_additional_quality_cost_strict_upper']
with (ROOT / 'SIGNED_STEP_DISPLAY.csv').open('x', newline='') as handle:
    writer = csv.DictWriter(handle, fieldnames=fields);writer.writeheader()
    for row in rows: writer.writerow({key: row['display'][key] if key in row['display'] else row[key] for key in fields})
print(json.dumps({'passed': True, 'aggregate_ray_evaluations': 4, 'seconds': result['runtime']['elapsed_seconds'],
                  'rows': [{'index': r['index'], 'ridge': r['ridge_label'],
                            'alpha_exponent': r['alpha_power_of_two_exponent'], **r['display']} for r in rows]}))
