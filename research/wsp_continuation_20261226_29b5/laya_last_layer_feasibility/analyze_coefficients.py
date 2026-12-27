"""Exact stored-coefficient investigation; no Torch, model, or hidden input.

The script creates analysis evidence only. It never writes an adapter or a
candidate checkpoint, and does not approximate a model forward operation.
"""
import argparse
from fractions import Fraction as F
from functools import reduce
import hashlib
import json
import math
from pathlib import Path
import struct
import time

PINS = {
    'base_header_prefix.bin': 'df3e9765b093e939506282e296b6bcdc722f4c8aca1a7fda26af1b8b2d87a03c',
    'base_header.json': '22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984',
    'scorer3_bias_weight.F16.private.bin': 'a6fdd641ea43acd79511f6e46cd9b09e8de3a15aa6f740208895d7657870ebc9',
    'base-manifest.json': '3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701',
    'model.py': '64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d',
    'resident_model.py': '5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb',
    'integrity.py': '85b038abf31b281a6972d48ac2ed96c2124353f47c17316dcdb10b331de01694',
    'laya_common.py': '09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f',
    'rl_agent_config.json': '25061739243b617ad88d1219ba6f8a9c86c5881ca28df024fa2d9b3b2fcc30c6',
}
ADAPTERS = {
    'recorded_parent_four_scorer': ('RECORDED_PARENT_FOUR_SCORER.safetensors', '52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'),
    'current_candidate': ('CURRENT_CANDIDATE.safetensors', '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'),
}


