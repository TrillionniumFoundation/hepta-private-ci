"""Frozen RN32 storage ablation and one quantization-aware exact B49 ray."""
import resource
import signal
resource.setrlimit(resource.RLIMIT_CPU, (45, 46))
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(60)
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import time
import traceback
from fractions import Fraction as F

HERE = Path(__file__).resolve().parent
START, CPU = time.monotonic(), time.process_time()
OUT = HERE / 'actual_v1'
OUT.mkdir(mode=0o700)
MUTABLE = tuple(range(144, 192)) + (195,)
EPS, U, LAMBDA = F(1, 1 << 32), F(1, 1 << 24), F(1, 1 << 150)
GRID = 1 << 48
MAX32 = F((1 << 128) - (1 << 104))
RADIUS2 = F(7473634191514381335401, 18889465931478580854784)
LEDGER = {'rational_operations': 0, 'maximum_rational_bits': 0,
          'RN32_words': 0, 'candidate_bodies_serialized': 0,
          'new_linear_solves': 0, 'model_calls': 0, 'gradient_calls': 0,
          'optimizer_calls': 0, 'new_worlds': 0, 'PMF_calls': 0,
          'input_bytes': 0, 'output_bytes': 0}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def budget():
    need(time.process_time() - CPU < 43 and time.monotonic() - START < 57,
         'bounded arithmetic experiment')


def val(x):
    x = x if isinstance(x, F) else F(x)
    bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
    LEDGER['maximum_rational_bits'] = max(LEDGER['maximum_rational_bits'], bits)
    need(bits <= 16384, 'bounded exact integer width')
    return x


def op(kind, a, b):
    LEDGER['rational_operations'] += 1
    need(LEDGER['rational_operations'] <= 1600000, 'arithmetic count cap')
    if LEDGER['rational_operations'] % 256 == 0:
        budget()
    a, b = val(a), val(b)
    if kind == '+': return val(a + b)
    if kind == '-': return val(a - b)
    if kind == '*': return val(a * b)
    if kind == '/': return val(a / b)
    raise ValueError('unknown operation')


def dot(a, b):
    need(len(a) == len(b), 'same vector dimension')
    s = F(0)
    for x, y in zip(a, b):
        s = op('+', s, op('*', x, y))
    return s


def binary_word(w, fraction_bits, exponent_bits, bias):
    e = (w >> fraction_bits) & ((1 << exponent_bits) - 1)
    m = w & ((1 << fraction_bits) - 1)
    need(e != (1 << exponent_bits) - 1, 'finite stored word')
    if e:
        m += 1 << fraction_bits
        k = e - bias - fraction_bits
    else:
        k = 1 - bias - fraction_bits
    q = F(m << k) if k >= 0 else F(m, 1 << -k)
    return val(-q if w >> (fraction_bits + exponent_bits) else q)


def f32(w):
    return binary_word(w, 23, 8, 127)


def decode64(raw):
    need(len(raw) % 8 == 0, 'complete F64 word image')
    return [binary_word(w[0], 52, 11, 1023) for w in struct.iter_unpack('<Q', raw)]


def nearest_even32(q):
    sign, x = int(q < 0), abs(q)
    need(x <= MAX32, 'pre-round finite range')
    if not x:
        word = 0
    else:
        n, d = x.numerator, x.denominator
        e = n.bit_length() - d.bit_length()
        if (n < (d << e)) if e >= 0 else ((n << -e) < d):
            e -= 1
        k = max(e - 23, -149)
        num, den = (n, d << k) if k >= 0 else (n << -k, d)
        m, remainder = divmod(num, den)
        m += 2 * remainder > den or (2 * remainder == den and m % 2 == 1)
        if m == 1 << 24:
            m >>= 1
            k += 1
        if k == -149 and m < 1 << 23:
            word = m
        else:
            exponent = k + 150
            need(1 <= exponent < 255 and (1 << 23) <= m < (1 << 24), 'normal RN32 word')
            word = (exponent << 23) | (m - (1 << 23))
    center = f32(word)
    previous = f32(word - 1) if word else -F(1, 1 << 149)
    following = f32(word + 1) if word < 0x7f7fffff else F(1 << 128)
    lo, hi = (previous + center) / 2, (center + following) / 2
    need(lo <= x <= hi, 'independent exact RN32 midpoint check')
    need(x not in (lo, hi) or word % 2 == 0, 'RN32 ties to even')
    word |= sign << 31
    LEDGER['RN32_words'] += 1
    return word


