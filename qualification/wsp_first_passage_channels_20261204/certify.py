"""Finite event contracts; exact outward vector uniformization, no policy fit."""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_key] = '1'
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.linalg import expm

BITS = 512
S = 1 << BITS
TAIL = 1 << (BITS - 100)
POISSON = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ceildiv(a, b):
    assert a >= 0 and b > 0
    return (a+b-1)//b


def quantize(x):
    assert x >= 0
    return x.numerator*S//x.denominator, ceildiv(x.numerator*S, x.denominator)


def mul(a, b):
    return a[0]*b[0]//S, ceildiv(a[1]*b[1], S)


def exp_negative(x):
    assert 0 <= x <= 256
    if x == 0:
        return S, S
    z = x
    reductions = 0
    while z > F(1, 2):
        z /= 2
        reductions += 1
    total = term = F(1)
    for k in range(1, 161):
        term *= z/k
        total += term
    first_omitted = term*z/161
    remainder = first_omitted/(1-z/162)
    result = (quantize(1/(total+remainder))[0], quantize(1/total)[1])
    for _ in range(reductions):
        result = mul(result, result)
    return result


def poisson(rate, dt):
    key = (rate, dt)
    if key in POISSON:
        return POISSON[key]
    x = rate*dt
    weight = exp_negative(x)
    weights = []
    for k in range(1024):
        weights.append(weight)
        a, b = x.numerator, x.denominator
        weight = (weight[0]*a//(b*(k+1)), ceildiv(weight[1]*a, b*(k+1)))
        if b*(k+2) > a:
            tail = ceildiv(weight[1]*b*(k+2), b*(k+2)-a)
            if tail <= TAIL:
                result = (weights, tail)
                POISSON[key] = result
                return result
    raise AssertionError('predeclared Poisson term ceiling')


def corrected(raw):
    n = len(raw)
    q = [[F(float(v)) for v in row] for row in raw]
    assert all(len(row) == n for row in q)
    assert all(q[i][j] >= 0 for i in range(n) for j in range(n) if i != j)
    defects = [sum(row) for row in q]
    for i in range(n):
        q[i][i] = -sum(q[i][j] for j in range(n) if i != j)
        assert sum(q[i]) == 0
    return q, defects


def rate_for(q):
    rate = 1
    while rate < max(-q[i][i] for i in range(len(q))):
        rate *= 2
    return rate


def lift(q, kind):
    n = len(q)
    assert n == 33
    if kind == 'flags':
        out = [[F(0) for _ in range(132)] for _ in range(132)]
        for flag in range(4):
            for i in range(n):
                row = flag*n+i
                out[row][row] = q[i][i]
                for j, value in enumerate(q[i]):
                    if i == j or value == 0:
                        continue
                    mark = 1 if i < 31 and j == 32 else 2 if i < 31 and j == 31 else 0
                    out[row][(flag | mark)*n+j] += value
        return out
    out = [row[:] for row in q]
    if kind == 'first':
        out[31] = [F(0)]*n
        out[32] = [F(0)]*n
    elif kind in ('no_upper', 'no_lower', 'none'):
        for i in range(31):
            if kind in ('no_upper', 'none'):
                out[i][32] = F(0)
            if kind in ('no_lower', 'none'):
                out[i][31] = F(0)
    else:
        assert kind == 'endpoint'
    return out


def kernel(q, rate):
    n = len(q)
    columns = [[] for _ in range(n)]
    for i in range(n):
        total = F(0)
        for j in range(n):
            value = q[i][j]/rate+(1 if i == j else 0)
            assert value >= 0
            total += value
            if value:
                lower, upper = quantize(value)
                columns[j].append((i, lower, upper))
        assert 0 <= total <= 1
    return columns


def step(lower, upper, columns):
    lo = []
    hi = []
    for column in columns:
        lo.append(sum(lower[i]*p for i, p, _ in column)//S)
        hi.append(ceildiv(sum(upper[i]*p for i, _, p in column), S))
    return lo, hi


def advance(vector, columns, rate, dt, deadline):
    weights, tail = poisson(rate, dt)
    lower, upper = [list(x) for x in vector]
    n = len(lower)
    result_lo = [0]*n
    result_hi = [0]*n
    for k, (wl, wh) in enumerate(weights):
        if k % 32 == 0:
            assert time.monotonic() < deadline, 'scientific wall deadline'
        for j in range(n):
            result_lo[j] += wl*lower[j]//S
            result_hi[j] += ceildiv(wh*upper[j], S)
        if k+1 != len(weights):
            lower, upper = step(lower, upper, columns)
    # Every true input has mass <=1 and every embedded kernel is sub-stochastic.
    result_hi = [x+tail for x in result_hi]
    return result_lo, result_hi


def interval(vector, indices):
    return F(sum(vector[0][i] for i in indices), S), F(sum(vector[1][i] for i in indices), S)


def add(a, b):
    return a[0]+b[0], a[1]+b[1]


def sub(a, b):
    return a[0]-b[1], a[1]-b[0]


def negate(a):
    return -a[1], -a[0]


def intersect(a, b):
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    assert lo <= hi
    return lo, hi


def probability(a):
    return intersect(a, (F(0), F(1)))


def record(a):
    return {'lower': str(a[0]), 'upper': str(a[1]),
            'lower_display': float(a[0]), 'upper_display': float(a[1])}


def maximum_error(a):
    if a[0] <= 0 <= a[1]:
        lo = F(0)
    else:
        lo = min(abs(a[0]), abs(a[1]))
    return lo/2, max(abs(a[0]), abs(a[1]))/2


def controls():
    checks = []
    assert exp_negative(F(0)) == (S, S)
    checks.append('zero_exponential_exact')
    q, defect = corrected([[0., 0.], [0., 0.]])
    vec = ([S, 0], [S, 0])
    a = advance(vec, kernel(q, 1), 1, F(1, 4), time.monotonic()+10)
    assert a[0][0] <= S <= a[1][0] and a[0][1] == 0 <= a[1][1]
    checks.append('zero_generator_identity')
    q, defect = corrected([[-2., 2.], [0., 0.]])
    a = advance(vec, kernel(q, 2), 2, F(1, 4), time.monotonic()+10)
    e = exp_negative(F(1, 2))
    assert a[0][0] <= e[1] and a[1][0] >= e[0]
    assert a[0][1] <= S-e[0] and a[1][1] >= S-e[1]
    checks.append('irreversible_two_state_closed_form_intersection')
    try:
        corrected([[1., -1.], [0., 0.]])
    except AssertionError:
        checks.append('negative_offdiagonal_refused')
    else:
        raise AssertionError('negative rate accepted')
    q, defect = corrected([[-1.1, 1.], [0., 0.]])
    assert defect[0] == F(-1.1)+1 and q[0][0] == -1
    checks.append('nonconservative_literal_diagonal_repaired_exactly')
    return checks


def main():
    root = Path(sys.argv[1]).resolve()
    raw_plan = (root/'PLAN.json').read_bytes()
    assert sha(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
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
    report = {'schema': 'hepta.fit53.event-contract-certificate.v1', 'status': 'running',
              'plan_sha256': sha(raw_plan), 'source_sha256': sha(Path(__file__).read_bytes()),
              'object': 'exact dyadic offdiagonals with row-conservative diagonal; finite CTMC',
              'policy_forwards': 0, 'optimizer_calls': 0, 'gradient_steps': 0,
              'new_schedules': 0, 'parameter_edits': 0, 'production_admission': False,
              'current_endpoint_decoder_declared_incorrect': False,
              'machine_exponential_or_policy_roundoff_certificate': False}
    checks = []
    def check(name, ok, value=None):
        checks.append({'name': name, 'passed': bool(ok), 'value': value})
    try:
        control = controls()
        (output/'CONTROLS.json').write_text(json.dumps({'status': 'PASS', 'checks': control}, sort_keys=True, indent=2)+'\n')
        model, reference = json.loads(inputs['trained_model']), json.loads(inputs['reference'])
        assert model['head_dimensions'] == [85, 48, 4]
        assert model['target'] == 'sign(X_deadline6)>0, including early submit; learned belief is not privileged posterior'
        spec = importlib.util.spec_from_file_location('pinned_reference_constructor_only', plan['inputs']['law_source']['path'])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        law = module.IndependentLaw(reference['environment_law']['raw'], n_grid=31)
        raw_generators = {
            'learned': {d: model['core']['generators'][str(d)] for d in (-1, 0, 1)},
            'reference': {d: law.generator(d).tolist() for d in (-1, 0, 1)}}
        generator_asset = {'interpretation': report['object'],
                           'f64_le_hex': {name: {str(d): np.asarray(q, '<f8').tobytes().hex() for d, q in qs.items()} for name, qs in raw_generators.items()}}
        generator_bytes = (json.dumps(generator_asset, sort_keys=True, separators=(',', ':'))+'\n').encode()
        (output/'GENERATOR_WORDS.json').write_bytes(generator_bytes)
        report['generator_words_sha256'] = sha(generator_bytes)
        qs, defects, rates = {}, {}, {}
        for name, generators in raw_generators.items():
            qs[name], defects[name], rates[name] = {}, {}, {}
            for d, raw in generators.items():
                q, r = corrected(raw)
                assert len(q) == 33
                assert all(q[i][j] == 0 for i in (31, 32) for j in (31, 32) if i != j)
                qs[name][d], defects[name][d], rates[name][d] = q, r, rate_for(q)
                check(name+'_row_conservative_'+str(d), all(sum(row) == 0 for row in q))
        kinds = ('flags', 'endpoint', 'no_upper', 'no_lower', 'none', 'first')
        kernels = {(name, d, kind): kernel(lift(q, kind), rates[name][d])
                   for name, generators in qs.items() for d, q in generators.items() for kind in kinds}
        diagnostic_matrices = {}
        cases = []
        for law_name in ('learned', 'reference'):
            for world_name in ('old_iid0', 'old_ood0'):
                public = json.loads(inputs[world_name])
                assert public['deadline'] == public['target_tick'] == 6
                assert len(public['drive']) == len(public['duration']) == 6
                distance = F(float(public['prior_distance']))
                coords = [F(float(x)) for x in model['coordinates']]
                active = coords[:31]
                indices = [min(range(31), key=lambda i: abs(active[i]-sign*distance)) for sign in (-1, 1)]
                initial = [0]*33
                for i in indices:
                    initial[i] += S//2
                vectors = {kind: (initial[:] + ([0]*99 if kind == 'flags' else []),
                                  initial[:] + ([0]*99 if kind == 'flags' else [])) for kind in kinds}
                numerical = {kind: np.array(vectors[kind][0], dtype=np.float64)/float(S) for kind in kinds}
                prefixes = []
                elapsed, row_drift = F(0), F(0)
                for tick in range(7):
                    if tick:
                        d, dt = int(public['drive'][tick-1]), F(float(public['duration'][tick-1]))
                        assert dt > 0
                        elapsed += dt
                        row_drift += dt*max(map(abs, defects[law_name][d]))
                        for kind in kinds:
                            vectors[kind] = advance(vectors[kind], kernels[law_name, d, kind], rates[law_name][d], dt, deadline)
                            key = (law_name, d, dt, kind)
                            if key not in diagnostic_matrices:
                                matrix = np.array([[float(v) for v in row] for row in lift(qs[law_name][d], kind)])
                                diagnostic_matrices[key] = expm(float(dt)*matrix)
                            numerical[kind] = numerical[kind] @ diagnostic_matrices[key]
                    cells = [probability(interval(vectors['flags'], range(flag*33, (flag+1)*33))) for flag in range(4)]
                    total = (sum(x[0] for x in cells), sum(x[1] for x in cells))
                    check(f'{law_name}_{world_name}_{tick}_flag_mass', total[0] <= 1 <= total[1])
                    no_upper = probability(interval(vectors['no_upper'], range(33)))
                    no_lower = probability(interval(vectors['no_lower'], range(33)))
                    none = probability(interval(vectors['none'], range(33)))
                    both_killed = add(sub(sub((F(1), F(1)), no_upper), no_lower), none)
                    intersect(cells[3], both_killed)
                    intersect(cells[0], none)
                    intersect(add(cells[0], cells[2]), no_upper)
                    intersect(add(cells[0], cells[1]), no_lower)
                    upper = probability(add(cells[1], cells[3]))
                    lower = probability(add(cells[2], cells[3]))
                    excess = intersect(sub(add(upper, lower), (F(1), F(1))), sub(cells[3], cells[0]))
                    f_lower = probability(interval(vectors['first'], [31]))
                    f_upper = probability(interval(vectors['first'], [32]))
                    f_none = probability(interval(vectors['first'], range(31)))
                    intersect(f_none, none)
                    check(f'{law_name}_{world_name}_{tick}_first_partition',
                          f_none[0]+f_upper[0]+f_lower[0] <= 1 <= f_none[1]+f_upper[1]+f_lower[1])
                    check(f'{law_name}_{world_name}_{tick}_ever_contains_first', upper[1] >= f_upper[0] and lower[1] >= f_lower[0])
                    endpoint = probability(interval(vectors['endpoint'], [i for i, x in enumerate(coords) if x > 0]))
                    endpoint_mass = interval(vectors['endpoint'], range(33))
                    check(f'{law_name}_{world_name}_{tick}_endpoint_mass', endpoint_mass[0] <= 1 <= endpoint_mass[1])
                    error = 0.
                    widths = []
                    for kind in kinds:
                        for lo, hi, point in zip(vectors[kind][0], vectors[kind][1], numerical[kind], strict=True):
                            lower_f, upper_f = float(F(lo, S)), float(F(hi, S))
                            error = max(error, lower_f-point, point-upper_f)
                            widths.append(F(hi-lo, S))
                    check(f'{law_name}_{world_name}_{tick}_scipy_diagnostic', error <= 2e-10, error)
                    assert 0 <= row_drift < 1
                    prefix = {'tick': tick, 'elapsed_time': str(elapsed),
                              'neither': record(cells[0]), 'upper_only': record(cells[1]),
                              'lower_only': record(cells[2]), 'both': record(cells[3]),
                              'ever_upper': record(upper), 'ever_lower': record(lower),
                              'ever_sum_minus_one': record(excess),
                              'best_complementary_max_probability_error': record(maximum_error(excess)),
                              'first_upper': record(f_upper), 'first_lower': record(f_lower),
                              'first_no_hit': record(f_none), 'endpoint_positive': record(endpoint),
                              'literal_generator_semigroup_row_l1_difference_upper': str(row_drift/(1-row_drift)),
                              'maximum_component_interval_width': str(max(widths)),
                              'scipy_maximum_distance_outside_exact_band': error,
                              'complementary_marginals_refuted': excess[1] < 0 or excess[0] > 0}
                    prefixes.append(prefix)
                cases.append({'law': law_name, 'schedule': world_name, 'world_id': public['id'],
                              'initial_active_indices': indices, 'prefixes': prefixes})
                print(json.dumps({'completed': law_name+'/'+world_name, 'wall_seconds': time.monotonic()-start,
                                  'terminal_excess': prefixes[-1]['ever_sum_minus_one'],
                                  'terminal_best_error': prefixes[-1]['best_complementary_max_probability_error']}, sort_keys=True), flush=True)
        report.update(status='PASS' if all(x['passed'] for x in checks) else 'DIAGNOSTIC_FAILURE',
                      cases=cases, checks=checks, assertions=len(checks), passed=sum(x['passed'] for x in checks),
                      fractional_bits=BITS, poisson_tail_per_component_per_interval=str(F(TAIL, S)),
                      poisson_terms=[{'rate': rate, 'duration': str(dt), 'terms': len(v[0]), 'tail': str(F(v[1], S))}
                                     for (rate, dt), v in sorted(POISSON.items())],
                      literal_row_residuals={name: {str(d): {'rows': [str(x) for x in rs],
                          'max_absolute': str(max(map(abs, rs)))} for d, rs in ds.items()} for name, ds in defects.items()},
                      python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)
    except BaseException as error:
        report.update(status='execution_failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        report['inputs_unchanged'] = all(Path(plan['inputs'][name]['path']).read_bytes() == raw for name, raw in inputs.items())
        report['wall_seconds'] = time.monotonic()-start
        report['cpu_seconds'] = time.process_time()-cpu
        report['maxrss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
        assert len(result) < 1024*1024
        (output/'RESULT.json').write_bytes(result)
        print(json.dumps({'status': report['status'], 'result_sha256': sha(result), 'bytes': len(result),
                          'wall_seconds': report['wall_seconds'], 'cpu_seconds': report['cpu_seconds']}, sort_keys=True))
    if report['status'] != 'PASS':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
