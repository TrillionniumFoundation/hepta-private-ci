#!/usr/bin/env python3
"""Fraction oracle for Q24 ridge residual bounds; native code is unchanged."""

from __future__ import annotations

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time

import numpy as np

Q = 1 << 24
MAX_L = 1_000_000 * Q
U128_MAX = (1 << 128) - 1
R_MAX = (256 * 65 * 512 + 256 * 64 + 16 * 1_000_000) * Q**3


def checked_i128(value):
    assert -(1 << 127) <= value < (1 << 127)
    return value


def residuals(s, t, candidate, parent, l):
    out = []
    for o, row in enumerate(candidate):
        for i in range(len(row)):
            dot = 0
            for j, w in enumerate(row):
                dot = checked_i128(dot + checked_i128(w*s[j][i]))
            prior = checked_i128(l * checked_i128(candidate[o][i]-parent[o][i]))
            offset = checked_i128(Q * checked_i128(prior-t[o][i]))
            out.append(checked_i128(dot+offset))
    return out


def exact_solve(a, b):
    n, k = len(a), len(b)
    rows = [[F(v) for v in row] + [F(b[j][i]) for j in range(k)]
            for i, row in enumerate(a)]
    for i in range(n):
        pivot = rows[i][i]
        assert pivot
        rows[i] = [v / pivot for v in rows[i]]
        for j in range(n):
            if j != i:
                scale = rows[j][i]
                rows[j] = [v-scale*w for v, w in zip(rows[j], rows[i])]
    return [[rows[i][n+j] for i in range(n)] for j in range(k)]


def real_objective(z, y, w, parent, l):
    loss = sum((sum(a*F(b, Q) for a, b in zip(row, x))-F(target, Q))**2
               for x, yy in zip(z, y) for row, target in zip(w, yy))
    drift = sum((a-F(b, Q))**2 for row, old in zip(w, parent) for a, b in zip(row, old))
    return loss + F(l, Q) * drift


def binary_upper(residual, l):
    """All operations in this proposed bound path are checked to fit u128."""
    assert 1 <= len(residual) <= 1105 and 1 <= l <= MAX_L
    magnitudes = [abs(v) for v in residual]
    assert max(magnitudes) <= R_MAX
    shift = max(0, max(magnitudes).bit_length()-58)
    rounded = [(r >> shift) + int(bool(r & ((1 << shift)-1))) for r in magnitudes]
    assert max(rounded) <= (1 << 58)
    total = 0
    for r in rounded:
        square = r*r
        assert square <= U128_MAX
        total += square
        assert total <= U128_MAX
    mantissa = total//l + int(total % l != 0)
    exponent = 2*shift-120
    if not mantissa:
        return {'mantissa': 0, 'exponent': 0, 'residual_shift': shift}, F(0)
    zeros = (mantissa & -mantissa).bit_length()-1
    mantissa >>= zeros
    exponent += zeros
    bound = F(mantissa) * F(2)**exponent
    return {'mantissa': mantissa, 'exponent': exponent, 'residual_shift': shift}, bound


def binary_leq(left, right):
    a, b = left['mantissa'], right['mantissa']
    ea, eb = left['exponent'], right['exponent']
    if not a or not b:
        return not a
    top_a, top_b = a.bit_length()+ea, b.bit_length()+eb
    if top_a != top_b:
        return top_a < top_b
    if ea > eb:
        a <<= ea-eb
    else:
        b <<= eb-ea
    assert a <= U128_MAX and b <= U128_MAX
    return a <= b


