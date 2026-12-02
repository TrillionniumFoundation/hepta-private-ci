"""Exact static decomposition of captured ACT inputs and frozen activation gates."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import resource
import signal
import struct
import sys
import time


GROUPS = ('pooled_768', 'top1_probability', 'top_probability_gap',
          'normalized_entropy', 'marker_count', 'first_linear_bias')
PRE_EXP = -173
MARGIN_EXP = -471


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result
        result[key] = value
    return result


def load_json(raw):
    return json.loads(raw, object_pairs_hook=unique)


def write(path, value):
    raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False).encode() + b'\n'
    with path.open('xb') as handle:
        handle.write(raw)
    return {'bytes': len(raw), 'sha256': sha(raw)}


def dyadic(coefficient, exponent):
    return {'coefficient_hex': format(coefficient, 'x'), 'exponent': exponent}


def display(coefficient, exponent):
    return float(Fraction(coefficient, 1 << -exponent))


def decode(word, width):
    assert width in (16, 32) and type(word) is int and 0 <= word < 1 << width
    bits, exponent_bits = (10, 5) if width == 16 else (23, 8)
    exponent = (word >> bits) & ((1 << exponent_bits) - 1)
    assert exponent != (1 << exponent_bits) - 1
    fraction = word & ((1 << bits) - 1)
    value = fraction if exponent == 0 else ((1 << bits) + fraction) << (exponent - 1)
    return -value if word >> (width - 1) else value


def tensors(raw, schema):
    assert 8 < len(raw) < 2 * 1024 * 1024
    count = int.from_bytes(raw[:8], 'little')
    assert 1 <= count <= 65536 and 8 + count < len(raw)
    header = load_json(raw[8:8 + count])
    assert set(header) == set(schema)
    output, spans = {}, []
    for name, (dtype, shape) in schema.items():
        meta = header[name]
        assert set(meta) == {'dtype', 'shape', 'data_offsets'}
        assert meta['dtype'] == dtype and meta['shape'] == shape
        width = {'F16': 16, 'F32': 32}[dtype]
        lo, hi = meta['data_offsets']
        assert type(lo) is int and type(hi) is int and 0 <= lo < hi <= len(raw)-8-count
        assert hi-lo == math.prod(shape) * (width//8)
        words = struct.unpack('<' + str(math.prod(shape)) + ('H' if width == 16 else 'I'),
                              raw[8+count+lo:8+count+hi])
        output[name] = [decode(word, width) for word in words]
        spans.append((lo, hi))
    spans.sort()
    assert spans[0][0] == 0 and spans[-1][1] == len(raw)-8-count
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))
    return output


def binary32(raw, count):
    assert len(raw) == count * 4
    words = struct.unpack('<' + str(count) + 'I', raw)
    return words, [decode(word, 32) for word in words]


def check_decoder():
    cases = [(16, 0, 0), (16, 0x8000, 0), (16, 1, 1), (16, 0x03ff, 1023),
             (16, 0x0400, 1024), (16, 0x3c00, 1 << 24),
             (16, 0x7bff, 2047 << 29), (16, 0xbc00, -(1 << 24)),
             (32, 0, 0), (32, 0x80000000, 0), (32, 1, 1),
             (32, 0x007fffff, (1 << 23)-1), (32, 0x00800000, 1 << 23),
             (32, 0x3f800000, 1 << 149), (32, 0x7f7fffff, ((1 << 24)-1) << 253),
             (32, 0xbf800000, -(1 << 149))]
    for width, word, expected in cases:
        assert decode(word, width) == expected
        value = struct.unpack('<e' if width == 16 else '<f', word.to_bytes(width//8, 'little'))[0]
        assert Fraction(*value.as_integer_ratio()) == Fraction(expected, 1 << (24 if width == 16 else 149))
    for width, word in [(16, 0x7c00), (16, 0xfc00), (16, 0x7e00),
                        (32, 0x7f800000), (32, 0xff800000), (32, 0x7fc00000)]:
        try:
            decode(word, width)
        except AssertionError:
            pass
        else:
            raise AssertionError('nonfinite not rejected')
    return {'exact_decoder_controls': len(cases), 'nonfinite_rejections': 6}


def main():
    start_cpu, start_wall = time.process_time(), time.monotonic()
    raw_protocol = Path(sys.argv[1]).read_bytes()
    assert sha(raw_protocol) == sys.argv[2]
    plan = load_json(raw_protocol)
    assert plan['schema'] == 'hepta.act.input-attribution.protocol.v1'
    assert plan['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW'
    out = Path(plan['output']); out.mkdir(exist_ok=False)
    work = {'exact_linear_reconstructions': 0, 'exact_input_multiplications': 0,
            'exact_readout_decompositions': 0, 'bridge_center_crosschecks': 0,
            'new_neural_graph_executions': 0, 'new_GELU_calls': 0,
            'new_candidate_parameters': 0, 'backward_calls': 0, 'optimizer_steps': 0,
            'new_worlds': 0, 'label_reads': 0}

    def guard():
        assert time.process_time()-start_cpu <= 20 and time.monotonic()-start_wall <= 45

    def alarm(signum, frame):
        raise TimeoutError('fixed 45-second static decomposition budget')

    signal.signal(signal.SIGALRM, alarm); signal.alarm(45)
    try:
        inputs = {}
        for name, pin in plan['files'].items():
            guard(); data = Path(pin['path']).read_bytes()
            assert len(data) == pin['bytes'] and sha(data) == pin['sha256'], name
            inputs[name] = data
        assert inputs['source'] == Path(__file__).read_bytes()
        cap, owner, identity = (load_json(inputs[name]) for name in ('capture_report', 'cloud_owner', 'cloud_identity'))
        assert cap['rows'] == 42 and cap['hidden_width'] == 256
        assert owner['status'] == 'PASS_CAPTURE_ONLY' and owner['capture_launches'] == 1
        assert owner['capture_result']['sha256'] == sha(inputs['capture_report'])
        assert identity['original_execution_proven'] and identity['private_confirmed']
        assert identity['acknowledged_kernel_id'] == 149151638 and identity['acknowledged_version'] == 1
        assert identity['source_sha256'] == owner['provider_executed_source']['sha256'] == plan['cloud_source_sha256']
        for name, filename in [('input', 'INPUT772.f32le'), ('z', 'Z256.f32le'), ('hidden', 'H256.f32le'),
                               ('base_output', 'BASE_ACT2.f32le'), ('current_output', 'CURRENT_ACT2.f32le')]:
            assert cap['outputs'][filename] == {'bytes': len(inputs[name]), 'sha256': sha(inputs[name])}
        for name, filename in [('head', 'actual_act_head.safetensors'), ('adapter', 'current_adapter.safetensors')]:
            assert cap['input_identities'][filename]['sha256'] == sha(inputs[name])
        bridge = load_json(inputs['bridge_result'])
        assert bridge['status'] == 'COMPLETE' and bridge['all_two_families_proved']
        for name in ('head', 'adapter', 'hidden', 'capture_report'):
            assert bridge['input_identities'][name] == {'bytes': len(inputs[name]), 'sha256': sha(inputs[name])}
        controls = check_decoder()
        head = tensors(inputs['head'], {'temperature': ('F32', [3]),
            'act_head.0.bias': ('F16', [256]), 'act_head.0.weight': ('F16', [256, 772]),
            'act_head.2.bias': ('F16', [2]), 'act_head.2.weight': ('F16', [2, 256])})
        adapter = tensors(inputs['adapter'], {'model.act_head.2.A': ('F32', [1, 64]),
            'model.act_head.2.B': ('F32', [2, 1]), 'model.scorer.1.A': ('F32', [2, 768]),
            'model.scorer.1.B': ('F32', [4, 2]), 'model.scorer.3.A': ('F32', [1, 768]),
            'model.scorer.3.B': ('F32', [1, 1])})
        xwords, xall = binary32(inputs['input'], 42*772)
        zwords, zall = binary32(inputs['z'], 42*256)
        hwords, hall = binary32(inputs['hidden'], 42*256)
        _, baseout = binary32(inputs['base_output'], 84)
        _, currentout = binary32(inputs['current_output'], 84)
        assert all(abs(x) <= (1 << 181) for x in hall)
        for i in range(42):
            assert all(0 <= xall[i*772+j] <= (1 << 149) for j in range(768, 771))
            assert xwords[i*772+771] == 0x3ce0e0e1
        w1 = [head['act_head.0.weight'][j*772:(j+1)*772] for j in range(256)]
        bias1, w2, bias2 = (head[name] for name in ('act_head.0.bias', 'act_head.2.weight', 'act_head.2.bias'))
        a, b = adapter['model.act_head.2.A'], adapter['model.act_head.2.B']
        original_v = [(w2[j]-w2[256+j]) << 274 for j in range(256)]
        current_v = [original_v[j] + ((b[0]-b[1])*a[j] if j < 64 else 0) for j in range(256)]
        readouts = [('original', original_v, baseout), ('current', current_v, currentout)]
        bmargin = (bias2[0]-bias2[1]) << 447
        totals = [0]*6; maxima = [0]*6; dominant = {'pooled_strict': 0, 'others_strict': 0, 'neither': 0}
        signs = {'positive': 0, 'negative': 0, 'zero': 0}; max_z_error = 0
        private_rows, readout_rows = [], {'original': [], 'current': []}
        input_ranges = {'pooled': [None, None], **{name: [None, None] for name in GROUPS[1:5]}}
        for i in range(42):
            guard(); x = xall[i*772:(i+1)*772]
            for name, values in [('pooled', x[:768])] + [(GROUPS[k+1], [x[768+k]]) for k in range(4)]:
                lo, hi = input_ranges[name]
                input_ranges[name] = [min(values) if lo is None else min(lo, min(values)),
                                      max(values) if hi is None else max(hi, max(values))]
            groups, zs, hs, gates, residuals = [], [], [], [], []
            for j, weights in enumerate(w1):
                if j % 32 == 0: guard()
                c = [sum(weights[k]*x[k] for k in range(768))]
                c.extend(weights[768+k]*x[768+k] for k in range(4))
                c.append(bias1[j] << 149)
                z, h = zall[i*256+j] << 24, hall[i*256+j] << 24
                gate = int(z > 0); exact_z = sum(c); residual = z-exact_z
                for k in range(6):
                    totals[k] += abs(c[k]); maxima[k] = max(maxima[k], abs(c[k]))
                rest = sum(abs(v) for v in c[1:])
                dominant['pooled_strict' if abs(c[0]) > rest else 'others_strict' if rest > abs(c[0]) else 'neither'] += 1
                signs['positive' if z > 0 else 'negative' if z < 0 else 'zero'] += 1
                max_z_error = max(max_z_error, abs(residual))
                groups.append(c); zs.append(z); hs.append(h); gates.append(gate); residuals.append(residual)
                work['exact_linear_reconstructions'] += 1
                work['exact_input_multiplications'] += 772
            private_rows.append({'index': i, 'groups_exponent': PRE_EXP,
                'group_coefficients_hex': [[format(v, 'x') for v in c] for c in groups],
                'captured_Z_coefficients_hex': [format(v, 'x') for v in zs],
                'linear_residual_coefficients_hex': [format(v, 'x') for v in residuals],
                'positive_gates': gates})
            for family_index, (name, v, observed) in enumerate(readouts):
                terms = {GROUPS[k]: sum(v[j]*gates[j]*groups[j][k] for j in range(256)) for k in range(6)}
                terms['preactivation_rounding'] = sum(v[j]*gates[j]*residuals[j] for j in range(256))
                terms['hidden_nonlinearity'] = sum(v[j]*(hs[j]-gates[j]*zs[j]) for j in range(256))
                terms['readout_bias'] = bmargin
                exact_margin = bmargin + sum(v[j]*hs[j] for j in range(256))
                assert sum(terms.values()) == exact_margin
                prior = bridge['families'][family_index]
                assert prior['name'] == name and prior['rows'][i]['index'] == i
                prior_margin = prior['rows'][i]['center_margin']
                assert Fraction(exact_margin, 1 << 471) == Fraction(int(prior_margin['numerator_hex'], 16), int(prior_margin['denominator_hex'], 16))
                observed_margin = (observed[2*i]-observed[2*i+1]) << 322
                readout_rows[name].append({'index': i, 'exponent': MARGIN_EXP,
                    'contributions_hex': {k: format(value, 'x') for k, value in terms.items()},
                    'exact_hidden_margin_hex': format(exact_margin, 'x'),
                    'observed_margin_hex': format(observed_margin, 'x'),
                    'readout_rounding_residual_hex': format(observed_margin-exact_margin, 'x'),
                    'decomposition_identity': True, 'bridge_center_identity': True})
                work['exact_readout_decompositions'] += 1; work['bridge_center_crosschecks'] += 1
        guard()
        detail = write(out/'EXACT_ATTRIBUTION.private.json', {'schema': 'hepta.act.input-attribution.detail.v1',
            'rows': private_rows, 'readouts': readout_rows, 'work': work})
        denominator = sum(totals)
        summary = {'preactivation_group_absolute_sums': {name: dyadic(totals[k], PRE_EXP) for k, name in enumerate(GROUPS)},
            'preactivation_group_absolute_maxima_display': {name: display(maxima[k], PRE_EXP) for k, name in enumerate(GROUPS)},
            'pooled_absolute_group_share_exact': {'numerator_hex': format(totals[0], 'x'), 'denominator_hex': format(denominator, 'x')},
            'pooled_absolute_group_share_display': float(Fraction(totals[0], denominator)),
            'pooled_dominance_comparison': dominant, 'captured_Z_sign_counts': signs,
            'maximum_absolute_preactivation_residual': dyadic(max_z_error, PRE_EXP),
            'maximum_absolute_preactivation_residual_display': display(max_z_error, PRE_EXP),
            'input_ranges_display': {name: [display(value, -149) for value in values] for name, values in input_ranges.items()},
            'readouts': {}}
        for name in readout_rows:
            rows = readout_rows[name]
            stats = {}
            for key in rows[0]['contributions_hex']:
                values = [int(row['contributions_hex'][key], 16) for row in rows]
                stats[key] = {'minimum_display': display(min(values), MARGIN_EXP), 'maximum_display': display(max(values), MARGIN_EXP),
                              'sum_exact': dyadic(sum(values), MARGIN_EXP), 'absolute_sum_exact': dyadic(sum(map(abs, values)), MARGIN_EXP)}
            summary['readouts'][name] = {'all_decomposition_identities': all(row['decomposition_identity'] for row in rows),
                'all_bridge_center_identities': all(row['bridge_center_identity'] for row in rows), 'contributions': stats,
                'maximum_absolute_readout_residual_display': display(max(abs(int(row['readout_rounding_residual_hex'], 16)) for row in rows), MARGIN_EXP),
                'minimum_exact_hidden_margin_display': display(min(int(row['exact_hidden_margin_hex'], 16) for row in rows), MARGIN_EXP)}
        result = {'schema': 'hepta.act.input-attribution.result.v1', 'status': 'COMPLETE',
            'protocol_sha256': sha(raw_protocol), 'source_sha256': sha(inputs['source']), 'detail': detail,
            'input_identities': {name: {'bytes': len(data), 'sha256': sha(data)} for name, data in inputs.items()},
            'summary': summary, 'work': work, 'decoder_controls': controls,
            'scope': 'Exact algebra on captured words and observed activation gates; not a causal intervention or new model-quality result.',
            'uniform_scorer_bias_candidate_statically_rejected': True, 'upstream_or_GELU_reexecuted': False,
            'backend_conformance_proved': False, 'new_model_quality_or_generalization_claimed': False, 'production_eligible': False}
        write(out/'RESULT.json', result); guard()
        print(json.dumps({'status': 'COMPLETE', 'result_sha256': sha((out/'RESULT.json').read_bytes()), 'work': work}), flush=True)
    except BaseException as error:
        write(out/'FAILURE.json', {'error': type(error).__name__ + ': ' + str(error), 'work': work})
        raise
    finally:
        signal.alarm(0)
        write(out/'COMPLETE_COST.json', {'process_cpu_seconds': time.process_time()-start_cpu,
            'wall_seconds': time.monotonic()-start_wall, 'maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope': 'Scientific child through result; complete waited child and owner costs are external.'})


if __name__ == '__main__':
    main()
