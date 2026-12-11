"""Exact conditional confidence-cube certificate; no NN or GELU execution."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import os
import resource
import signal
import stat
import struct
import sys
import time


ALGORITHM = {
    'rows': 42, 'pooled_width': 768, 'input_width': 772, 'hidden_width': 256,
    'support': list(range(64)), 'rank': 1, 'marker_count': 7,
    'marker_word': '3ce0e0e1', 'cube_upper_bounds': [1, 2],
    'activation_absolute_error_conditions': [0, 1],
    'activation_error_conditions_are_backend_proofs': False,
    'activation_envelope': 'max(0,lower)-1/2-epsilon <= H <= max(0,upper)+epsilon',
    'W1_rounded_primitive_cap': 1546, 'readout_rounded_primitive_cap': 644,
    'rounding': 'RNE32_gradual_underflow_local_addition_tree_or_FMA_only',
    'matrix_semantics': 'RN32(W+RN32(B*A)), separate product then add',
    'matrix_radius_fraction': '1/200', 'norm_grid': 1000000,
    'matrix_rounding_error_norm_grid': 1000000000000000000,
    'sqrt2_upper': '99/70', 'sqrt128_upper': 12,
    'centers': ['original', 'current'], 'finite_readout_outputs_required': True,
    'factor_norm_caps': None, 'production_eligible': False,
    'parent_adapter_role': 'provenance_only_no_scorer_word_equality_required',
    'current_capture_binding': 'actual_current_adapter_and_original_feature_words',
    'scorer_variation_scope': 'arbitrary_scorer_parameters_only_if_pooled_W1_b1_k_fixed_and_confidence_in_named_cube',
}
HEAD_SCHEMA = {
    'temperature': ('F32', [3]), 'act_head.0.bias': ('F16', [256]),
    'act_head.0.weight': ('F16', [256, 772]), 'act_head.2.bias': ('F16', [2]),
    'act_head.2.weight': ('F16', [2, 256]),
}
ADAPTER_SCHEMA = {
    'model.act_head.2.A': ('F32', [1, 64]), 'model.act_head.2.B': ('F32', [2, 1]),
    'model.scorer.1.A': ('F32', [2, 768]), 'model.scorer.1.B': ('F32', [4, 2]),
    'model.scorer.3.A': ('F32', [1, 768]), 'model.scorer.3.B': ('F32', [1, 1]),
}
FEATURE_SCHEMA = {
    'act_input': ('F32', [1, 772]), 'g': ('F32', [1, 7, 768]),
    'm': ('F32', [1, 7, 768]), 'original_act': ('F32', [1, 2]),
    'original_price': ('F32', [1, 7]), 'marker_mask': ('BOOL', [1, 7]),
}
BUDGET = {'child_CPU_seconds': 30, 'child_wall_seconds': 80,
          'combined_CPU_seconds': 35, 'owner_wall_seconds': 90,
          'outer_watchdog_seconds': 95, 'address_space_bytes': 1073741824,
          'output_bytes': 134217728, 'max_runs': 1, 'automatic_retry': False}
FILE_KEYS = {
    'source', 'owner_source', 'rounding_source', 'math', 'head', 'adapter',
    'parent_adapter', 'input', 'capture_report', 'cloud_owner', 'cloud_identity',
    'derivation_receipt', 'resident_source', 'original_model_source',
    'upstream_source', 'attribution_exact', 'bridge_result',
}
PLAN_KEYS = {'schema', 'status', 'algorithm', 'budget', 'files', 'features',
             'output', 'cloud_source_sha256', 'scope', 'planned_work'}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def strict(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'


def packed(value):
    return {'numerator_hex': format(value.numerator, 'x'),
            'denominator_hex': format(value.denominator, 'x')}


def unpacked(value):
    need(set(value) == {'numerator_hex', 'denominator_hex'}, 'exact pair shape')
    result = F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))
    need(packed(result) == value, 'canonical exact pair')
    return result


def put(path, value):
    raw = canonical(value)
    with path.open('xb') as stream:
        stream.write(raw)
    return {'bytes': len(raw), 'sha256': sha(raw)}


def check_pin(raw, pin):
    need(type(pin['bytes']) is int and len(raw) == pin['bytes']
         and sha(raw) == pin['sha256'], 'whole file identity')


def read_pin(pin):
    path = Path(pin['path'])
    meta = path.lstat()
    need(stat.S_ISREG(meta.st_mode) and meta.st_size <= 32 * 1024**2, 'regular bounded input')
    raw = path.read_bytes()
    check_pin(raw, pin)
    return raw


def admit_plan(plan):
    need(set(plan) == PLAN_KEYS, 'protocol keys; caller teachers are forbidden')
    need(plan['schema'] == 'hepta.act.confidence-cube.protocol.v1'
         and plan['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW', 'frozen profile')
    need(plan['algorithm'] == ALGORITHM and plan['budget'] == BUDGET, 'literal profile and budget')
    need(set(plan['files']) == FILE_KEYS, 'complete pinned sources and inputs')
    need(len(plan['features']) == 42, 'complete original feature count')
    for index, item in enumerate(plan['features'], 1):
        need(set(item) == {'name', 'path', 'bytes', 'sha256'}, 'feature pin shape')
        need(item['name'] == f'FEATURE_{index:03}.safetensors', 'original ordered feature identity')


def integer_word(word, width):
    need(width in (16, 32) and type(word) is int and 0 <= word < 1 << width, 'IEEE word')
    mantissa_bits, exponent_bits = (10, 5) if width == 16 else (23, 8)
    exponent = (word >> mantissa_bits) & ((1 << exponent_bits) - 1)
    need(exponent != (1 << exponent_bits) - 1, 'finite IEEE word')
    mantissa = word & ((1 << mantissa_bits) - 1)
    number = mantissa if exponent == 0 else ((1 << mantissa_bits) | mantissa) << (exponent - 1)
    return -number if word >> (width - 1) else number


def tensors(raw, schema):
    need(8 < len(raw) < 2 * 1024**2, 'bounded safetensors container')
    length = int.from_bytes(raw[:8], 'little')
    need(1 <= length <= 65536 and 8 + length < len(raw), 'bounded tensor header')
    header = strict(raw[8:8+length])
    need(set(header) == set(schema), 'exact tensor names')
    words, spans, payloads = {}, [], {}
    for name, (dtype, shape) in schema.items():
        meta = header[name]
        need(set(meta) == {'dtype', 'shape', 'data_offsets'}, 'typed tensor declaration')
        need(meta['dtype'] == dtype and meta['shape'] == shape
             and all(type(x) is int for x in meta['shape']), 'tensor dtype and dimensions')
        lo, hi = meta['data_offsets']
        need(type(lo) is int and type(hi) is int and 0 <= lo < hi <= len(raw)-8-length, 'tensor extent')
        width = {'F16': 2, 'F32': 4, 'BOOL': 1}[dtype]
        need(hi-lo == math.prod(shape)*width, 'tensor exact byte count')
        block = raw[8+length+lo:8+length+hi]
        if dtype == 'BOOL':
            need(all(x in (0, 1) for x in block), 'canonical boolean words')
            values = list(block)
        else:
            values = list(struct.unpack('<' + str(math.prod(shape)) + ('H' if width == 2 else 'I'), block))
            for word in values:
                integer_word(word, width*8)
        words[name], payloads[name] = values, block
        spans.append((lo, hi))
    spans.sort()
    need(spans[0][0] == 0 and spans[-1][1] == len(raw)-8-length
         and all(a[1] == b[0] for a, b in zip(spans, spans[1:])), 'complete contiguous tensor layout')
    return words, payloads


def admit_x(raw):
    need(len(raw) == 42*772*4, 'complete 42 by 772 input')
    words = list(struct.unpack('<32424I', raw))
    values = [integer_word(word, 32) for word in words]
    for row in range(42):
        need(words[row*772+771] == 0x3ce0e0e1, 'fixed original marker-count word')
        need(all(0 <= values[row*772+j] <= 1 << 149 for j in range(768, 771)), 'original probability features')
    return words, values


def norm_upper(square, grid=10**6):
    need(square >= 0 and grid in (10**6, 10**18), 'norm domain')
    target = square.numerator * grid * grid
    value = math.isqrt(target // square.denominator)
    if value*value*square.denominator < target:
        value += 1
    need(value*value*square.denominator >= target
         and (value == 0 or (value-1)**2*square.denominator < target), 'least upper grid norm')
    return F(value, grid)


def negative_controls(plan, raw_x, head_raw, adapter_raw):
    controls = []

    def rejects(name, operation):
        try:
            operation()
        except (ValueError, AssertionError):
            controls.append(name)
        else:
            raise ValueError('negative control accepted: ' + name)

    def altered_plan(operation):
        changed = strict(canonical(plan)); operation(changed); admit_plan(changed)

    rejects('caller_hidden_teacher', lambda: altered_plan(lambda p: p.update(caller_hidden_box=[])))
    rejects('unregistered_cube', lambda: altered_plan(lambda p: p['algorithm'].update(cube_upper_bounds=[1, 3])))
    rejects('negative_activation_condition', lambda: altered_plan(lambda p: p['algorithm'].update(activation_absolute_error_conditions=[-1, 1])))
    rejects('matrix_FMA_substitution', lambda: altered_plan(lambda p: p['algorithm'].update(matrix_semantics='fused_BA_plus_W')))
    rejects('production_scope_forgery', lambda: altered_plan(lambda p: p['algorithm'].update(production_eligible=True)))
    rejects('row_order_pin_changed', lambda: altered_plan(lambda p: p['features'].reverse()))
    rejects('nonfinite_input', lambda: admit_x(struct.pack('<I', 0x7fc00000) + raw_x[4:]))
    wrong_k = bytearray(raw_x); wrong_k[771*4:772*4] = struct.pack('<I', 0x3f800000)
    rejects('wrong_k_word', lambda: admit_x(bytes(wrong_k)))
    rejects('input_extent', lambda: admit_x(raw_x[:-4]))
    rejects('wrong_whole_SHA', lambda: check_pin(raw_x, {'bytes': len(raw_x), 'sha256': '0'*64}))
    rejects('nonfinite_head_word', lambda: integer_word(0x7c00, 16))
    rejects('nonfinite_factor_word', lambda: integer_word(0x7f800000, 32))
    changed_head = dict(HEAD_SCHEMA); changed_head['act_head.0.weight'] = ('F16', [256, 771])
    rejects('head_input_width', lambda: tensors(head_raw, changed_head))
    changed_adapter = dict(ADAPTER_SCHEMA); changed_adapter['model.act_head.2.A'] = ('F32', [2, 64])
    rejects('rank_two_adapter', lambda: tensors(adapter_raw, changed_adapter))
    changed_support = dict(ADAPTER_SCHEMA); changed_support['model.act_head.2.A'] = ('F32', [1, 63])
    rejects('wrong_support_extent', lambda: tensors(adapter_raw, changed_support))
    need(len(controls) == 15, 'complete fixed negative controls')
    need(integer_word(0x8000, 16) == integer_word(0x80000000, 32) == 0, 'signed zero numerical semantics')
    return controls


def main():
    start_cpu, start_wall = time.process_time(), time.monotonic()
    need(not sys.flags.optimize and len(sys.argv) == 3, 'unoptimized exact invocation')
    plan_raw = Path(sys.argv[1]).read_bytes()
    need(sha(plan_raw) == sys.argv[2], 'external protocol pin')
    plan = strict(plan_raw); admit_plan(plan)
    out = Path(plan['output']); out.mkdir(exist_ok=False)
    work = {'new_neural_graph_executions': 0, 'new_GELU_calls': 0, 'new_backbone_calls': 0,
            'new_candidate_parameters': 0, 'backward_calls': 0, 'optimizer_steps': 0,
            'new_graph_DP': 0, 'new_worlds': 0, 'exact_W1_input_multiplications': 0,
            'exact_W1_reconstructions': 0, 'independent_original_group_crosschecks': 0,
            'reference_parameter_RNE32_products': 0, 'reference_parameter_RNE32_additions': 0,
            'reference_parameter_midpoint_checks': 0, 'exact_cube_unit_bounds': 0,
            'exact_hidden_unit_boxes': 0, 'exact_row_family_bounds': 0}

    def guard():
        need(time.process_time()-start_cpu <= 30 and time.monotonic()-start_wall <= 80, 'fixed numerical budget')

    def alarm(signum, frame):
        raise TimeoutError('fixed 80-second numerical wall budget')

    signal.signal(signal.SIGALRM, alarm); signal.alarm(80)
    try:
        raw = {name: read_pin(pin) for name, pin in plan['files'].items()}
        need(raw['source'] == Path(__file__).read_bytes(), 'executed source identity')
        namespace = {'__name__': 'pinned_parameter_rounding'}
        exec(compile(raw['rounding_source'], plan['files']['rounding_source']['path'], 'exec'), namespace)
        dec, wide, mul, add, check = (namespace[name] for name in ('decode', 'widen16', 'multiply32', 'add32', 'check_rounding_cell'))
        rounding_controls = namespace['contract_controls']()
        capture, owner, identity, derivation = (strict(raw[name]) for name in ('capture_report', 'cloud_owner', 'cloud_identity', 'derivation_receipt'))
        need(capture['rows'] == 42 and capture['hidden_width'] == 256, 'original capture extent')
        need(owner['status'] == 'PASS_CAPTURE_ONLY' and owner['capture_launches'] == 1
             and owner['capture_result']['sha256'] == sha(raw['capture_report']), 'single original capture receipt')
        need(identity['original_execution_proven'] is True and identity['private_confirmed'] is True
             and identity['acknowledged_kernel_id'] == 149151638 and identity['acknowledged_version'] == 1, 'original cloud identity')
        need(identity['source_sha256'] == owner['provider_executed_source']['sha256'] == plan['cloud_source_sha256'], 'executed capture source')
        need(capture['backend_RNE32_expression_conformance_formally_proved'] is False, 'preserve backend uncertainty')
        need(capture['outputs']['INPUT772.f32le'] == {'bytes': len(raw['input']), 'sha256': sha(raw['input'])}, 'captured input binding')
        for name, filename in [('head', 'actual_act_head.safetensors'), ('adapter', 'current_adapter.safetensors')]:
            need(capture['input_identities'][filename]['sha256'] == sha(raw[name]), 'captured model identity')
        reconstructed = bytearray()
        for feature in plan['features']:
            guard(); feature_raw = read_pin(feature)
            need(derivation['original_feature_members'][feature['name']] == {'bytes': len(feature_raw), 'sha256': sha(feature_raw)}, 'original full feature identity')
            words, payload = tensors(feature_raw, FEATURE_SCHEMA)
            need(words['marker_mask'] == [1]*7, 'original seven-marker scope')
            reconstructed.extend(payload['act_input'])
        need(bytes(reconstructed) == raw['input'], 'full original features reproduce complete captured X words')
        xwords, xall = admit_x(raw['input'])
        controls = negative_controls(plan, raw['input'], raw['head'], raw['adapter'])
        head, _ = tensors(raw['head'], HEAD_SCHEMA)
        adapter, _ = tensors(raw['adapter'], ADAPTER_SCHEMA)
        parent, _ = tensors(raw['parent_adapter'], {key: value for key, value in ADAPTER_SCHEMA.items() if '.scorer.' in key})
        # Parent is a separately admitted provenance artifact; scorer equality is not a cube premise.
        w1 = [[integer_word(word, 16) for word in head['act_head.0.weight'][j*772:(j+1)*772]] for j in range(256)]
        b1 = [integer_word(word, 16) for word in head['act_head.0.bias']]
        wwords = [wide(word) for word in head['act_head.2.weight']]
        w = [dec(word, 32) for word in wwords]
        b = [dec(word, 16) for word in head['act_head.2.bias']]
        awords, bwords = adapter['model.act_head.2.A'], adapter['model.act_head.2.B']
        avec, bvec = [dec(word, 32) for word in awords], [dec(word, 32) for word in bwords]
        current_c = [bvec[r]*avec[j] if j < 64 else F(0) for r in range(2) for j in range(256)]
        dwords, parameter_trace = wwords[:], []
        for r in range(2):
            for j in range(64):
                q = r*256+j; product = mul(bwords[r], awords[j]); product_value = dec(product, 32)
                check(current_c[q], product, int(bool((bwords[r]^awords[j]) >> 31)))
                word = add(wwords[q], product); dec(word, 32)
                check(w[q]+product_value, word, int(wwords[q] == product == 0x80000000))
                dwords[q] = word
                parameter_trace.append({'row': r, 'column': j, 'product_word': f'{product:08x}', 'sum_word': f'{word:08x}'})
                work['reference_parameter_RNE32_products'] += 1
                work['reference_parameter_RNE32_additions'] += 1
                work['reference_parameter_midpoint_checks'] += 2
        u, eta, maximum = F(1, 1 << 24), F(1, 1 << 150), F(((1 << 24)-1) << 104)
        k1, k2 = 1546, 644
        gamma1, gamma2 = k1*u/(1-k1*u), k2*u/(1-k2*u)
        additive1, additive2 = k1*eta/(1-k1*u), k2*eta*maximum/(1-k2*u)
        kappa = 2*u+u*u; sqrt2 = F(99, 70)
        editable_norm = norm_upper(sum(w[r*256+j]**2 for r in range(2) for j in range(64)))
        bridge = strict(raw['bridge_result'])
        need(bridge['status'] == 'COMPLETE', 'previous bridge completion; used only for independent equality')
        for key in ('head', 'adapter'):
            need(bridge['input_identities'][key] == {'bytes': len(raw[key]), 'sha256': sha(raw[key])}, 'same bridge parameters')
        centers = []
        for index, (name, c, dw) in enumerate([('original', [F(0)]*512, wwords), ('current', current_c, dwords)]):
            d = [dec(word, 32) for word in dw]
            d2, c2 = sum(value*value for value in d), sum(value*value for value in c)
            e2 = sum((d[j]-w[j]-c[j])**2 for j in range(512))
            rd, ccap, ecap = norm_upper(d2)/200, norm_upper(c2), norm_upper(e2, 10**18)
            radius = (rd+ecap+u*editable_norm+kappa*ccap+12*(2+u)*eta)/(1-kappa)
            values = {'stored_reference_norm_squared': d2, 'exact_reference_C_norm_squared': c2,
                      'reference_matrix_rounding_error_squared': e2, 'reference_matrix_rounding_error_cap': ecap,
                      'stored_matrix_radius_upper': rd, 'reference_C_norm_upper': ccap,
                      'exact_BA_radius_upper': radius, 'candidate_C_norm_upper': ccap+radius}
            previous = bridge['families'][index]
            need(previous['name'] == name and previous['stored_reference_words_sha256'] == sha(struct.pack('<512I', *dw)), 'independent stored center identity')
            need(all(unpacked(previous[key]) == value for key, value in values.items()), 'independent bridge scalar reconstruction')
            centers.append({'name': name, 'radius': radius, 'c_cap': ccap, 'candidate_cap': ccap+radius,
                            'v': [w[j]+c[j]-w[256+j]-c[256+j] for j in range(256)],
                            'public': {'name': name, 'stored_reference_words_sha256': previous['stored_reference_words_sha256'],
                                       **{key: packed(value) for key, value in values.items()}}})
        attribution = strict(raw['attribution_exact'])
        need(len(attribution['rows']) == 42, 'complete independent attribution rows')
        affine, affine_trace = [], []
        for i in range(42):
            guard(); x = xall[i*772:(i+1)*772]; units, records = [], []
            reference = attribution['rows'][i]
            need(reference['index'] == i and reference['groups_exponent'] == -173
                 and len(reference['group_coefficients_hex']) == 256, 'original attribution order and scale')
            for j, weights in enumerate(w1):
                products = [weights[k]*x[k] for k in range(768)]
                pooled, absolute_pooled = sum(products), sum(abs(value) for value in products)
                confidence = [weights[768+k]*x[768+k] for k in range(3)]
                marker, bias = weights[771]*x[771], b1[j] << 149
                groups = [pooled, *confidence, marker, bias]
                need([int(value, 16) for value in reference['group_coefficients_hex'][j]] == groups, 'independent complete W1 group reconstruction')
                alpha, absolute_fixed = pooled+marker+bias, absolute_pooled+abs(marker)+abs(bias)
                betas = weights[768:771]
                units.append((alpha, absolute_fixed, betas))
                records.append({'alpha_coefficient_hex': format(alpha, 'x'),
                                'absolute_fixed_coefficient_hex': format(absolute_fixed, 'x')})
                work['exact_W1_input_multiplications'] += 772
                work['exact_W1_reconstructions'] += 1
                work['independent_original_group_crosschecks'] += 6
            affine.append(units); affine_trace.append({'index': i, 'units': records})
        traces = {'affine': put(out/'AFFINE.private.json', {'exponent': -173, 'rows': affine_trace}),
                  'parameter_rounding': put(out/'PARAMETER_ROUNDING.private.json', parameter_trace)}
        profiles = []
        for cube in (1, 2):
            preactivations = []
            for i, units in enumerate(affine):
                guard(); row = []
                for alpha, absolute_fixed, betas in units:
                    lo_star = F(alpha+((cube*sum(min(value, 0) for value in betas)) << 149), 1 << 173)
                    hi_star = F(alpha+((cube*sum(max(value, 0) for value in betas)) << 149), 1 << 173)
                    absolute = F(absolute_fixed+((cube*sum(abs(value) for value in betas)) << 149), 1 << 173)
                    error = gamma1*absolute+additive1
                    finite = (absolute+k1*eta)/(1-k1*u) <= maximum
                    row.append((lo_star-error, hi_star+error, error, finite))
                    work['exact_cube_unit_bounds'] += 1
                preactivations.append(row)
            for epsilon in (0, 1):
                records, rows = [], []
                for i, pre in enumerate(preactivations):
                    guard()
                    lower = [max(F(0), item[0])-F(1, 2)-epsilon for item in pre]
                    upper = [max(F(0), item[1])+epsilon for item in pre]
                    maxima = [max(abs(lo), abs(hi)) for lo, hi in zip(lower, upper)]
                    hidden_domain = all(value <= 1 << 32 for value in maxima)
                    finite = all(item[3] for item in pre)
                    h2 = sum(value*value for value in maxima[:64]); hcap = norm_upper(h2)
                    absolute = [abs(b[r])+sum(abs(w[r*256+j])*maxima[j] for j in range(256)) for r in range(2)]
                    records.append({'index': i, 'lower': list(map(packed, lower)), 'upper': list(map(packed, upper)),
                                    'first_layer_error_upper': [packed(item[2]) for item in pre]})
                    work['exact_hidden_unit_boxes'] += 256
                    for center in centers:
                        margin = b[0]-b[1]+sum(value*(lower[j] if value >= 0 else upper[j]) for j, value in enumerate(center['v']))
                        loss = sqrt2*center['radius']*hcap
                        errors = [gamma2*(value+center['candidate_cap']*hcap)+additive2 for value in absolute]
                        remaining = margin-loss-sum(errors)
                        rows.append({'index': i, 'center': center['name'], 'first_layer_finite_domain': finite,
                                     'hidden_range_domain': hidden_domain, 'hidden_square_upper': packed(h2),
                                     'hidden_norm_upper': packed(hcap), 'absolute_base_terms': list(map(packed, absolute)),
                                     'center_box_margin_lower': packed(margin), 'matrix_margin_loss_upper': packed(loss),
                                     'readout_error_upper': list(map(packed, errors)), 'remaining_margin_lower': packed(remaining),
                                     'remaining_margin_approx': float(remaining),
                                     'conditional_action_zero_proved': finite and hidden_domain and remaining > 0})
                        work['exact_row_family_bounds'] += 1
                trace_name = f'BOX_B{cube}_E{epsilon}.private.json'
                traces[trace_name] = put(out/trace_name, {'cube': cube, 'epsilon_condition': epsilon, 'rows': records})
                profiles.append({'cube_upper': cube, 'activation_error_condition': epsilon,
                                 'activation_condition_proved_for_opaque_backend': False,
                                 'rows': rows, 'all_rows_two_centers_proved': all(row['conditional_action_zero_proved'] for row in rows)})
        need(work['exact_W1_input_multiplications'] == 8300544 and work['exact_W1_reconstructions'] == 10752
             and work['independent_original_group_crosschecks'] == 64512
             and work['exact_cube_unit_bounds'] == 21504 and work['exact_hidden_unit_boxes'] == 43008
             and work['exact_row_family_bounds'] == 336, 'complete preregistered work')
        guard()
        for pin in list(plan['files'].values()) + plan['features']:
            read_pin(pin)
        result = {'schema': 'hepta.act.confidence-cube.certificate.v1', 'status': 'COMPLETE',
                  'protocol_sha256': sha(plan_raw), 'source_sha256': sha(raw['source']),
                  'algorithm': ALGORITHM, 'input_identities': {name: {'bytes': len(value), 'sha256': sha(value)} for name, value in raw.items()},
                  'original_feature_identities': plan['features'], 'centers': [center['public'] for center in centers],
                  'gamma_W1': packed(gamma1), 'gamma_readout': packed(gamma2),
                  'first_layer_additive_error': packed(additive1), 'readout_additive_error': packed(additive2),
                  'profiles': profiles, 'traces': traces, 'negative_controls': controls,
                  'rounding_controls': rounding_controls, 'work': work,
                  'all_four_profiles_proved_conditionally': all(profile['all_rows_two_centers_proved'] for profile in profiles),
                  'opaque_backend_conformance_proved': False, 'activation_global_error_proved': False,
                  'deployed_F64_norm_filter_equivalence_proved': False, 'PRICE_quality_improvement_proved': False,
                  'production_eligible': False, 'PR304_claims_expanded': False,
                  'conditional_scope': 'Fixed original pooled/W1/b1/k, finite F32 confidence inside each named cube, rank1 P64 readout in exact stored-word balls, conforming RNE32 expressions, the stated activation-error condition, and finite final readouts.',
                  'result_policy': 'All predeclared rows, centers and four profiles retained. Nonpositive or domain-unavailable bounds are INCONCLUSIVE, not existence or impossibility beyond the stated sufficient certificate.'}
        put(out/'RESULT.json', result)
        need(sum(path.stat().st_size for path in out.iterdir() if path.is_file()) <= BUDGET['output_bytes'], 'complete output budget')
        guard()
        print(json.dumps({'status': 'COMPLETE', 'result_sha256': sha((out/'RESULT.json').read_bytes()),
                          'all_four_profiles_proved_conditionally': result['all_four_profiles_proved_conditionally'], 'work': work}), flush=True)
    except BaseException as error:
        put(out/'FAILURE.json', {'error': type(error).__name__ + ': ' + str(error), 'work': work})
        raise
    finally:
        signal.alarm(0)
        put(out/'COMPLETE_COST.json', {'child_process_CPU_seconds_before_final_cost_receipt': time.process_time()-start_cpu,
                                     'wall_seconds_before_final_cost_receipt': time.monotonic()-start_wall,
                                     'maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                     'work': work,
                                     'scope': 'External wait4 receipt accounts complete child lifetime including this cost write and exit.'})


if __name__ == '__main__':
    main()
