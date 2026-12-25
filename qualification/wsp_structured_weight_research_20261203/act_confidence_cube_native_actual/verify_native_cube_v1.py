"""Exact comparison to the already-completed independent Python cube evidence.

No neural execution or repeated 8.3M-input reconstruction. The only derived
reference bounds here use the saved affine sums and 768 decoded beta words.
"""
from fractions import Fraction as F
import hashlib
import json
import struct


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, 'duplicate JSON key')
        value[key] = item
    return value


def strict(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def blob(value):
    need(set(value) == {'sha256', 'bytes_hex'}, 'exact pinned bytes object')
    raw = bytes.fromhex(value['bytes_hex'])
    need(sha(raw) == value['sha256'], 'complete pinned bytes identity')
    return raw


def integer(text):
    need(type(text) is str and 1 <= len(text) <= 2049, 'bounded hex coefficient')
    result = int(text, 16)
    need(format(result, 'x') == text, 'canonical hex coefficient')
    return result


def trace(value):
    need(type(value) is list and len(value) == 2, 'normalized integer trace')
    coefficient, power = integer(value[0]), value[1]
    need(type(power) is int and 0 <= power < 8192, 'bounded integer shift')
    need((coefficient == 0 and power == 0) or coefficient % 2 != 0,
         'normalized integer coefficient')
    return coefficient << power


def ratio(value):
    need(set(value) == {'coefficient_hex', 'denominator_hex', 'exponent'}, 'typed native rational')
    numerator, denominator, exponent = integer(value['coefficient_hex']), integer(value['denominator_hex']), value['exponent']
    need(denominator > 0 and denominator % 2 == 1, 'positive normalized denominator')
    need(numerator == 0 or numerator % 2 != 0, 'normalized numerator')
    need(type(exponent) is int and -8192 <= exponent <= 8192, 'bounded rational exponent')
    return F(numerator, denominator) * F(2) ** exponent


def expected(value):
    need(set(value) == {'numerator_hex', 'denominator_hex'}, 'saved exact rational')
    denominator = integer(value['denominator_hex'])
    need(denominator > 0, 'saved positive denominator')
    return F(integer(value['numerator_hex']), denominator)


def tensor_data(pinned, name):
    raw = blob(pinned)
    length = int.from_bytes(raw[:8], 'little')
    header = strict(raw[8:8+length]); entry = header[name]
    lo, hi = entry['data_offsets']
    need(0 <= lo <= hi <= len(raw)-8-length, 'reference tensor extent')
    return raw[8+length+lo:8+length+hi], entry


def beta_words(model):
    data, entry = tensor_data(model['head'], 'act_head.0.weight')
    need(entry['dtype'] == 'F16' and entry['shape'] == [256, 772], 'reference W1 layout')
    words = struct.unpack('<197632H', data)
    result = []
    for unit in range(256):
        row = []
        for word in words[unit*772+768:unit*772+771]:
            exponent, mantissa = (word >> 10) & 31, word & 1023
            need(exponent != 31, 'finite reference F16 beta')
            number = mantissa if exponent == 0 else (1024 | mantissa) << (exponent-1)
            row.append(F(-number if word >> 15 else number, 1 << 24))
        result.append(row)
    return result


def verify(native_raw, request_raw, references, plan):
    native = strict(native_raw)
    request = strict(request_raw); model_raw = blob(request['model_request']); model = strict(model_raw)
    reference = strict(references['REFERENCE_RESULT.json'])
    affine = strict(references['AFFINE.private.json'])
    parameters = strict(references['PARAMETER_ROUNDING.private.json'])
    need(reference['status'] == 'COMPLETE' and reference['all_four_profiles_proved_conditionally'] is True,
         'original completed all-profile reference')
    need(reference['source_sha256'] == plan['reference_source_sha256']
         and reference['protocol_sha256'] == plan['reference_protocol_sha256'], 'independent reference source/protocol')
    need(reference['input_identities']['math']['sha256'] == plan['math_profile_sha256'], 'same mathematical profile')
    for name, key in [('AFFINE.private.json', 'affine'), ('PARAMETER_ROUNDING.private.json', 'parameter_rounding')]:
        raw = references[name]
        need(reference['traces'][key] == {'bytes': len(raw), 'sha256': sha(raw)}, 'saved trace linked to reference RESULT')
    for name in ('BOX_B1_E0.private.json', 'BOX_B1_E1.private.json', 'BOX_B2_E0.private.json', 'BOX_B2_E1.private.json'):
        raw = references[name]
        need(reference['traces'][name] == {'bytes': len(raw), 'sha256': sha(raw)}, 'saved complete box linked to reference RESULT')
    need(native['schema'] == 'hepta.laya.act.confidence-cube-stored-f32-report.v1'
         and native['outcome'] == 'CONDITIONALLY_PROVED_ALL_FOUR_CUBE_FAMILIES', 'native profile/outcome')
    need(native['request_sha256'] == sha(request_raw)
         and native['complete_model_request_sha256'] == sha(model_raw)
         and native['named_source_binding_sha256'] == plan['named_source_binding_sha256']
         and native['math_profile_sha256'] == plan['math_profile_sha256']
         and native['upstream_source_sha256'] == request['upstream_source']['sha256'], 'complete native request/source identities')
    unsigned = dict(native); payload = unsigned.pop('complete_result_payload_sha256')
    need(sha(encode(unsigned)) == payload, 'entire native result payload hash')
    need(native['input_identities'] == {
        'head_sha256': model['head']['sha256'], 'adapter_sha256': model['adapter']['sha256'],
        'parent_adapter_sha256': model['parent_adapter']['sha256'],
        'resident_source_sha256': model['resident_source']['sha256'],
        'original_model_source_sha256': model['original_model_source']['sha256'],
        'ordered_feature_sha256': [v['sha256'] for v in model['features']]}, 'complete original ordered input identities')
    for name in ('head', 'adapter', 'parent_adapter', 'resident_source', 'original_model_source'):
        raw = blob(model[name])
        need(reference['input_identities'][name] == {'bytes': len(raw), 'sha256': sha(raw)}, 'same reference model/source '+name)
    need([v['sha256'] for v in reference['original_feature_identities']]
         == [v['sha256'] for v in model['features']], 'same 42 reference feature ordering')
    xbytes = b''.join(tensor_data(value, 'act_input')[0] for value in model['features'])
    need(len(xbytes) == 42*772*4 and reference['input_identities']['input']
         == {'bytes': len(xbytes), 'sha256': sha(xbytes)}, 'complete original features reconstruct captured X772 words')
    upstream = blob(request['upstream_source'])
    need(reference['input_identities']['upstream_source'] == {'bytes': len(upstream), 'sha256': sha(upstream)}, 'same upstream witness')
    for key in plan['required_false_fields']:
        need(native[key] is False, 'conditional authority boundary '+key)
    need(native['all_four_profiles_proved_conditionally'] is True, 'all registered conditional families')
    need(native['parent_adapter_role'] == 'source_provenance_and_separate_schema_only'
         and native['current_reference_role'] == 'complete_current_adapter_stored_word_center'
         and native['scorer_candidate_scope'] == 'arbitrary_only_while_pooled_W1_b1_k_fixed_and_confidence_in_named_cube'
         and native['conditional_scope'] == 'fixed_pooled_W1_b1_k_rank1_P64_stored_matrix_balls_RNE32_expression_activation_error_finite_outputs',
         'unchanged exact conditional scope')
    comparisons = {'global_and_center_and_row_fractions': 0, 'affine_values': 0,
                   'preactivation_values': 0, 'saved_first_layer_errors': 0,
                   'hidden_box_values': 0, 'parameter_words': 0}

    def equal(a, b, category, label):
        need(a == b, 'exact parity '+label)
        comparisons[category] += 1

    for key in ('gamma_W1', 'gamma_readout', 'first_layer_additive_error', 'readout_additive_error'):
        equal(ratio(native[key]), expected(reference[key]), 'global_and_center_and_row_fractions', key)
    need(len(native['centers']) == len(reference['centers']) == 2, 'both original/current centers')
    for actual, saved, name in zip(native['centers'], reference['centers'], ('original', 'current')):
        need(actual['name'] == saved['name'] == name, 'center order')
        need(actual['stored_reference_words_sha256'] == saved['stored_reference_words_sha256'], '512 exact stored words '+name)
        keys = set(saved) - {'name', 'stored_reference_words_sha256'}
        need(len(keys) == 8 and set(actual) == set(saved), 'complete center fields')
        for key in keys:
            equal(ratio(actual[key]), expected(saved[key]), 'global_and_center_and_row_fractions', name+'/'+key)
    need(native['parameter_rounding_trace'] == parameters and len(parameters) == 128, 'all 128 product/add word records')
    need([(v['row'], v['column']) for v in parameters] == [(r, c) for r in range(2) for c in range(64)], 'parameter trace order')
    comparisons['parameter_words'] = 256
    native_affine = native['affine_trace']
    need(type(native_affine['scale_exponent']) is int and -88 <= native_affine['scale_exponent'] <= -24,
         'native checked affine scale')
    need(affine['exponent'] == -173 and len(affine['rows']) == len(native_affine['rows']) == 42, 'saved full affine extent')
    for i, (actual, saved) in enumerate(zip(native_affine['rows'], affine['rows'])):
        need(actual['index'] == saved['index'] == i and len(actual['units']) == len(saved['units']) == 256, 'affine row order/extent')
        for j, (a, b) in enumerate(zip(actual['units'], saved['units'])):
            for key in ('alpha', 'absolute_fixed'):
                equal(F(trace(a[key]))*F(2)**native_affine['scale_exponent'],
                      F(integer(b[key+'_coefficient_hex']), 1 << 173), 'affine_values', f'{i}/{j}/{key}')
    denominator = trace(native['common_interval_denominator'])
    need(denominator == ((1 << 24)-1546) << 126, 'complete common D1 denominator')
    betas = beta_words(model)
    gamma, additive = expected(reference['gamma_W1']), expected(reference['first_layer_additive_error'])
    need(len(native['preactivation_traces']) == 2, 'both preregistered cubes')
    boxes = {name: strict(raw) for name, raw in references.items() if name.startswith('BOX_')}
    for actual, cube in zip(native['preactivation_traces'], (1, 2)):
        need(actual['cube_upper'] == cube and len(actual['rows']) == 42, 'preactivation cube/extent')
        saved_error = boxes[f'BOX_B{cube}_E0.private.json']
        for i, row in enumerate(actual['rows']):
            need(row['index'] == i and all(len(row[k]) == 256 for k in ('lower', 'upper', 'error')), 'preactivation coordinate extent')
            for j, unit in enumerate(affine['rows'][i]['units']):
                alpha = F(integer(unit['alpha_coefficient_hex']), 1 << 173)
                absolute = F(integer(unit['absolute_fixed_coefficient_hex']), 1 << 173) + cube*sum(abs(v) for v in betas[j])
                error = gamma*absolute + additive
                lo = alpha + cube*sum(min(F(0), v) for v in betas[j]) - error
                hi = alpha + cube*sum(max(F(0), v) for v in betas[j]) + error
                for key, target in (('lower', lo), ('upper', hi), ('error', error)):
                    equal(F(trace(row[key][j]), denominator), target, 'preactivation_values', f'B{cube}/{i}/{j}/{key}')
                equal(error, expected(saved_error['rows'][i]['first_layer_error_upper'][j]),
                      'saved_first_layer_errors', f'B{cube}/{i}/{j}/savederror')
    need(len(native['profiles']) == len(reference['profiles']) == 4, 'all four profile reports')
    summary = []
    for actual, saved, (cube, epsilon) in zip(native['profiles'], reference['profiles'], ((1, 0), (1, 1), (2, 0), (2, 1))):
        for item in (actual, saved):
            need(item['cube_upper'] == cube and item['activation_error_condition'] == epsilon
                 and item['activation_condition_proved_for_opaque_backend'] is False
                 and item['all_rows_two_centers_proved'] is True, 'fixed profile and conditional flag')
        box = boxes[f'BOX_B{cube}_E{epsilon}.private.json']
        need(box['cube'] == cube and box['epsilon_condition'] == epsilon
             and len(actual['hidden_boxes']) == len(box['rows']) == 42, 'full hidden boxes')
        for i, (a, b) in enumerate(zip(actual['hidden_boxes'], box['rows'])):
            need(a['index'] == b['index'] == i and all(len(v[k]) == 256 for v in (a, b) for k in ('lower', 'upper')), 'hidden box row order/extent')
            for key in ('lower', 'upper'):
                for j in range(256):
                    equal(F(trace(a[key][j]), denominator), expected(b[key][j]),
                          'hidden_box_values', f'B{cube}/E{epsilon}/{i}/{j}/{key}')
        need(len(actual['rows']) == len(saved['rows']) == 84, 'all 42 rows both centers')
        remaining = []
        for position, (a, b) in enumerate(zip(actual['rows'], saved['rows'])):
            need(a['index'] == b['index'] == position//2 and a['center'] == b['center'] == ('original', 'current')[position%2], 'row and center order')
            for key in ('first_layer_finite_domain', 'hidden_range_domain', 'conditional_action_zero_proved'):
                need(a[key] is b[key] is True, 'complete finite and positive conditions')
            for key in ('hidden_square_upper', 'hidden_norm_upper', 'center_box_margin_lower', 'matrix_margin_loss_upper', 'remaining_margin_lower'):
                equal(ratio(a[key]), expected(b[key]), 'global_and_center_and_row_fractions', f'{position}/{key}')
            for key in ('absolute_base_terms', 'readout_error_upper'):
                need(len(a[key]) == len(b[key]) == 2, 'two readout channels')
                for j in range(2):
                    equal(ratio(a[key][j]), expected(b[key][j]), 'global_and_center_and_row_fractions', f'{position}/{key}/{j}')
            remaining.append(expected(b['remaining_margin_lower']))
        equal(ratio(actual['minimum_remaining_margin_lower']), min(remaining),
              'global_and_center_and_row_fractions', f'B{cube}/E{epsilon}/minimum')
        summary.append({'cube_upper': cube, 'activation_error_condition': epsilon,
                        'all_84_rows_proved_conditionally': True,
                        'minimum_remaining_margin_lower': actual['minimum_remaining_margin_lower']})
    need(comparisons == plan['expected_comparison_counts'], 'all predeclared exact comparisons')
    need(native['work'] == plan['expected_native_work'], 'all native work counters')
    return {'status': 'PASS_COMPLETE_EXACT_PARITY', 'comparisons': comparisons,
            'profiles': summary, 'native_work': native['work'],
            'new_reference_affine_reconstructions': 0,
            'reference_beta_words_decoded': 768, 'reference_preactivation_bounds_from_saved_affine': 21504,
            'payload_sha256': payload, 'new_neural_graph_calls': 0, 'new_GELU_calls': 0,
            'new_backbone_calls': 0, 'new_optimizer_or_DP_calls': 0}
