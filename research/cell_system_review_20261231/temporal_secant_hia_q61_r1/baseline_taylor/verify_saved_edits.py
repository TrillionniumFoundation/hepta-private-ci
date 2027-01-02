"""Check finite tau edits using already executed version-4 Q61 reply bytes."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import time
import traceback

F, H, MAX_TAU = 1 << 37, 1 << 27, 86_400_000_000
LEDGER_SHA = '69bbf8ef4cff5df36b1f85d2790cce1048f51f64146953beb1de4ac367fb983f'
RESULT_SHA = '1b3e7f9b186098a2a160d63637d5866bab8898d90e783341204c41a019f809f5'
IMAGE_SHA = 'a6be9c260c9c8613faea3a48d98b2d6ace55418286d50b8b0011b12f7f66b1ae'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def rational(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}

def trunc(value):
    q = abs(value.numerator) // value.denominator
    return -q if value < 0 else q

def history_cases():
    return {
        'zero': [0] * 24,
        'constant_positive': [H] * 24,
        'alternating': [H if i % 2 == 0 else -H for i in range(24)],
        'impulse': [H if i == 4 else 0 for i in range(24)],
        'staircase': [-H + (2 * H * i) // 23 for i in range(24)],
        'sub_q24': [0, 1, 0, -1] * 6,
        'irregular': [((i * 104729 + 13) ** 3 % (2 * H + 1)) - H for i in range(24)],
    }

def read_ledger(raw):
    position, rows = 0, []
    while position < len(raw):
        require(len(raw) - position >= 32, 'Truncated original call header')
        request_len, capacity, returned, wall, cpu = struct.unpack_from('<IIQQQ', raw, position)
        position += 32
        require(request_len <= 81 and capacity <= 175, 'Unexpected frozen call shape')
        end = position + request_len + capacity
        require(end <= len(raw), 'Truncated original call body')
        request = raw[position:position + request_len]
        output = raw[position + request_len:end]
        rows.append((request, output, returned))
        position = end
    require(len(rows) == 4697, 'Wrong original physical call count')
    return rows

def frozen_histories(rows):
    offset, data = 30 + 2940 + 1024, {}
    steps = [1, 2, 7, 65537, 4294967313]
    for name, drives in history_cases().items():
        for tau in [1, 7, 65537, MAX_TAU]:
            state = response = 0
            bound = credit = Fraction(0)
            prefix = hashlib.sha256(b'hepta.research.logtau.saved-prefix.v1\0')
            events = []
            for i, drive in enumerate(drives):
                request, output, returned = rows[offset]
                offset += 1
                require(returned == 152 and len(request) == 80, 'Frozen history call was not successful')
                version, previous, actual_tau, dt, slo, shi, d, prediction, glo, ghi = struct.unpack('<10Q', request)
                actual_old = int.from_bytes(request[32:48], 'little', signed=True)
                actual_g = int.from_bytes(request[64:80], 'little', signed=True)
                actual_d = int.from_bytes(request[48:56], 'little', signed=True)
                expected_dt = 0 if i == 0 else steps[(i - 1) % len(steps)]
                require((version, previous, actual_tau, dt, actual_old, actual_g, actual_d, prediction)
                        == (4, int(i > 0), tau, expected_dt, state, response, drive, 0),
                        'Original version/tau/history predecessor binding differs')
                require(output[:80] == request, 'Original full request echo differs')
                new_state = int.from_bytes(output[80:96], 'little', signed=True)
                new_response = int.from_bytes(output[96:112], 'little', signed=True)
                expected_state = drive * F if i == 0 else trunc(Fraction(tau * state + dt * drive * F, tau + dt))
                expected_h = expected_state if i == 0 else trunc(Fraction(tau * (state + response) + dt * expected_state, tau + dt))
                require((new_state, new_response) == (expected_state, expected_h - expected_state),
                        'Saved original pair differs from full weighted integers')
                q = int.from_bytes(output[112:120], 'little', signed=True)
                require(q == trunc(Fraction(new_state, F)), 'Original Q24 projection differs')
                if i:
                    a = Fraction(tau, tau + dt)
                    credit = a * credit + a * (1 - a) * bound + (a + 1) / F
                    bound = a * bound + Fraction(1, F)
                prefix.update(request)
                prefix.update(output[:152])
                events.append({'state': new_state, 'response': new_response, 'q': q,
                               'bound': bound, 'credit': credit, 'prefix_sha256': prefix.hexdigest(), 'dt': dt})
                state, response = new_state, new_response
            data[(name, tau)] = events
    require(offset == 4666, 'Frozen history slice changed')
    return data

def compare(data):
    rows, counts = [], Counter()
    for name, drives in history_cases().items():
        for tau in [1, 7, 65537, MAX_TAU]:
            for candidate in [1, 7, 65537, MAX_TAU]:
                if candidate == tau:
                    continue
                lower, upper = min(tau, candidate), max(tau, candidate)
                delta = candidate - tau
                t = curvature = Fraction(0)
                previous_min = previous_max = drives[0]
                max_ratio = Fraction(0)
                max_radius = Fraction(0)
                final = None
                for i, drive in enumerate(drives):
                    old, new = data[(name, tau)][i], data[(name, candidate)][i]
                    if i:
                        h = old['dt']
                        a = Fraction(upper, upper + h)
                        d = Fraction(h, (lower + h) ** 2)
                        e = Fraction(2 * h, (lower + h) ** 3)
                        spread = max(abs(previous_min - drive), abs(previous_max - drive))
                        curvature = a * curvature + 2 * d * t + e * spread
                        t = a * t + d * spread
                    previous_min, previous_max = min(previous_min, drive), max(previous_max, drive)
                    hint = Fraction(old['response'] * delta, F * tau)
                    derivative_error = old['credit'] * abs(delta) / tau
                    radius = (old['bound'] + new['bound'] + 2 + derivative_error
                              + curvature * delta * delta / 2) if i else Fraction(0)
                    observed = new['q'] - old['q']
                    discrepancy = abs(observed - hint)
                    require(discrepancy <= radius, 'Finite Q24 edit exceeded proven radius')
                    q61_change = Fraction(new['state'] - old['state'], F)
                    q61_radius = radius - 2 if i else Fraction(0)
                    require(abs(q61_change - hint) <= q61_radius, 'Finite Q61 edit exceeded proven radius')
                    if radius:
                        max_ratio = max(max_ratio, discrepancy / radius)
                    max_radius = max(max_radius, radius)
                    counts['bounded_prefix_comparisons'] += 1
                    counts['q24_unchanged' if observed == 0 else 'q24_changed'] += 1
                    if hint - radius > 0:
                        require(observed > 0, 'Positive resolved interval was wrong')
                        counts['resolved_positive_change'] += 1
                    elif hint + radius < 0:
                        require(observed < 0, 'Negative resolved interval was wrong')
                        counts['resolved_negative_change'] += 1
                    else:
                        counts['direction_unresolved'] += 1
                    if hint != 0 and observed == 0:
                        counts['nonzero_hint_but_quantized_plateau'] += 1
                    final = {'prefix': i + 1, 'original_prefix_sha256': old['prefix_sha256'],
                             'candidate_prefix_sha256': new['prefix_sha256'], 'hint_q24_words': rational(hint),
                             'actual_q24_change': observed, 'radius_q24_words': rational(radius),
                             'response_error_contribution': rational(derivative_error),
                             'tau_second_derivative_bound': rational(curvature)}
                rows.append({'history': name, 'tau': tau, 'candidate_tau': candidate,
                             'events': len(drives), 'max_discrepancy_to_bound_ratio': rational(max_ratio),
                             'max_radius_q24_words': rational(max_radius), 'final': final})
    require(counts['bounded_prefix_comparisons'] == 2016 and len(rows) == 84, 'Frozen edit scope changed')
    return rows, dict(sorted(counts.items()))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--original-execution', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--execution-id', required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    before = time.perf_counter_ns()
    result = {'schema': 'hepta.research.logtau-saved-finite-edits.v1', 'status': 'running',
              'execution_id': args.execution_id, 'new_native_calls': 0, 'new_model_calls': 0,
              'new_independent_task_samples': 0, 'production_adoptions': 0,
              'original_execution_id': 'cell-rsi-d053-logtau-q61-r1-local-002',
              'scope': 'postprocess original frozen synthetic native replies'}
    try:
        raw = (args.original_execution / 'native/NATIVE_CALLS.bin').read_bytes()
        original_result = (args.original_execution / 'native/RESULT_NATIVE.json').read_bytes()
        require(sha(raw) == LEDGER_SHA and sha(original_result) == RESULT_SHA, 'Original evidence changed')
        original = json.loads(original_result)
        require(original['status'] == 'passed' and original['image_sha256'] == IMAGE_SHA,
                'Original numerical execution binding differs')
        rows, checks = compare(frozen_histories(read_ledger(raw)))
        result.update(status='passed', comparisons=rows, checks=checks,
                      original_ledger_sha256=LEDGER_SHA, original_result_sha256=RESULT_SHA,
                      original_image_sha256=IMAGE_SHA)
    except Exception as error:
        result.update(status='failed', exception=repr(error), traceback=traceback.format_exc())
    result.update(elapsed_ns=time.perf_counter_ns() - before, driver_sha256=sha(Path(__file__).read_bytes()))
    (args.output / 'RESULT_SAVED_EDITS_R1.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({key:result.get(key) for key in ('status','elapsed_ns','checks','exception')}))
    raise SystemExit(0 if result['status']=='passed' else 1)

if __name__ == '__main__':
    main()
