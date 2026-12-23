# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Exact host adapter and independent numeric reference for interval projection.

The host derives Brier bounds with rational arithmetic. HIA receives those bounds
and performs intersection, representability checks, and projection. This adapter
does not authenticate q, select its uncertainty set, or evaluate model quality.
"""
from fractions import Fraction
import math
import struct

MAGIC = int.from_bytes(b'BAPIN001', 'little')
OUTPUT_MAGIC = int.from_bytes(b'BAPOUT01', 'little')
MAX_ROWS = 10000
FIELDS = ('parent', 'requested', 'brier_lo', 'brier_hi', 'action_lo', 'action_hi')

def words(x):
    return struct.unpack('<Q', struct.pack('<d', x))[0]

def numeric(word):
    return struct.unpack('<d', struct.pack('<Q', word))[0]

def exact(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError('finite numeric input required; bool is not a probability')
    return Fraction(x)

def inward_bound(value, lower, is_open=False):
    value = Fraction(value)
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('finite endpoint required')
    observed = Fraction(result)
    if (lower and observed < value) or (not lower and observed > value):
        result = math.nextafter(result, math.inf if lower else -math.inf)
        observed = Fraction(result)
    return (0.0 if result == 0 else result), bool(is_open and observed == value)

def robust_brier_interval(parent, q_lower, q_upper):
    p, lower, upper = map(exact, (parent, q_lower, q_upper))
    if not 0 <= p <= 1 or not 0 <= lower <= upper <= 1:
        raise ValueError('probabilities must satisfy 0 <= lower <= upper <= 1')
    if p < lower:
        lo, hi = p, min(Fraction(1), 2 * lower - p)
    elif p > upper:
        lo, hi = max(Fraction(0), 2 * upper - p), p
    else:
        lo = hi = p
    return {'lower': inward_bound(lo, True)[0], 'upper': inward_bound(hi, False)[0],
            'exact_lower': str(lo), 'exact_upper': str(hi),
            'p0': str(p), 'q_lower': str(lower), 'q_upper': str(upper)}

def make_row(parent, requested, q_lower, q_upper, action_lower, action_upper,
             lower_open=False, upper_open=False):
    """Action endpoints are exact rationals in probability coordinates."""
    b = robust_brier_interval(parent, q_lower, q_upper)
    lo, lo_open = inward_bound(action_lower, True, lower_open)
    hi, hi_open = inward_bound(action_upper, False, upper_open)
    return {'parent': float(parent), 'requested': float(requested),
            'brier_lo': b['lower'], 'brier_hi': b['upper'], 'action_lo': lo, 'action_hi': hi,
            'lower_open': lo_open, 'upper_open': hi_open,
            'proof_inputs': {**b, 'action_lower': str(Fraction(action_lower)),
                            'action_upper': str(Fraction(action_upper)),
                            'action_lower_open': bool(lower_open), 'action_upper_open': bool(upper_open)}}

def pack_rows(rows):
    if not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError('row count outside ABI')
    result = struct.pack('<8Q', MAGIC, 1, len(rows), len(rows), 64, 64, 0, 0)
    for row in rows:
        result += struct.pack('<6d2Q', *(row[k] for k in FIELDS),
                              int(row['lower_open']) | int(row['upper_open']) << 1, 0)
    return result

def reference(wire, output_length):
    """Python numeric/max/min/nextafter reference; it uses no ordinal keys."""
    if len(wire) < 64:
        return 10, b'\xa5' * output_length
    magic, version, n, expected_n, in_stride, out_stride, r0, r1 = struct.unpack_from('<8Q', wire)
    if not (magic == MAGIC and version == 1 and n == expected_n and in_stride == out_stride == 64
            and r0 == r1 == 0 and 1 <= n <= MAX_ROWS):
        return 11, b'\xa5' * output_length
    if len(wire) != 64 + 64*n or output_length != 64 + 64*n:
        return 12, b'\xa5' * output_length
    rows = []
    for i in range(n):
        p0, proposed, blo, bhi, alo, ahi, flags, reserved = struct.unpack_from('<6d2Q', wire, 64+64*i)
        if not (all(map(math.isfinite, (p0, proposed, blo, bhi, alo, ahi))) and flags <= 3 and reserved == 0
                and 0 <= p0 <= 1 and blo <= p0 <= bhi):
            return 1000+i, b'\xa5' * output_length
        rows.append((p0, proposed, blo, bhi, alo, ahi, flags))
    result, counts = [], [0, 0, 0]
    for p0, proposed, blo, bhi, alo, ahi, flags in rows:
        lo, hi = max(blo, alo, 0.0), min(bhi, ahi, 1.0)
        lo, hi = (0.0 if x == 0 else x for x in (lo, hi))
        low_open = bool(flags & 1 and lo == alo)
        high_open = bool(flags & 2 and hi == ahi)
        oflags = int(low_open) | int(high_open) << 1
        if lo > hi or (lo == hi and (low_open or high_open)):
            status, candidate, flo, fhi, changes = 1, 0.0, 0.0, 0.0, 0
        else:
            flo = math.nextafter(lo, math.inf) if low_open else lo
            fhi = math.nextafter(hi, -math.inf) if high_open else hi
            if flo > fhi:
                status, candidate, changes = 2, 0.0, 0
            else:
                status = 0
                candidate = min(max(proposed, flo), fhi)
                candidate = 0.0 if candidate == 0 else candidate
                changes = int(candidate != p0) | int(candidate != proposed) << 1
        counts[status] += 1
        result.append(struct.pack('<8Q', status, words(candidate), words(lo), words(hi),
                                  oflags, words(flo), words(fhi), changes))
    header = struct.pack('<8Q', OUTPUT_MAGIC, 1, n, *counts, 64, 1)
    return 0, header + b''.join(result)

def decode_output(raw):
    header = struct.unpack_from('<8Q', raw)
    rows = []
    for i in range(header[2]):
        code, cand, lo, hi, flags, flo, fhi, changes = struct.unpack_from('<8Q', raw, 64+64*i)
        rows.append({'status': code, 'candidate': numeric(cand), 'lower': numeric(lo), 'upper': numeric(hi),
                     'lower_open': bool(flags & 1), 'upper_open': bool(flags & 2),
                     'feasible_lower': numeric(flo), 'feasible_upper': numeric(fhi), 'changes': changes})
    return {'rows': rows, 'counts': {'accepted': header[3], 'empty_real': header[4], 'empty_f64': header[5]}}

def verify_exact(row, output):
    if output['status'] != 0:
        return {'accepted': False}
    p, candidate = exact(row['parent']), exact(output['candidate'])
    inputs = row.get('proof_inputs')
    if inputs is None:
        return {'accepted': True, 'exact_inputs_available': False}
    ql, qu = Fraction(inputs['q_lower']), Fraction(inputs['q_upper'])
    differences = [(candidate-p) * (candidate+p-2*q) for q in (ql, qu)]
    al, au = Fraction(inputs['action_lower']), Fraction(inputs['action_upper'])
    action_ok = ((candidate > al if inputs['action_lower_open'] else candidate >= al) and
                 (candidate < au if inputs['action_upper_open'] else candidate <= au))
    if not 0 <= candidate <= 1 or max(differences) > 0 or not action_ok:
        raise AssertionError('native output violates original exact Brier/action contract')
    return {'accepted': True, 'exact_inputs_available': True,
            'worst_brier_difference': str(max(differences)), 'action_ok': action_ok}
