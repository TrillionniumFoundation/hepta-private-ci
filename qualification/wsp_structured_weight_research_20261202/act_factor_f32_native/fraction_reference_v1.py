"""Independent Fraction reference for the fixed-H bounded-F32 arithmetic claim.

No Torch, native kernel, erf/GELU, floating dot product, optimizer or NN call.
The fixed captured H is a condition, not independently authenticated execution.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import struct
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(item):
    raw = bytes.fromhex(item['bytes_hex'])
    assert sha(raw) == item['sha256']
    return raw


def tensor(raw, name, dtype, shape):
    size = int.from_bytes(raw[:8], 'little')
    d = json.loads(raw[8:8 + size])[name]
    assert d['dtype'] == dtype and d['shape'] == shape
    a, b = d['data_offsets']
    words = struct.unpack('<' + str(math.prod(shape)) + {'F16': 'e', 'F32': 'f'}[dtype],
                          raw[8 + size + a:8 + size + b])
    assert all(math.isfinite(x) for x in words)
    return [F.from_float(x) for x in words]


def norm_upper(squared):
    # Integer sqrt of a rational on the 1/10^6 grid, independently of Rust.
    assert squared >= 0
    target = squared.numerator * 10**12
    n = math.isqrt(target // squared.denominator)
    if n * n * squared.denominator < target:
        n += 1
    assert n * n * squared.denominator >= target
    assert n == 0 or (n - 1) ** 2 * squared.denominator < target
    return F(n, 10**6), n


def packed(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def unpack(x):
    return F(int(x['numerator']), int(x['denominator']))


def compute(raw):
    request = json.loads(raw)
    assert request['schema'] == 'hepta.laya.act.factor-f32-fixed-h-request.v1'
    model_raw, capture_raw, h_raw = (blob(request[k]) for k in ['model_request', 'capture_report', 'hidden_f32'])
    model, capture = json.loads(model_raw), json.loads(capture_raw)
    assert len(model['features']) == 42
    assert capture['outputs']['H256.f32le']['sha256'] == sha(h_raw)
    assert len(h_raw) == 42 * 256 * 4
    h_words = struct.unpack('<10752f', h_raw)
    assert all(math.isfinite(x) and abs(x) <= 2**32 for x in h_words)
    hidden = [list(map(F.from_float, h_words[i * 256:(i + 1) * 256])) for i in range(42)]
    head, adapter = blob(model['head']), blob(model['adapter'])
    w = tensor(head, 'act_head.2.weight', 'F16', [2, 256])
    b = tensor(head, 'act_head.2.bias', 'F16', [2])
    a = tensor(adapter, 'model.act_head.2.A', 'F32', [1, 64])
    factor_b = tensor(adapter, 'model.act_head.2.B', 'F32', [2, 1])
    a_sq = sum(x * x for x in a)
    b_sq = sum(x * x for x in factor_b)
    assert a_sq <= 1 and b_sq <= 1
    c = [[factor_b[r] * a[j] if j < 64 else F(0) for j in range(256)] for r in range(2)]
    original_sq = sum(x * x for x in w)
    current_sq = sum((w[r * 256 + j] + c[r][j]) ** 2 for r in range(2) for j in range(256))
    radius0 = norm_upper(original_sq)[0] / 200
    radiusc = norm_upper(current_sq)[0] / 200
    u, eta, k = F(1, 2**24), F(1, 2**150), 644
    gamma, epsilon = k * u / (1 - k * u), k * eta / (1 - k * u)
    sqrt2 = F(99, 70)
    assert sqrt2 * sqrt2 > 2
    rows = []
    for index, h in enumerate(hidden):
        h_sq = sum(x * x for x in h[:64])
        h_upper, h_numerator = norm_upper(h_sq)
        absolute = [abs(b[r]) + sum(abs(w[r * 256 + j] * h[j]) for j in range(256)) for r in range(2)]
        errors = [gamma * (x + h_upper) + epsilon for x in absolute]
        margin0 = b[0] - b[1] + sum((w[j] - w[256 + j]) * h[j] for j in range(256))
        marginc = margin0 + sum((c[0][j] - c[1][j]) * h[j] for j in range(64))
        loss0, lossc = sqrt2 * h_upper * radius0, sqrt2 * h_upper * radiusc
        remaining0, remainingc = margin0 - loss0 - sum(errors), marginc - lossc - sum(errors)
        rows.append({'index': index, 'editable_hidden_norm_squared': packed(h_sq),
                     'editable_hidden_norm_cap_numerator': h_numerator,
                     'editable_hidden_norm_cap_denominator': 10**6,
                     'base_absolute_monomial_sums': list(map(packed, absolute)),
                     'logit_rounding_error_upper': list(map(packed, errors)),
                     'original_center_real_margin': packed(margin0),
                     'current_center_real_margin': packed(marginc),
                     'original_ball_margin_loss_upper': packed(loss0),
                     'current_ball_margin_loss_upper': packed(lossc),
                     'original_family_remaining_margin': packed(remaining0),
                     'current_family_remaining_margin': packed(remainingc),
                     'original_family_action_zero_proved': remaining0 > 0,
                     'current_family_action_zero_proved': remainingc > 0})
    all_original = all(r['original_family_action_zero_proved'] for r in rows)
    all_current = all(r['current_family_action_zero_proved'] for r in rows)
    return {'schema': 'hepta.act.factor-f32.independent-fraction-reference.v1',
            'request_sha256': sha(raw), 'rows': rows,
            'outcome': 'CONDITIONALLY_PROVED_BOTH_FIXED_H_FAMILIES' if all_original and all_current else 'INCONCLUSIVE',
            'original_family_all_rows_proved': all_original,
            'current_family_all_rows_proved': all_current,
            'original_minimum_remaining_margin': packed(min(unpack(r['original_family_remaining_margin']) for r in rows)),
            'current_minimum_remaining_margin': packed(min(unpack(r['current_family_remaining_margin']) for r in rows)),
            'current_reference_a_norm_squared': packed(a_sq), 'current_reference_b_norm_squared': packed(b_sq),
            'current_reference_exact_ba_norm_squared': packed(a_sq * b_sq),
            'original_matrix_norm_squared': packed(original_sq), 'current_exact_matrix_norm_squared': packed(current_sq),
            'original_radius_upper': packed(radius0), 'current_radius_upper': packed(radiusc),
            'current_reference_inside_original_exact_ball': a_sq * b_sq <= original_sq / 40000,
            'gamma_644': packed(gamma), 'underflow_error_upper': packed(epsilon),
            'relative_matrix_radius': packed(F(1, 200)), 'sqrt2_upper': packed(sqrt2),
            'neural_forward_calls': 0, 'gelu_calls': 0, 'gradient_calls': 0,
            'conditional_fixed_H_only': True, 'backend_conformance_proved': False,
            'production_eligible': False}


def main():
    started, wall = time.process_time(), time.monotonic()
    request, output = map(Path, sys.argv[1:3])
    result = compute(request.read_bytes())
    result['reference_source_sha256'] = sha(Path(__file__).read_bytes())
    result['self_cpu_seconds'] = time.process_time() - started
    result['wall_seconds'] = time.monotonic() - wall
    raw = json.dumps(result, indent=2, sort_keys=True).encode() + b'\n'
    with output.open('xb') as f:
        f.write(raw)
    print(json.dumps({'output_sha256': sha(raw), 'output_bytes': len(raw),
                      'self_cpu_seconds': result['self_cpu_seconds'], 'wall_seconds': result['wall_seconds'],
                      'outcome': result['outcome']}), flush=True)


if __name__ == '__main__':
    main()