def trunc_div(a, b):
    return (abs(a)//b) * (-1 if a < 0 else 1)


def main():
    started = time.perf_counter()
    cases = []
    for seed in range(8):
        rng = np.random.default_rng(seed)
        n, p, k = 9, 3, 2
        z = [[int(v) for v in row]+[Q] for row in rng.integers(-Q, Q+1, size=(n, p-1))]
        y = rng.integers(-Q, Q+1, size=(n, k)).tolist()
        parent = rng.integers(-Q//4, Q//4+1, size=(k, p)).tolist()
        l = [Q//8, Q//2, Q, 2*Q][seed % 4]
        s = [[sum(x[i]*x[j] for x in z) for j in range(p)] for i in range(p)]
        t = [[sum(yy[o]*x[j] for x, yy in zip(z, y)) for j in range(p)] for o in range(k)]
        h_int = [[s[i][j]+(l*Q if i == j else 0) for j in range(p)] for i in range(p)]
        b_int = [[t[o][j]+l*parent[o][j] for j in range(p)] for o in range(k)]
        optimum = exact_solve(h_int, b_int)
        approximate = np.linalg.solve(np.array(h_int, dtype=float), np.array(b_int, dtype=float).T).T
        candidate = np.where(approximate >= 0, np.floor(approximate*Q+.5),
                             np.ceil(approximate*Q-.5)).astype(np.int64).tolist()
        residual = residuals(s, t, candidate, parent, l)
        assert max(map(abs, residual)) <= R_MAX and max(map(abs, residual)).bit_length() <= 127
        candidate_real = [[F(v, Q) for v in row] for row in candidate]
        real = real_objective(z, y, candidate_real, parent, l)
        exact_gap = real-real_objective(z, y, optimum, parent, l)
        residual_bound = F(sum(v*v for v in residual), l*Q**5)
        encoded, dyadic_bound = binary_upper(residual, l)
        assert 0 <= exact_gap <= residual_bound <= dyadic_bound
        budget = {'mantissa': 1, 'exponent': -20}
        assert binary_leq(encoded, budget)

        native = F(0)
        bridge = F(0)
        for x, yy in zip(z, y):
            for row, target in zip(candidate, yy):
                predicted = trunc_div(sum(a*b for a, b in zip(row, x)), Q)
                assert abs(predicted) <= 8*Q
                error = F(predicted-target, Q)
                native += error**2
                bridge += 2*abs(error)/Q + F(1, Q**2)
        native += F(l, Q)*sum((F(v-old, Q))**2 for row, orig in zip(candidate, parent)
                              for v, old in zip(row, orig))
        uniform_bridge = n*k*(F(32, Q)+F(1, Q**2))
        assert abs(native-real) <= bridge <= uniform_bridge
        cases.append({'seed': seed, 'ridge_q24': l,
                      'exact_gap_fraction': str(exact_gap),
                      'exact_gap_descriptive_float': float(exact_gap),
                      'residual_bound_descriptive_float': float(residual_bound),
                      'binary_upper': encoded,
                      'binary_upper_descriptive_float': float(dyadic_bound),
                      'native_minus_real_descriptive_float': float(native-real),
                      'bridge_bound_descriptive_float': float(bridge)})
        if seed == 0:
            fixture = {'rows_including_bias_q24': z, 'targets_q24': y,
                       'parent_rows_including_bias_q24': parent,
                       'candidate_rows_including_bias_q24': candidate,
                       'ridge_q24': l, 'expected_binary_upper': encoded,
                       'exact_gap_fraction': str(exact_gap)}

    # Stress sizes too large to square in u128 directly; Python Fraction is only
    # the independent qualification oracle, not the proposed production path.
    stresses = []
    for size in (1, 17, 1105):
        for magnitude in (0, 1, (1 << 58)-1, 1 << 58, (1 << 58)+1, R_MAX):
            for l in (1, Q, MAX_L):
                values = [magnitude-i % 2 if magnitude else 0 for i in range(size)]
                encoded, bound = binary_upper(values, l)
                truth = F(sum(r*r for r in values), l*Q**5)
                assert truth <= bound
                assert binary_leq(encoded, encoded)
                stresses.append({'terms': size, 'residual_bits': magnitude.bit_length(),
                                 'norm_square_bits': sum(r*r for r in values).bit_length(),
                                 'bound': encoded})
    for left in stresses:
        for right in stresses[::13]:
            a, b = left['bound'], right['bound']
            exact_comparison = F(a['mantissa'])*F(2)**a['exponent'] <= F(b['mantissa'])*F(2)**b['exponent']
            assert binary_leq(a, b) == exact_comparison
    unsupported = F.from_float(.1)*Q
    assert unsupported.denominator != 1
    wide_residual = [16*1_000_000*Q**3]*64 + [(16*1_000_000+16)*Q**3]
    wide_encoded, wide_bound = binary_upper(wide_residual*17, MAX_L)
    wide_exact_gap = F(17*64*256*1_000_000 + 17*256*(1_000_000+1))
    wide_oracle = F(sum(r*r for r in wide_residual)*17, MAX_L*Q**5)
    assert wide_exact_gap <= wide_oracle <= wide_bound
    fixture['wide_valid_head_case'] = {
        'rows': 1, 'non_bias_features': 64, 'trained_outputs': 17,
        'input_features': 'all zero', 'targets': '-8 Q24',
        'parent_learned_parameters': '-8 Q24', 'candidate_learned_parameters': '+8 Q24',
        'uncertainty': 'all zero and frozen', 'ridge_q24': MAX_L,
        'expected_binary_upper': wide_encoded,
        'exact_affine_gap': str(wide_exact_gap),
        'raw_norm_square_bits': (sum(r*r for r in wide_residual)*17).bit_length(),
    }
    directory = Path(__file__).resolve().parent
    source = directory.parents[1]/'codex-rs/hepta-neuron/src'
    report = {
        'scope': 'Exact Fraction oracle, checked u128 simulation, frozen native implementation.',
        'float_fields': 'Descriptive only; all certificate and bridge assertions use exact Fraction.',
        'cases': cases, 'stress_cases': len(stresses),
        'max_raw_norm_square_bits': max(x['norm_square_bits'] for x in stresses),
        'maximum_legal_residual_bound': str(R_MAX),
        'maximum_legal_residual_bits': R_MAX.bit_length(),
        'unsupported_example': 'FP64 0.1 is not an exact Q24 ridge coefficient.',
        'source_sha256': {name: hashlib.sha256((source/name).read_bytes()).hexdigest()
                          for name in ('cell_head.rs', 'cell_head_ridge_statistics.rs',
                                       'cell_edge_objective.rs')},
        'elapsed_seconds': time.perf_counter()-started,
    }
    (directory/'exact_residual_results.json').write_text(json.dumps(report, indent=2)+'\n')
    (directory/'fraction_fixture.json').write_text(json.dumps(fixture, indent=2)+'\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'cases'}, indent=2))
    print(json.dumps(cases[0], indent=2))


if __name__ == '__main__':
    main()
