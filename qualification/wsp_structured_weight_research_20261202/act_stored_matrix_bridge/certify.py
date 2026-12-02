"""One exact stored-matrix bridge certificate on frozen captured H, not a model run."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import resource
import signal
import struct
import sys
import time

from f32_parameter_rounding import add32, check_rounding_cell, contract_controls, decode, multiply32, pow2, widen16


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def packed(value):
    return {'numerator_hex': format(value.numerator, 'x'), 'denominator_hex': format(value.denominator, 'x')}


def write(path, value):
    raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False).encode() + b'\n'
    with path.open('xb') as stream:
        stream.write(raw)
    return {'bytes': len(raw), 'sha256': sha(raw)}


def norm_upper(square, grid=10**6):
    assert square >= 0 and grid in (10**6, 10**18)
    target = square.numerator * grid * grid
    integer = math.isqrt(target // square.denominator)
    if integer * integer * square.denominator < target:
        integer += 1
    assert integer * integer * square.denominator >= target
    assert integer == 0 or (integer - 1)**2 * square.denominator < target
    return F(integer, grid)


def tensors(raw, schema):
    size = int.from_bytes(raw[:8], 'little')
    assert 1 <= size <= 65536 and 8 + size < len(raw)
    header = json.loads(raw[8:8 + size])
    assert set(header) == set(schema)
    result, spans = {}, []
    for name, (dtype, shape) in schema.items():
        meta = header[name]
        assert set(meta) == {'dtype', 'shape', 'data_offsets'}
        assert meta['dtype'] == dtype and meta['shape'] == shape
        lo, hi = meta['data_offsets']
        assert type(lo) is int and type(hi) is int and 0 <= lo < hi <= len(raw) - 8 - size
        width = 16 if dtype == 'F16' else 32
        assert hi - lo == math.prod(shape) * (width // 8)
        words = list(struct.unpack('<' + str(math.prod(shape)) + ('H' if width == 16 else 'I'), raw[8 + size + lo:8 + size + hi]))
        mask, shift = (31, 10) if width == 16 else (255, 23)
        assert all(((word >> shift) & mask) != mask for word in words)
        result[name] = words
        spans.append((lo, hi))
    spans.sort()
    assert spans[0][0] == 0 and spans[-1][1] == len(raw) - 8 - size
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))
    return result


def main():
    cpu_start, wall_start = time.process_time(), time.monotonic()
    plan_raw = Path(sys.argv[1]).read_bytes()
    assert sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    assert plan['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW'
    assert plan['schema'] == 'hepta.act.stored-matrix-bridge.protocol.v1'
    out = Path(plan['output'])
    out.mkdir(exist_ok=False)
    work = {'new_neural_forwards': 0, 'new_GELU_calls': 0, 'backward_calls': 0,
            'optimizer_steps': 0, 'new_candidate_edits': 0, 'new_graph_DP': 0,
            'reference_parameter_RNE32_products': 0, 'reference_parameter_RNE32_additions': 0,
            'independent_parameter_midpoint_checks': 0, 'exact_readout_rows': 0}

    def guard():
        assert time.process_time() - cpu_start <= 10 and time.monotonic() - wall_start <= 30

    def alarm(signum, frame):
        raise TimeoutError('fixed 30-second proof budget')

    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(30)
    try:
        bound = {}
        for key, pin in plan['files'].items():
            guard()
            raw = Path(pin['path']).read_bytes()
            assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], key
            bound[key] = raw
        assert bound['source'] == Path(__file__).read_bytes()
        capture = json.loads(bound['capture_report'])
        owner = json.loads(bound['cloud_owner'])
        identity = json.loads(bound['cloud_identity'])
        assert identity['original_execution_proven'] and identity['private_confirmed']
        assert identity['acknowledged_kernel_id'] == 149151638 and identity['acknowledged_version'] == 1
        assert identity['source_sha256'] == owner['provider_executed_source']['sha256'] == plan['cloud_source_sha256']
        assert owner['status'] == 'PASS_CAPTURE_ONLY' and owner['capture_launches'] == 1
        assert owner['capture_result']['sha256'] == sha(bound['capture_report'])
        assert capture['rows'] == 42 and capture['hidden_width'] == 256
        assert capture['outputs']['H256.f32le'] == {'bytes': len(bound['hidden']), 'sha256': sha(bound['hidden'])}
        assert capture['input_identities']['actual_act_head.safetensors']['sha256'] == sha(bound['head'])
        assert capture['input_identities']['current_adapter.safetensors']['sha256'] == sha(bound['adapter'])
        assert capture['backend_RNE32_expression_conformance_formally_proved'] is False
        controls = contract_controls()
        head = tensors(bound['head'], {
            'temperature': ('F32', [3]), 'act_head.0.bias': ('F16', [256]),
            'act_head.0.weight': ('F16', [256, 772]), 'act_head.2.bias': ('F16', [2]),
            'act_head.2.weight': ('F16', [2, 256])})
        adapter = tensors(bound['adapter'], {
            'model.act_head.2.A': ('F32', [1, 64]), 'model.act_head.2.B': ('F32', [2, 1]),
            'model.scorer.1.A': ('F32', [2, 768]), 'model.scorer.1.B': ('F32', [4, 2]),
            'model.scorer.3.A': ('F32', [1, 768]), 'model.scorer.3.B': ('F32', [1, 1])})
        w_words = list(map(widen16, head['act_head.2.weight']))
        w = [decode(word, 32) for word in w_words]
        b = [decode(word, 16) for word in head['act_head.2.bias']]
        a_words, factor_words = adapter['model.act_head.2.A'], adapter['model.act_head.2.B']
        a, factor = ([decode(word, 32) for word in words] for words in (a_words, factor_words))
        current_c = [factor[r] * a[j] if j < 64 else F(0) for r in range(2) for j in range(256)]
        current_d_words, trace = w_words[:], []
        for r in range(2):
            for j in range(64):
                q = r * 256 + j
                product = multiply32(factor_words[r], a_words[j])
                assert product & 0x7f800000 != 0x7f800000
                product_value = decode(product, 32)
                check_rounding_cell(current_c[q], product, int(bool((factor_words[r] ^ a_words[j]) >> 31)))
                value = add32(w_words[q], product)
                assert value & 0x7f800000 != 0x7f800000
                sum_value = w[q] + product_value
                check_rounding_cell(sum_value, value, int(w_words[q] == product == 0x80000000))
                current_d_words[q] = value
                trace.append({'row': r, 'column': j, 'exact_product': packed(current_c[q]),
                              'rounded_product_word': format(product, '08x'),
                              'exact_sum': packed(sum_value), 'rounded_sum_word': format(value, '08x')})
                work['reference_parameter_RNE32_products'] += 1
                work['reference_parameter_RNE32_additions'] += 1
                work['independent_parameter_midpoint_checks'] += 2
        trace_pin = write(out / 'REFERENCE_PARAMETER_ROUNDINGS.private.json', trace)
        assert len(bound['hidden']) == 42 * 256 * 4
        hidden_words = struct.unpack('<10752I', bound['hidden'])
        hidden = [decode(word, 32) for word in hidden_words]
        assert all(abs(x) <= 2**32 for x in hidden)
        u, eta, k = pow2(-24), pow2(-150), 644
        maximum_f32 = F((1 << 24) - 1) * pow2(104)
        assert eta * maximum_f32 == F((1 << 24) - 1, 1 << 46)
        kappa, gamma = 2 * u + u * u, k * u / (1 - k * u)
        additive = k * eta * maximum_f32 / (1 - k * u)
        sqrt2, sqrt128 = F(99, 70), F(12)
        assert sqrt2 * sqrt2 > 2 and sqrt128 * sqrt128 > 128
        w_edit_square = sum(w[r * 256 + j]**2 for r in range(2) for j in range(64))
        w_edit_cap = norm_upper(w_edit_square)
        families = []
        for name, c, d_words in [('original', [F(0)] * 512, w_words), ('current', current_c, current_d_words)]:
            guard()
            d = [decode(word, 32) for word in d_words]
            d_square, c_square = sum(v*v for v in d), sum(v*v for v in c)
            error_square = sum((d[i] - w[i] - c[i])**2 for i in range(512))
            rd, c_cap, error_cap = norm_upper(d_square) / 200, norm_upper(c_square), norm_upper(error_square, 10**18)
            radius = (rd + error_cap + u*w_edit_cap + kappa*c_cap + sqrt128*(2+u)*eta) / (1-kappa)
            c_candidate_cap = c_cap + radius
            rows = []
            for index in range(42):
                guard()
                h = hidden[index * 256:(index + 1) * 256]
                h_square = sum(v*v for v in h[:64]);h_cap = norm_upper(h_square)
                absolute = [abs(b[r]) + sum(abs(w[r*256+j]*h[j]) for j in range(256)) for r in range(2)]
                errors = [gamma*(value+c_candidate_cap*h_cap)+additive for value in absolute]
                margin = b[0]-b[1]+sum((w[j]-w[256+j]+c[j]-c[256+j])*h[j] for j in range(256))
                loss = sqrt2*radius*h_cap
                remaining = margin-loss-sum(errors)
                rows.append({'index': index, 'hidden_square': packed(h_square), 'hidden_upper': packed(h_cap),
                             'absolute_base_terms': list(map(packed, absolute)), 'center_margin': packed(margin),
                             'matrix_change_margin_loss_upper': packed(loss), 'rounding_error_upper': list(map(packed, errors)),
                             'remaining_margin': packed(remaining), 'finite_output_action_zero_proved': remaining > 0})
                work['exact_readout_rows'] += 1
            families.append({'name': name, 'stored_reference_words_sha256': sha(struct.pack('<512I', *d_words)),
                             'stored_reference_norm_squared': packed(d_square), 'exact_reference_C_norm_squared': packed(c_square),
                             'reference_matrix_rounding_error_squared': packed(error_square), 'reference_matrix_rounding_error_cap': packed(error_cap),
                             'stored_matrix_radius_upper': packed(rd), 'reference_C_norm_upper': packed(c_cap),
                             'exact_BA_radius_upper': packed(radius), 'candidate_C_norm_upper': packed(c_candidate_cap),
                             'rows': rows, 'all_rows_proved': all(row['finite_output_action_zero_proved'] for row in rows)})
        guard()
        result = {'schema': 'hepta.act.stored-matrix-bridge.certificate.v1', 'status': 'COMPLETE',
                  'protocol_sha256': sha(plan_raw), 'source_sha256': sha(bound['source']),
                  'rounding_source_sha256': sha(bound['rounding_source']), 'math_sha256': sha(bound['math']),
                  'input_identities': {key: {'bytes': len(value), 'sha256': sha(value)} for key, value in bound.items()},
                  'rounding_controls': controls, 'reference_rounding_trace': trace_pin,
                  'kappa': packed(kappa), 'gamma': packed(gamma), 'finite_factor_underflow_error_upper': packed(additive),
                  'editable_W_norm_squared': packed(w_edit_square), 'editable_W_norm_upper': packed(w_edit_cap),
                  'families': families, 'all_two_families_proved': all(item['all_rows_proved'] for item in families),
                  'conditional_claim': ('Every finite-output candidate with finite F32 rank-one factors in either specified exact stored-word ball preserves action0 at these captured H rows, when the specified RNE32 expression applies.'
                                        if all(item['all_rows_proved'] for item in families)
                                        else 'INCONCLUSIVE for at least one row/family; only individual positive remaining margins establish the corresponding conditional action0 result.'),
                  'extra_factor_norm_caps_required': False, 'finite_output_validity_condition_required': True,
                  'matrix_RNE32_definition_required': True, 'readout_expression_conformance_required': True,
                  'deployed_F64_norm_filter_equivalence_proved': False, 'opaque_backend_conformance_proved': False,
                  'upstream_or_GELU_reexecuted': False, 'production_eligible': False,
                  'new_capability_or_generalization_claimed': False, 'work': work}
        write(out / 'RESULT.json', result)
        guard()
        print(json.dumps({'status': 'COMPLETE', 'all_two_families_proved': result['all_two_families_proved'],
                          'result_sha256': sha((out / 'RESULT.json').read_bytes()), 'work': work}), flush=True)
    except BaseException as error:
        write(out / 'FAILURE.json', {'error': type(error).__name__ + ': ' + str(error), 'work': work})
        raise
    finally:
        signal.alarm(0)
        write(out / 'COMPLETE_COST.json', {'process_cpu_seconds': time.process_time()-cpu_start,
              'wall_seconds': time.monotonic()-wall_start, 'maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'scope': 'Scientific child through preceding result; full waited CPU belongs to external owner.'})


if __name__ == '__main__':
    main()
