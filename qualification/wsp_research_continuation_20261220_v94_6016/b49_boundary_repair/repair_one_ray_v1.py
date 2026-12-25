"""One exact, frozen B49 correction ray; no model, optimizer library, or entropy."""
import resource
import signal
resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2, 384 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(40)
import hashlib
import json
import os
from pathlib import Path
import struct
import time
import traceback
from fractions import Fraction as F

HERE = Path(__file__).resolve().parent
START, CPU = time.monotonic(), time.process_time()
OUT = HERE / 'actual_ray_v1'
OUT.mkdir(mode=0o700)
EPS, GRID = F(1, 1 << 32), 1 << 48
RADIUS2 = F(7473634191514381335401, 18889465931478580854784)
MUTABLE = tuple(range(144, 192)) + (195,)
ACTIVE = (1852,1786,960,1551,1762,367,236,1905,392,1534,263,1248,961,792,906,1778,1717,1913,1781,1944,1698,92,1448)
ledger = {'rational_operations': 0, 'max_value_bits': 0, 'elimination_pivots': 0,
          'linear_solves': 0, 'candidate_serializations': 0, 'model_calls': 0,
          'gradient_calls': 0, 'new_worlds': 0, 'PMF_calls': 0, 'output_bytes': 0}


def budget():
    if time.process_time() - CPU >= 28 or time.monotonic() - START >= 37:
        raise RuntimeError('cooperative arithmetic/time budget reached')


def value(x):
    if not isinstance(x, F):
        x = F(x)
    bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
    ledger['max_value_bits'] = max(ledger['max_value_bits'], bits)
    if bits > 8192:
        raise RuntimeError('rational value exceeds 8192-bit bound')
    return x


def op(kind, a, b):
    a, b = value(a), value(b)
    ledger['rational_operations'] += 1
    if ledger['rational_operations'] > 1000000:
        raise RuntimeError('one million rational-operation budget')
    if ledger['rational_operations'] % 256 == 0:
        budget()
    if kind == '+': return value(a + b)
    if kind == '-': return value(a - b)
    if kind == '*': return value(a * b)
    if kind == '/': return value(a / b)
    raise AssertionError(kind)


def dot(a, b):
    assert len(a) == len(b)
    s = F(0)
    for x, y in zip(a, b): s = op('+', s, op('*', x, y))
    return s


def f64_word(w):
    sign, e, m = w >> 63, (w >> 52) & 2047, w & ((1 << 52) - 1)
    if e == 2047: raise ValueError('nonfinite original/serialized word')
    if e: m, power = m + (1 << 52), e - 1075
    else: power = -1074
    q = F(m << power) if power >= 0 else F(m, 1 << -power)
    return value(-q if sign else q)


def decode(raw):
    assert len(raw) % 8 == 0
    return [f64_word(w[0]) for w in struct.iter_unpack('<Q', raw)]


def nearest_even_word(q):
    """Integer RN64 plus independent adjacent-word midpoint verification."""
    sign = int(q < 0)
    x = abs(q)
    if not x: return 0
    n, d = x.numerator, x.denominator
    e = n.bit_length() - d.bit_length()
    if (n < (d << e)) if e >= 0 else ((n << -e) < d): e -= 1
    k = max(e - 52, -1074)
    num, den = (n, d << k) if k >= 0 else (n << -k, d)
    m, rem = divmod(num, den)
    m += 2 * rem > den or (2 * rem == den and m % 2 == 1)
    if m == 1 << 53: m >>= 1; k += 1
    if k == -1074 and m < 1 << 52:
        w = m
    else:
        E = k + 1075
        if not 1 <= E < 2047 or not (1 << 52) <= m < (1 << 53):
            raise ValueError('RN64 overflow or invalid normalization')
        w = (E << 52) | (m - (1 << 52))
    center = f64_word(w)
    previous = f64_word(w - 1) if w else -F(1, 1 << 1074)
    following = f64_word(w + 1) if w < 0x7fefffffffffffff else F(1 << 1024)
    lo, hi = (previous + center) / 2, (center + following) / 2
    assert lo <= x <= hi
    if x in (lo, hi): assert w % 2 == 0
    return w | (sign << 63)


