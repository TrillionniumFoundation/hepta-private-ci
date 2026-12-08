"""Independent Decimal survival-subgenerator verification, no producer imports."""
import os
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
from decimal import Decimal as D, Context, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import resource
import struct
import sys
import time
import traceback

import numpy as np
from scipy.special import ndtr

LOW = Context(prec=120, rounding=ROUND_FLOOR)
HIGH = Context(prec=120, rounding=ROUND_CEILING)
ZERO, ONE = D(0), D(1)
WEIGHTS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def word(word_bytes):
    bits = int.from_bytes(word_bytes, 'little')
    sign, exponent, mantissa = bits >> 63, (bits >> 52) & 2047, bits & ((1 << 52)-1)
    assert exponent != 2047
    if exponent:
        mantissa += 1 << 52
        power = exponent-1023-52
    else:
        power = -1074
    value = F(mantissa*(1 << max(power, 0)), 1 << max(-power, 0))
    return -value if sign else value


def dinterval(value):
    return LOW.divide(D(value.numerator), D(value.denominator)), HIGH.divide(D(value.numerator), D(value.denominator))


def addition(a, b):
    return LOW.add(a[0], b[0]), HIGH.add(a[1], b[1])


def subtraction(a, b):
    return LOW.subtract(a[0], b[1]), HIGH.subtract(a[1], b[0])


def positive_product(a, b):
    assert a[0] >= 0 and b[0] >= 0
    return LOW.multiply(a[0], b[0]), HIGH.multiply(a[1], b[1])


def sum_values(values, ctx):
    out = ZERO
    for value in values:
        out = ctx.add(out, value)
    return out


def survival(vector):
    return sum_values(vector[0], LOW), sum_values(vector[1], HIGH)


def probability(a):
    lo, hi = max(ZERO, a[0]), min(ONE, a[1])
    assert lo <= hi
    return lo, hi


def exp_minus(x):
    if not x:
        return ONE, ONE
    z, reductions = x, 0
    while z > F(1, 16):
        z /= 2
        reductions += 1
    total = term = F(1)
    for k in range(1, 33):
        term = term*z/k
        total += term
    remainder = term*z/33/(1-z/34)
    out = (dinterval(1/(total+remainder))[0], dinterval(1/total)[1])
    for _ in range(reductions):
        out = positive_product(out, out)
    return out


def poisson(rate, duration):
    key = rate, duration
    if key in WEIGHTS:
        return WEIGHTS[key]
    x = rate*duration
    xi = dinterval(x)
    weight = exp_minus(x)
    all_weights = []
    for k in range(1024):
        all_weights.append(weight)
        weight = positive_product(weight, xi)
        weight = (LOW.divide(weight[0], D(k+1)), HIGH.divide(weight[1], D(k+1)))
        if x < k+2:
            denominator = dinterval(1-x/F(k+2))[0]
            assert denominator > 0
            tail = HIGH.divide(weight[1], denominator)
            if tail <= D('1e-65'):
                result = all_weights, tail
                WEIGHTS[key] = result
                return result
    raise AssertionError('independent Poisson ceiling')


def operator(full, kind):
    assert len(full) == 33
    if kind == 'no_upper':
        keep = list(range(32))
    elif kind == 'no_lower':
        keep = list(range(31))+[32]
    elif kind == 'none':
        keep = list(range(31))
    else:
        assert kind in ('endpoint', 'first')
        keep = list(range(33))
    q = [[full[i][j] if kind != 'first' or i < 31 else F(0) for j in keep] for i in keep]
    rate = 1
    while rate < max(-full[i][i] for i in range(33)):
        rate *= 2
    columns = [[] for _ in keep]
    for i, row in enumerate(q):
        total = F(0)
        for j, value in enumerate(row):
            value = value/rate + int(i == j)
            assert value >= 0
            total += value
            if value:
                lo, hi = dinterval(value)
                columns[j].append((i, lo, hi))
        assert 0 <= total <= 1
    return keep, columns, rate


def multiply_vector(vector, columns):
    lower, upper = [], []
    for column in columns:
        lower.append(sum_values((LOW.multiply(vector[0][i], lo) for i, lo, _ in column), LOW))
        upper.append(sum_values((HIGH.multiply(vector[1][i], hi) for i, _, hi in column), HIGH))
    return lower, upper


def evolve(vector, columns, rate, duration, deadline):
    weights, tail = poisson(rate, duration)
    result = ([ZERO]*len(vector[0]), [ZERO]*len(vector[0]))
    current = ([*vector[0]], [*vector[1]])
    for k, (lo, hi) in enumerate(weights):
        if k % 32 == 0:
            assert time.monotonic() < deadline
        for j in range(len(current[0])):
            result[0][j] = LOW.add(result[0][j], LOW.multiply(lo, current[0][j]))
            result[1][j] = HIGH.add(result[1][j], HIGH.multiply(hi, current[1][j]))
        if k+1 != len(weights):
            current = multiply_vector(current, columns)
    return result[0], [HIGH.add(x, tail) for x in result[1]]