def version(s):
    return tuple(getattr(s, k) for k in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink'))


def read_bound(item):
    path = Path(item['path'])
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         'fixed regular original input')
    need(before.st_size == item['bytes'], 'input size')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(version(os.fstat(stream.fileno())) == version(before), 'opened input identity')
        raw = stream.read(before.st_size + 1)
        need(version(os.fstat(stream.fileno())) == version(before), 'input stable during read')
    need(version(path.lstat()) == version(before) and len(raw) == item['bytes'] and
         hashlib.sha256(raw).hexdigest() == item['sha256'], 'complete unchanged input SHA')
    LEDGER['input_bytes'] += len(raw)
    need(LEDGER['input_bytes'] <= 8 * 1024**2, 'input byte cap')
    return raw


def save(name, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    need(len(raw) <= 4 * 1024**2 and LEDGER['output_bytes'] + len(raw) <= 8 * 1024**2,
         'output byte cap')
    with (OUT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    LEDGER['output_bytes'] += len(raw)
    return {'name': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    need(len(sys.argv) == 2, 'one external frozen protocol SHA')
    protocol_raw = (HERE / 'PROTOCOL.json').read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == sys.argv[1], 'protocol pin')
    protocol = json.loads(protocol_raw)
    need(hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == protocol['source']['sha256'], 'executed source pin')
    payload = {name: read_bound(item) for name, item in protocol['inputs'].items()}
    need(hashlib.sha256((HERE / 'METHOD_PREFROZEN_ZH.md').read_bytes()).hexdigest() == protocol['method']['sha256'], 'method pin')
    a = json.loads(payload['A_RESULT'])
    b = json.loads(payload['B_RESULT'])
    acceptance = json.loads(payload['A_ACCEPTANCE'])
    b_acceptance = json.loads(payload['B_ACCEPTANCE'])
    need(a['completed'] and a['eligible'] and b['completed'] and b['accepted'], 'original actual F64 success')
    need(acceptance['authoritative_exit_code'] == 0 and acceptance['matching_final_stdout_and_RESULT'], 'original A terminal')
    need(acceptance['result_sha256'] == hashlib.sha256(payload['A_RESULT']).hexdigest(), 'A result source')
    need(b_acceptance['authoritative_exit_code'] == 0 and b_acceptance['matching_final_stdout_and_RESULT']
         and b_acceptance['result_sha256'] == hashlib.sha256(payload['B_RESULT']).hexdigest(), 'original B terminal and result')
    need(a['candidate']['sha256'] == b['candidate_sha256'] == hashlib.sha256(payload['F64_ACCEPTED']).hexdigest(), 'same actual F64 candidate')
    save('INTENT.json', {'protocol_sha256': sys.argv[1], 'arms': ['naive_RN32_storage', 'one_robust_RN32_ray'],
                         'model_calls': 0, 'new_linear_solves': 0, 'original_F64_candidate': a['candidate']['sha256']})
    system, ray = json.loads(payload['SYSTEM']), json.loads(payload['RAY'])
    need(a['interval']['ray']['sha256'] == hashlib.sha256(payload['RAY']).hexdigest(), 'actual previously solved direction')
    rows = system['inequalities']
    need(system['parameter_dimension'] == 49 and system['support_rows'] == 1236 and len(rows) == 1977
         and system['zero_row_indices'] == [] and system['inner_system_only'], 'fixed original inequality family')
    h = decode64(payload['H48'])
    need(len(h) == 1236 * 48 and all(abs(x) <= 1 for x in h), 'fixed hidden domain')
    features = [h[i*48:(i+1)*48] + [F(1)] for i in range(1236)]
    parent, origin, accepted = map(decode64, [payload['PARENT'], payload['ORIGINAL_POINT'], payload['F64_ACCEPTED']])
    need(len(parent) == len(origin) == len(accepted) == 196, 'body196')
    need(all(payload[name][i*8:(i+1)*8] == payload['PARENT'][i*8:(i+1)*8]
             for name in ('ORIGINAL_POINT', 'F64_ACCEPTED') for i in range(196) if i not in MUTABLE),
         'historical endpoints share original protection')
    beta, v = [origin[i] for i in MUTABLE], [val(F(x)) for x in ray['v']]
    need(len(v) == 49 and len(ray['active']) == len(set(ray['active'])) == 23, 'one frozen direction')
    for i in ray['active']:
        row = rows[i]
        need(dot([x * row['sign'] for x in features[row['feature']]], v) == 1, 'actual frozen active direction')
    for row in rows:
        need(type(row['feature']) is int and 0 <= row['feature'] < 1236 and row['sign'] in (-1, 1), 'row axis')
    bounds = [val(F(row['bound'])) for row in rows]

    def body32(point, name, zero_signs=None):
        body, words, stored = bytearray(payload['PARENT']), [], []
        for position, (j, q) in enumerate(zip(MUTABLE, point)):
            word = nearest_even32(q)
            if not q and zero_signs is not None:
                word |= zero_signs[position] << 31
            raw = struct.pack('<d', struct.unpack('<f', struct.pack('<I', word))[0])
            need(decode64(raw)[0] == f32(word), 'lossless RN32 to F64 widening')
            body[j*8:(j+1)*8] = raw
            words.append(word)
            stored.append(f32(word))
        LEDGER['candidate_bodies_serialized'] += 1
        ref = save(name + '_BODY196.f64le', bytes(body))
        point_ref = save(name + '_MUTABLE49.f32le', b''.join(struct.pack('<I', w) for w in words))
        scores = [dot(f, stored) for f in features]
        slacks = [op('-', row['sign'] * scores[row['feature']], bound) for row, bound in zip(rows, bounds)]
        delta = [op('-', q, parent[i]) for i, q in zip(MUTABLE, stored)]
        norm2 = dot(delta, delta)
        protected = all(body[i*8:(i+1)*8] == payload['PARENT'][i*8:(i+1)*8] for i in range(196) if i not in MUTABLE)
        failed = [{'row': i, 'slack': str(s)} for i, s in enumerate(slacks) if s < EPS]
        result = {'body': ref, 'mutable_words': point_ref, 'all1977_original_rows_pass': min(slacks) >= 0,
                  'negative_row_count': sum(s < 0 for s in slacks), 'minimum_exact_slack': str(min(slacks)),
                  'positive_margin_pass': not failed, 'margin_failure_count': len(failed),
                  'protected147_exact': protected, 'norm2_original_parent': str(norm2),
                  'original_radius2': str(RADIUS2), 'original_radius_pass': norm2 <= RADIUS2,
                  'eligible_for_separate_producer_check': protected and norm2 <= RADIUS2 and not failed,
                  'RN32_midpoint_checked_words': 49, 'lossless_widening_words': 49}
        result['failed_rows'] = save(name + '_FAILED_ROWS.private.json', failed)
        return result, stored

    accepted_raw_words = [word[0] for word in struct.iter_unpack('<Q', payload['F64_ACCEPTED'])]
    naive, _ = body32([accepted[i] for i in MUTABLE], 'NAIVE',
                      [accepted_raw_words[i] >> 63 for i in MUTABLE])
    base = []
    for f in features:
        base.append((dot(f, beta), dot(f, v),
                     op('+', op('*', U, dot([abs(x) for x in f], [abs(x) for x in beta])),
                        op('*', LAMBDA, sum(abs(x) for x in f))),
                     op('*', U, dot([abs(x) for x in f], [abs(x) for x in v]))))
    lower, upper, lower_at, upper_at = F(0), F(1), None, None
    zero_obstructions = []
    for i, (row, bound) in enumerate(zip(rows, bounds)):
        z, d, e0, e1 = base[row['feature']]
        s = op('-', row['sign'] * z, bound)
        gain = op('-', row['sign'] * d, e1)
        required = op('-', op('+', EPS, e0), s)
        if gain > 0:
            t = op('/', required, gain)
            if t > lower: lower, lower_at = t, ['constraint', i]
        elif gain < 0:
            t = op('/', required, gain)
            if t < upper: upper, upper_at = t, ['constraint', i]
        elif required > 0:
            zero_obstructions.append(i)
    for j, (x, direction) in enumerate(zip(beta, v)):
        need(abs(x) <= MAX32, 'origin finite RN32 range')
        if direction:
            t = op('/', op('-', MAX32, abs(x)), abs(direction))
            if t < upper: upper, upper_at = t, ['finite_word', j]
    interval = {'lower': str(lower), 'upper': str(upper), 'lower_at': lower_at, 'upper_at': upper_at,
                'zero_obstructions': zero_obstructions, 'original_rows': 1977,
                'finite_word_bounds': 49, 'grid_denominator': GRID, 'epsilon': str(EPS),
                'u': str(U), 'lambda': str(LAMBDA)}
    if zero_obstructions or lower > upper:
        return {'naive': naive, 'robust_candidate_created': False,
                'reason': 'FROZEN_ROBUST_RAY_SUFFICIENT_INTERVAL_EMPTY', 'interval': interval}
    t = F(-((-lower.numerator * GRID) // lower.denominator), GRID)
    interval['selected_t'] = str(t)
    need(t >= lower and t >= 0, 'least inward grid point')
    if t > upper:
        return {'naive': naive, 'robust_candidate_created': False,
                'reason': 'NO_FIXED_GRID_POINT_IN_FROZEN_INTERVAL', 'interval': interval}
    ideal = [op('+', x, op('*', t, direction)) for x, direction in zip(beta, v)]
    for i, (row, bound) in enumerate(zip(rows, bounds)):
        z, d, e0, e1 = base[row['feature']]
        margin = op('-', row['sign'] * op('+', z, op('*', t, d)), bound)
        error = op('+', e0, op('*', t, e1))
        need(margin >= op('+', EPS, error), 'all robust inequalities before storage')
    robust, stored = body32(ideal, 'ROBUST')
    for x, direction, q, actual in zip(beta, v, ideal, stored):
        error = op('+', op('*', U, op('+', abs(x), op('*', t, abs(direction)))), LAMBDA)
        need(abs(actual-q) <= error, 'coordinate RN32 error bounded')
    need(robust['positive_margin_pass'], 'proven RN32 margin must pass stored exact rows')
    return {'naive': naive, 'robust': robust, 'robust_candidate_created': True,
            'interval': interval, 'all49_coordinate_rounding_bounds_verified': True,
            'no_new_producer_quality_or_path_distribution_claim': True}


try:
    result = main()
    result['completed'] = True
except Exception as error:
    result = {'completed': False, 'error_type': type(error).__name__,
              'error': str(error), 'traceback': traceback.format_exc()}
result.update(schema='wsp-b49-rn32-storage-one-ray-v1', ledger=dict(LEDGER),
              CPU_seconds_before_result=time.process_time()-CPU,
              wall_seconds_before_result=time.monotonic()-START)
reference = save('RESULT.json', result)
budget()
print(json.dumps({'completed': result['completed'], 'result': reference,
                  'CPU_seconds_through_fsync': time.process_time()-CPU,
                  'wall_seconds_through_fsync': time.monotonic()-START}, sort_keys=True), flush=True)
raise SystemExit(0 if result['completed'] else 2)