def save(name, raw):
    if not isinstance(raw, bytes): raw = (json.dumps(raw, sort_keys=True, indent=2) + '\n').encode()
    if len(raw) > 4 * 1024**2 or ledger['output_bytes'] + len(raw) > 8 * 1024**2:
        raise RuntimeError('output bound')
    with (OUT / name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    ledger['output_bytes'] += len(raw)
    return {'name': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    freeze_raw = (HERE / 'FREEZE_RAY_V1.json').read_bytes()
    freeze = json.loads(freeze_raw)
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == freeze['source']['sha256']
    assert freeze['epsilon'] == str(EPS) and freeze['grid_denominator'] == GRID
    payload = {}
    for r in freeze['inputs']:
        raw = (HERE / 'inputs' / r['name']).read_bytes()
        assert len(raw) == r['bytes'] and hashlib.sha256(raw).hexdigest() == r['sha256']
        payload[r['name']] = raw
    save('INTENT.json', {'freeze_sha256': hashlib.sha256(freeze_raw).hexdigest(),
                         'one_frozen_ray': True, 'active_rows': list(ACTIVE),
                         'epsilon': str(EPS), 'model_calls_authorized': 0})
    system = json.loads(payload['LINEAR_SYSTEM.private.json'])
    proposal = json.loads(payload['SOLE_PROPOSAL.private.json'])
    old_failure = json.loads(payload['EXACT_INNER_ROWS.private.json'])
    assert tuple(proposal['active_indices']) == ACTIVE and len(set(ACTIVE)) == 23
    assert system['parameter_dimension'] == 49 and system['support_rows'] == 1236
    assert system['zero_row_indices'] == [] and system['inner_system_only'] is True
    rows = system['inequalities']; assert len(rows) == 1977
    h = decode(payload['SUPPORTED_H48.f64le']); assert len(h) == 1236 * 48
    features = [h[i * 48:(i + 1) * 48] + [F(1)] for i in range(1236)]
    assert all(abs(x) <= 1 for x in h)
    parent = decode(payload['PARENT_BODY196.f64le'])
    old = decode(payload['CANDIDATE_BODY196.f64le'])
    assert len(parent) == len(old) == 196
    beta = [old[j] for j in MUTABLE]
    assert beta == [F.from_float(float.fromhex(x)) for x in proposal['point']]
    old_raw = payload['CANDIDATE_BODY196.f64le']; parent_raw = payload['PARENT_BODY196.f64le']
    assert all(old_raw[j*8:(j+1)*8] == parent_raw[j*8:(j+1)*8] for j in range(196) if j not in MUTABLE)
    bounds = [value(F(r['bound'])) for r in rows]
    for r in rows:
        assert type(r['feature']) is int and 0 <= r['feature'] < 1236 and r['sign'] in (-1, 1)

    def row(i): return [x * rows[i]['sign'] for x in features[rows[i]['feature']]]

    A = [row(i) for i in ACTIVE]
    G = [[dot(a, b) for b in A] for a in A]
    matrix = [g[:] + [F(1)] for g in G]
    ledger['linear_solves'] += 1
    for k in range(23):
        budget()
        pivot = next((j for j in range(k, 23) if matrix[j][k]), None)
        if pivot is None: return {'eligible': False, 'reason': 'FROZEN_ACTIVE_ROWS_DEPENDENT', 'pivot': k}
        matrix[k], matrix[pivot] = matrix[pivot], matrix[k]
        divisor = matrix[k][k]
        for j in range(k, 24): matrix[k][j] = op('/', matrix[k][j], divisor)
        for i in range(23):
            if i == k: continue
            factor = matrix[i][k]
            for j in range(k, 24): matrix[i][j] = op('-', matrix[i][j], op('*', factor, matrix[k][j]))
        ledger['elimination_pivots'] += 1
    y = [matrix[i][23] for i in range(23)]
    assert all(dot(g, y) == 1 for g in G)
    direction = [dot([a[j] for a in A], y) for j in range(49)]
    assert all(dot(a, direction) == 1 for a in A)
    ray_ref = save('EXACT_RAY.private.json', {'active': list(ACTIVE), 'y': [str(x) for x in y],
                  'v': [str(x) for x in direction], 'Gram_y_equals_one': True, 'A_v_equals_one': True})
    lower, upper = F(0), F(1)
    lower_row = upper_row = None
    zero_obstructions, old_bad = [], []
    original_slacks = []
    for i in range(1977):
        a = row(i); s = op('-', dot(a, beta), bounds[i]); d = dot(a, direction)
        original_slacks.append(s)
        if s < 0: old_bad.append({'row': i, 'feature': rows[i]['feature'], 'slack': str(s)})
        if d > 0:
            t = op('/', op('-', EPS, s), d)
            if t > lower: lower, lower_row = t, i
        elif d < 0:
            t = op('/', op('-', EPS, s), d)
            if t < upper: upper, upper_row = t, i
        elif s < EPS:
            zero_obstructions.append(i)
    assert old_bad == old_failure['failed_rows'] and len(old_bad) == 10
    interval = {'lower': str(lower), 'upper': str(upper), 'lower_row': lower_row,
                'upper_row': upper_row, 'zero_obstruction_rows': zero_obstructions,
                'old_rejected_candidate_exact_failures_reproduced': 10,
                'all_rows_checked': 1977, 'ray': ray_ref}
    if zero_obstructions or lower > upper:
        return {'eligible': False, 'reason': 'NO_POINT_ON_FROZEN_RAY_WITH_FIXED_MARGIN', 'interval': interval}
    grid_n = -((-lower.numerator * GRID) // lower.denominator)
    t = F(grid_n, GRID)
    assert t >= lower and t >= 0
    interval['selected_grid_t'] = str(t)
    if t > upper:
        return {'eligible': False, 'reason': 'NO_POINT_ON_FIXED_GRID_IN_INTERVAL', 'interval': interval}
    exact = [op('+', b, op('*', t, v)) for b, v in zip(beta, direction)]
    ideal_min = None
    for i in range(1977):
        s = op('-', dot(row(i), exact), bounds[i])
        assert s >= EPS
        ideal_min = s if ideal_min is None else min(ideal_min, s)
    body = bytearray(parent_raw)
    for j, q in zip(MUTABLE, exact): body[j*8:(j+1)*8] = struct.pack('<Q', nearest_even_word(q))
    ledger['candidate_serializations'] += 1
    stored = decode(body); stored_beta = [stored[j] for j in MUTABLE]
    protection = all(body[j*8:(j+1)*8] == parent_raw[j*8:(j+1)*8] for j in range(196) if j not in MUTABLE)
    norm2 = dot([op('-', stored[j], parent[j]) for j in MUTABLE], [op('-', stored[j], parent[j]) for j in MUTABLE])
    slacks = [op('-', dot(row(i), stored_beta), bounds[i]) for i in range(1977)]
    bad = [{'row': i, 'slack': str(s)} for i, s in enumerate(slacks) if s < EPS / 2]
    eligible = protection and norm2 <= RADIUS2 and not bad
    candidate = save('CANDIDATE_BODY196.f64le', bytes(body))
    for r in freeze['inputs']:
        raw = (HERE / 'inputs' / r['name']).read_bytes()
        assert raw == payload[r['name']]
    return {'eligible': eligible, 'reason': None if eligible else 'SERIALIZED_WORD_GATE_FAILED',
            'interval': interval, 'ideal_minimum_slack': str(ideal_min),
            'stored_minimum_slack': str(min(slacks)), 'stored_margin_required': str(EPS / 2),
            'stored_margin_failures': bad, 'all_original_rows_pass': min(slacks) >= 0,
            'protected147_exact': protection, 'original_parent_squared_norm': str(norm2),
            'original_radius_squared': str(RADIUS2), 'exact_original_radius_pass': norm2 <= RADIUS2,
            'candidate': candidate, 'input_bytes_unchanged': True,
            'RN64_words': 49, 'each_RN64_word_independently_midpoint_checked': True,
            'actual_producer_executed': False, 'teacher_distribution_reused': False,
            'not_global_optimality_or_full_family_feasibility': True}


try:
    result = main()
    result.update(schema='root-b49-one-exact-ray-result-v1', completed=True)
except Exception as exc:
    result = {'schema': 'root-b49-one-exact-ray-result-v1', 'completed': False, 'eligible': False,
              'error_type': type(exc).__name__, 'error': str(exc), 'traceback': traceback.format_exc()}
result['ledger'] = dict(ledger)
result['CPU_seconds_before_result'] = time.process_time() - CPU
result['wall_seconds_before_result'] = time.monotonic() - START
ref = save('RESULT.json', result)
budget()
print(json.dumps({'result': ref, 'completed': result['completed'], 'eligible': result['eligible'],
                  'CPU_seconds_through_fsync': time.process_time() - CPU,
                  'wall_seconds_through_fsync': time.monotonic() - START}, sort_keys=True))
raise SystemExit(0 if result['completed'] else 2)