def reference_generators(p):
    # Independently reassemble the frozen physical-word formula; no source import.
    n = 31
    b, sigma = p['boundary'], p['diffusion']
    coordinates = np.r_[np.linspace(-1., 1., n+2)[1:-1], -1., 1.]
    dx = 2*b/(n+1)
    result = {}
    for drive in (-1, 0, 1):
        mu = p['drift_bias']+p['gain']*drive
        right = sigma**2/(2*dx**2)+mu/(2*dx)
        left = sigma**2/(2*dx**2)-mu/(2*dx)
        q = np.zeros((33, 33), dtype='<f8')
        for i in range(n):
            q[i, i+1 if i+1 < n else 32] = right
            q[i, i-1 if i else 31] = left
            q[i, i] = -right-left
        x = b*coordinates[:n]
        edges = np.r_[-b, (x[:-1]+x[1:])/2, b]
        for index, key in ((31, 'reset_minus'), (32, 'reset_plus')):
            cdf = ndtr((edges-p[key])/p['reset_sd'])
            bins = np.diff(cdf)/(cdf[-1]-cdf[0])
            q[index, :n] = p['recovery_rate']*bins
            q[index, index] = -p['recovery_rate']
        result[str(drive)] = q.tobytes().hex()
    return result


def main():
    root = Path(sys.argv[1]).resolve()
    plan_bytes = (root/'PLAN.json').read_bytes()
    assert sha(plan_bytes) == sys.argv[2]
    plan = json.loads(plan_bytes)
    for name, pin in plan['sources'].items():
        assert sha((root/name).read_bytes()) == pin['sha256']
    inputs = {}
    for name, pin in plan['inputs'].items():
        raw = Path(pin['path']).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], name
        inputs[name] = raw
    output = root/'output'
    output.mkdir()
    start, cpu = time.monotonic(), time.process_time()
    deadline = start+135
    checks = []
    report = {'schema': 'hepta.event-contract-independent-decimal-readback.v1', 'status': 'running',
              'plan_sha256': sha(plan_bytes), 'producer_imported': False, 'original_law_imported': False,
              'policy_forwards': 0, 'new_draws': 0, 'optimizer_calls': 0, 'precision_digits': 120}
    def check(name, condition, value=None):
        checks.append({'name': name, 'passed': bool(condition), 'value': value})
    def enclosed(name, pair, old):
        exact = tuple(F(x) for x in pair)
        check(name, F(old['lower']) <= exact[0] <= exact[1] <= F(old['upper']),
              {'lower': str(pair[0]), 'upper': str(pair[1])})
    try:
        model, reference = json.loads(inputs['trained_model']), json.loads(inputs['reference'])
        primary = json.loads(inputs['primary_result'])
        asset = json.loads(inputs['generator_words'])
        assert primary['status'] == 'PASS' and primary['generator_words_sha256'] == sha(inputs['generator_words'])
        assert primary['plan_sha256'] == sha(inputs['primary_plan'])
        rebuilt_reference = reference_generators(reference['environment_law']['physical'])
        check('reference_generator_rebuilt_bitwise', rebuilt_reference == asset['f64_le_hex']['reference'])
        assert rebuilt_reference == asset['f64_le_hex']['reference'], 'reference word reconstruction'
        for drive, q in model['core']['generators'].items():
            raw = b''.join(struct.pack('<d', v) for row in q for v in row)
            check('learned_generator_word_identity_'+drive, raw.hex() == asset['f64_le_hex']['learned'][drive])
        operators = {}
        kinds = ('no_upper', 'no_lower', 'none', 'endpoint', 'first')
        for law, generators in asset['f64_le_hex'].items():
            for drive, encoded in generators.items():
                raw = bytes.fromhex(encoded)
                assert len(raw) == 33*33*8
                flat = [word(raw[i:i+8]) for i in range(0, len(raw), 8)]
                q = [flat[i*33:(i+1)*33] for i in range(33)]
                defects = [sum(row) for row in q]
                check('exact_row_defect_'+law+drive, [str(x) for x in defects] == primary['literal_row_residuals'][law][drive]['rows'])
                for i in range(33):
                    assert all(q[i][j] >= 0 for j in range(33) if i != j)
                    q[i][i] = -sum(q[i][j] for j in range(33) if i != j)
                    assert sum(q[i]) == 0
                for kind in kinds:
                    operators[law, int(drive), kind] = operator(q, kind)
        cases = []
        coordinates = [word(struct.pack('<d', x)) for x in model['coordinates']]
        for oldcase in primary['cases']:
            law, schedule = oldcase['law'], oldcase['schedule']
            public = json.loads(inputs[schedule])
            distance = word(struct.pack('<d', public['prior_distance']))
            initial_indices = [min(range(31), key=lambda i: abs(coordinates[i]-sign*distance)) for sign in (-1, 1)]
            check(law+schedule+'_initial_indices', initial_indices == oldcase['initial_active_indices'])
            vectors = {}
            for kind in kinds:
                keep = operators[law, 0, kind][0]
                row = [LOW.divide(D(sum(i == j for j in initial_indices)), D(2)) for i in keep]
                vectors[kind] = row[:], row[:]
            snapshots = []
            for tick in range(7):
                if tick:
                    drive = int(public['drive'][tick-1])
                    duration = word(struct.pack('<d', public['duration'][tick-1]))
                    for kind in kinds:
                        _, columns, rate = operators[law, drive, kind]
                        vectors[kind] = evolve(vectors[kind], columns, rate, duration, deadline)
                no_u = probability(survival(vectors['no_upper']))
                no_l = probability(survival(vectors['no_lower']))
                none = probability(survival(vectors['none']))
                upper_only = probability(subtraction(no_l, none))
                lower_only = probability(subtraction(no_u, none))
                both = probability(addition(subtraction(subtraction((ONE, ONE), no_u), no_l), none))
                upper = probability(subtraction((ONE, ONE), no_u))
                lower = probability(subtraction((ONE, ONE), no_l))
                excess = subtraction(addition(upper, lower), (ONE, ONE))
                if excess[0] <= 0 <= excess[1]:
                    minimum = ZERO
                else:
                    minimum = min(excess[0].copy_abs(), excess[1].copy_abs())
                maximum = max(excess[0].copy_abs(), excess[1].copy_abs())
                best_error = (LOW.divide(minimum, D(2)), HIGH.divide(maximum, D(2)))
                positive = [i for i, x in enumerate(coordinates) if x > 0]
                endpoint = probability((sum_values((vectors['endpoint'][0][i] for i in positive), LOW),
                                        sum_values((vectors['endpoint'][1][i] for i in positive), HIGH)))
                first_upper = probability((vectors['first'][0][32], vectors['first'][1][32]))
                first_lower = probability((vectors['first'][0][31], vectors['first'][1][31]))
                first_none = probability((sum_values(vectors['first'][0][:31], LOW), sum_values(vectors['first'][1][:31], HIGH)))
                values = {'neither': none, 'upper_only': upper_only, 'lower_only': lower_only, 'both': both,
                          'ever_upper': upper, 'ever_lower': lower, 'ever_sum_minus_one': excess,
                          'best_complementary_max_probability_error': best_error,
                          'first_upper': first_upper, 'first_lower': first_lower,
                          'first_no_hit': first_none, 'endpoint_positive': endpoint}
                old = oldcase['prefixes'][tick]
                assert old['tick'] == tick
                for name, pair in values.items():
                    enclosed(law+'_'+schedule+'_'+str(tick)+'_'+name, pair, old[name])
                snapshots.append({'tick': tick, 'intervals': {k: {'lower': str(v[0]), 'upper': str(v[1])} for k, v in values.items()}})
            cases.append({'law': law, 'schedule': schedule, 'prefixes': snapshots})
            print(json.dumps({'completed': law+'/'+schedule, 'wall_seconds': time.monotonic()-start}), flush=True)
        report.update(status='PASS' if all(x['passed'] for x in checks) else 'AUDIT_FAILURE', checks=checks,
                      assertions=len(checks), passed=sum(x['passed'] for x in checks), cases=cases,
                      python=platform.python_version(), decimal_arithmetic='CPython decimal; explicit directed contexts',
                      poisson_tail_limit='1e-65', maximum_poisson_terms=max(len(v[0]) for v in WEIGHTS.values()))
    except BaseException as error:
        report.update(status='execution_failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        report['inputs_unchanged'] = all(Path(plan['inputs'][name]['path']).read_bytes() == raw for name, raw in inputs.items())
        report['wall_seconds'] = time.monotonic()-start
        report['cpu_seconds'] = time.process_time()-cpu
        report['maxrss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        encoded = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
        assert len(encoded) < 1024*1024
        (output/'RESULT.json').write_bytes(encoded)
        print(json.dumps({'status': report['status'], 'assertions': report.get('assertions'), 'passed': report.get('passed'),
                          'wall_seconds': report['wall_seconds'], 'result_sha256': sha(encoded)}, sort_keys=True))
    if report['status'] != 'PASS':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