def identity(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def bound(path, sha):
    b = path.read_bytes()
    if hashlib.sha256(b).hexdigest() != sha:
        raise ValueError('input identity mismatch: ' + path.name)
    return b


def tensors(raw):
    n, = struct.unpack('<Q', raw[:8])
    header = json.loads(raw[8:8+n])
    result = {}
    intervals = []
    for name, item in header.items():
        if name == '__metadata__':
            continue
        if item['dtype'] != 'F32':
            raise ValueError('unexpected adapter dtype')
        a, b = item['data_offsets']
        count = math.prod(item['shape'])
        if b - a != 4 * count or not 0 <= a <= b <= len(raw) - 8 - n:
            raise ValueError('tensor range')
        values = struct.unpack('<' + str(count) + 'f', raw[8+n+a:8+n+b])
        if not all(map(math.isfinite, values)):
            raise ValueError('nonfinite observed factor')
        result[name] = {'shape': item['shape'], 'values': tuple(F.from_float(x) for x in values)}
        intervals.append((a, b))
    intervals.sort()
    if intervals[0][0] != 0 or intervals[-1][1] != len(raw) - 8 - n or any(x[1] != y[0] for x, y in zip(intervals, intervals[1:])):
        raise ValueError('adapter payload not exactly partitioned')
    return result


def odd_numerator(value):
    value = F(value)
    if value.denominator & (value.denominator - 1):
        raise ValueError('non-dyadic coefficient')
    n = abs(value.numerator)
    if not n:
        return 0
    return n >> ((n & -n).bit_length() - 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--received', required=True)
    p.add_argument('--adapter-inputs', required=True)
    p.add_argument('--protocol', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    start = time.process_time()
    received, adapters, output = map(Path, (a.received, a.adapter_inputs, a.output))
    output.mkdir(parents=True, exist_ok=False)
    data = {n: bound(received / n, sha) for n, sha in PINS.items()}
    protocol_raw = Path(a.protocol).read_bytes()
    protocol = json.loads(protocol_raw)
    scales = tuple(map(F, protocol['frozen_affine_scale_menu']))
    if scales != tuple(map(F, ('0', '1', '-1', '1/2', '2', '4095/4096', '4097/4096'))):
        raise ValueError('scale menu changed')
    header_size, = struct.unpack('<Q', data['base_header_prefix.bin'])
    if header_size != len(data['base_header.json']) or header_size != 17504:
        raise ValueError('base header size')
    header = json.loads(data['base_header.json'])
    bias_info, weight_info = header['scorer.3.bias'], header['scorer.3.weight']
    if bias_info != {'dtype': 'F16', 'shape': [1], 'data_offsets': [643811856, 643811858]}:
        raise ValueError('bias directory')
    if weight_info != {'dtype': 'F16', 'shape': [1, 768], 'data_offsets': [643811858, 643813394]}:
        raise ValueError('weight directory')
    values = struct.unpack('<769e', data['scorer3_bias_weight.F16.private.bin'])
    if not all(map(math.isfinite, values)):
        raise ValueError('nonfinite observed last layer')
    bias = F.from_float(values[0]); weight = tuple(F.from_float(v) for v in values[1:])
    common = data['laya_common.py']
    git_blob = hashlib.sha1(b'blob ' + str(len(common)).encode() + b'\0' + common).hexdigest()
    if git_blob != '45b5e2a43d437cb50e4ac41320c4c18181749cda':
        raise ValueError('installed common source not historical allowlist')
    observed, models = {}, {}
    for label, (filename, sha) in ADAPTERS.items():
        raw = bound(adapters / filename, sha)
        ts = tensors(raw)
        an = next(n for n in ts if n.endswith('scorer.3.A'))
        bn = next(n for n in ts if n.endswith('scorer.3.B'))
        if ts[an]['shape'] != [1, 768] or ts[bn]['shape'] != [1, 1]:
            raise ValueError('last adapter shape')
        A, B = ts[an]['values'], ts[bn]['values'][0]
        delta = tuple(B * x for x in A)
        effective = tuple(w + d for w, d in zip(weight, delta))
        models[label] = {'A': A, 'B': B, 'delta': delta, 'effective': effective}
        observed[label] = {'file': filename, 'identity': identity(raw), 'factor_shapes': {'A': [1, 768], 'B': [1, 1]}, 'tensor_count': len(ts)}
    parent = models['recorded_parent_four_scorer']['effective']
    parent_sq = sum((x*x for x in parent), F(0))
    rows = []
    for label, model in models.items():
        for scale in scales:
            required = tuple(scale * e - w for e, w in zip(model['effective'], weight))
            odds = tuple(odd_numerator(x) for x in required)
            nonzero = tuple(x for x in odds if x)
            gcd = reduce(math.gcd, nonzero, 0)
            max_bits = max((x.bit_length() for x in odds), default=0)
            impossible = gcd == 1 and max_bits > 24
            controls = 'observed_factors' if scale == 1 else 'Bprime=1, Aprime=-exact_F16_base_weight' if scale == 0 else None
            if scale == 1 and required != model['delta']:
                raise ValueError('identity control')
            if scale == 0 and required != tuple(-x for x in weight):
                raise ValueError('zero control')
            if controls is not None and impossible:
                raise ValueError('criterion conflicts with exact witness')
            delta_sq = sum(((scale * e - q)**2 for e, q in zip(model['effective'], parent)), F(0))
            rows.append({'model': label, 'scale': str(scale), 'forced_output_offset_exact': str((1-scale)*bias),
                         'real_rank_one_product_possible': True,
                         'finite_F32_exact_product_proved_impossible': impossible,
                         'odd_numerator_gcd': str(gcd), 'max_odd_numerator_bits': max_bits,
                         'coefficients_with_odd_numerator_over_24_bits': sum(x.bit_length() > 24 for x in odds),
                         'known_exact_F32_coefficient_witness': controls,
                         'coefficient_square_distance_to_recorded_parent_exact': str(delta_sq),
                         'ideal_relative_distance_to_recorded_parent': math.sqrt(float(delta_sq / parent_sq)),
                         'this_is_not_the_original_F32_norm_gate': True,
                         'full_forward_equality_proved': False})
    result = {'schema': 'hepta.laya.last-scorer-exact-coefficient-result.v1',
              'completed': True, 'protocol': identity(protocol_raw),
              'source_and_bounded_input_identities': {n: identity(b) for n, b in data.items()},
              'installed_common_git_blob_matches_historical_allowlist': git_blob,
              'base_header_entries': len(header), 'base_tensor_entries': sum(n != '__metadata__' for n in header),
              'base_total_bytes_read': 8 + header_size + 1538,
              'base_full_file_sha_reverified': False,
              'base_layer': {'weight': weight_info, 'bias': bias_info, 'bias_value_exact': str(bias), 'bias_value_display': float(bias),
                             'all_769_F16_words_finite': True, 'exact_F16_to_F32_widening': True},
              'adapters': observed, 'cases': rows,
              'semantics': {'scorer_path': 'LayerNorm(768) -> Linear(768,768) -> GELU -> Linear(768,1)',
                            'last_adapter': 'base(x) + Linear(Linear(x,A),B) on row 0',
                            'alpha_or_rank_scaling': False, 'adapter_bias': False, 'base_bias_frozen': True,
                            'runtime_precision': 'explicit FP32 source profile; base stored F16',
                            'ACT_dependency': 'untempered detached PRICE softmax -> top1, gap, normalized entropy, option count -> concat pooled h -> ACT head',
                            'ACT_unchanged_from_unchanged_ACT_factors': False,
                            'GELU_hidden_global_bound_established': False},
              'CPU_seconds': time.process_time() - start,
              'new_model_calls': 0, 'new_head_forward_calls': 0, 'new_GPU_calls': 0, 'Torch_imported': False,
              'checkpoint_or_candidate_written': False, 'quality_improvement_claimed': False}
    (output / 'RESULT.private.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'completed': True, 'cases': len(rows), 'impossible_F32_products': sum(r['finite_F32_exact_product_proved_impossible'] for r in rows), 'known_exact_coefficient_controls': sum(r['known_exact_F32_coefficient_witness'] is not None for r in rows), 'CPU_seconds': result['CPU_seconds'], 'identity': identity((output / 'RESULT.private.json').read_bytes())}, sort_keys=True))


if __name__ == '__main__':
    main()
