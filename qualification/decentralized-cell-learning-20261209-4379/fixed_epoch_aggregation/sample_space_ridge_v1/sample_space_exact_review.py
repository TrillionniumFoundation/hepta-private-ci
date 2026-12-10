"""Bounded independent sample-space review; only the four protocol-pinned cases."""

from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import sys


HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / 'ordered_rankone_analysis'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fraction_text(v):
    return {'numerator_hex': format(v.numerator, 'x'),
            'denominator_hex': format(v.denominator, 'x'), 'approximation': float(v)}


def unhex(d):
    return F(int(d['numerator_hex'], 16), int(d['denominator_hex'], 16))


def decode(bits):
    if len(bits) != 16 or any(c not in '0123456789abcdef' for c in bits):
        raise ValueError('expected binary64 hex')
    value = struct.unpack('>d', bytes.fromhex(bits))[0]
    if not math.isfinite(value):
        raise ValueError('nonfinite input')
    return F(value)


def dot(x, y):
    return sum((a * b for a, b in zip(x, y, strict=True)), F(0))


def transpose(x):
    return [list(row) for row in zip(*x, strict=True)]


def matmul(x, y):
    columns = transpose(y)
    return [[dot(row, col) for col in columns] for row in x]


def subtract(x, y):
    return [a - b for a, b in zip(x, y, strict=True)]


def squared_norm(x):
    return sum((dot(row, row) for row in x), F(0))


def factor_and_solve(a, rhs):
    """One exact LDL^T factorization and all output columns, without square roots."""
    n = len(a)
    l = [[F(i == j) for j in range(n)] for i in range(n)]
    diagonal = []
    for i in range(n):
        for j in range(i):
            current = a[i][j] - sum(l[i][h] * diagonal[h] * l[j][h] for h in range(j))
            l[i][j] = current / diagonal[j]
        pivot = a[i][i] - sum(l[i][h] ** 2 * diagonal[h] for h in range(i))
        if pivot <= 0:
            raise ArithmeticError('nonpositive exact LDL pivot')
        diagonal.append(pivot)
    solution = []
    for target in transpose(rhs):
        z = []
        for i in range(n):
            z.append(target[i] - dot(l[i][:i], z))
        v = [z[i] / diagonal[i] for i in range(n)]
        for i in reversed(range(n)):
            v[i] -= sum(l[j][i] * v[j] for j in range(i + 1, n))
        solution.append(v)
    alpha = transpose(solution)
    if matmul(a, alpha) != rhs:
        raise ArithmeticError('exact sample system mismatch')
    return alpha, diagonal


def loss(x, y, w, ridge, slopes, bias):
    preds = matmul(x, slopes)
    total = ridge * squared_norm(slopes)
    for i, p in enumerate(preds):
        delta = [v + bias[j] - y[i][j] for j, v in enumerate(p)]
        total += w[i] * dot(delta, delta)
    return total


def sample_space(x, y, w, ridge):
    n, d, k = len(x), len(x[0]), len(y[0])
    if not (1 <= n <= 4 and 1 <= d <= 7 and 1 <= k <= 2 and len(w) == len(y) == n):
        raise ValueError('frozen review geometry')
    if ridge <= 0 or min(w) <= 0:
        raise ValueError('positive weight and ridge required')
    mass = sum(w)
    mu = [dot(w, col) / mass for col in transpose(x)]
    nu = [dot(w, col) / mass for col in transpose(y)]
    u = [subtract(row, mu) for row in x]
    v = [subtract(row, nu) for row in y]
    kernel = [[dot(u[i], u[j]) + (ridge / w[i] if i == j else 0) for j in range(n)]
              for i in range(n)]
    alpha, pivots = factor_and_solve(kernel, v)
    if any(sum(column) != 0 for column in transpose(alpha)):
        raise ArithmeticError('optimal alpha must sum to zero')
    slopes = matmul(transpose(u), alpha)
    bias = subtract(nu, matmul([mu], slopes)[0])
    optimum = loss(x, y, w, ridge, slopes, bias)
    if slopes != matmul(transpose(x), alpha):
        raise ArithmeticError('uncentered coefficient identity')
    if optimum != ridge * sum(dot(a, b) for a, b in zip(v, alpha, strict=True)):
        raise ArithmeticError('optimal objective identity')
    weighted_energy = sum(wi * dot(ui, ui) for wi, ui in zip(w, u, strict=True))
    return {'rows': n, 'features': d, 'outputs': k, 'mass': mass, 'mu': mu, 'nu': nu,
            'u': u, 'v': v, 'kernel': kernel, 'alpha': alpha, 'pivots': pivots,
            'slopes': slopes, 'bias': bias, 'optimum': optimum, 'trace': weighted_energy}


def control(x, y, weights, ridge, expected_alpha, expected_slopes, expected_bias,
            expected_loss, intercept_shift, expected_shortfall):
    x = [list(map(F, row)) for row in x]
    y = [list(map(F, row)) for row in y]
    weights, ridge = list(map(F, weights)), F(ridge)
    s = sample_space(x, y, weights, ridge)
    if not (s['alpha'] == expected_alpha and s['slopes'] == expected_slopes and
            s['bias'] == expected_bias and s['optimum'] == expected_loss):
        raise ArithmeticError('predeclared hand-computed optimum mismatch')
    # At alpha_hat = 0 the sample residual is -V. The bias shift is declared separately.
    proposal = [[F(0)] * s['outputs'] for _ in range(s['features'])]
    bias = [v + delta for v, delta in zip(s['nu'], intercept_shift, strict=True)]
    deficit = loss(x, y, weights, ridge, proposal, bias) - s['optimum']
    trace = s['trace']
    bound = trace / (trace + ridge) * sum(w * dot(v, v) for w, v in zip(weights, s['v'], strict=True))
    bound += s['mass'] * dot(intercept_shift, intercept_shift)
    if not (deficit == bound == expected_shortfall):
        raise ArithmeticError('predeclared exact residual bound control')
    return {'passed': True, 'rows': s['rows'], 'features': s['features'], 'outputs': s['outputs'],
            'optimum': fraction_text(s['optimum']), 'zero_alpha_excess': fraction_text(deficit),
            'zero_alpha_bound': fraction_text(bound), 'bound_attained': True,
            'exact_ldlt_factorizations': 1, 'right_hand_side_columns': s['outputs']}


def analytic_controls():
    first = control([[0, 0, 0], [2, 0, 0]], [[1, 0], [0, 1]], [1, 3], 3,
                    [[F(1, 8), F(-1, 8)], [F(-1, 8), F(1, 8)]],
                    [[F(-1, 4), F(1, 4)], [F(0), F(0)], [F(0), F(0)]],
                    [F(5, 8), F(3, 8)], F(3, 4), [F(0), F(0)], F(3, 4))
    second = control([[5, -7, 2], [5, -7, 2]], [[1], [4]], [2, 1], 3,
                     [[F(-2, 3)], [F(2, 3)]], [[F(0)], [F(0)], [F(0)]],
                     [F(2)], F(6), [F(1)], F(3))
    return {'weighted_rank_one_two_outputs': first, 'identical_features_bias_shift': second}


def read_pinned(record):
    path = REFERENCE / record['name']
    raw = path.read_bytes()
    if len(raw) != record['bytes'] or sha(raw) != record['sha256']:
        raise ValueError('reference bytes or digest changed: ' + record['name'])
    return json.loads(raw)


def recorded_case(case):
    data = read_pinned(case['input'])
    prior = read_pinned(case['feature_space_result'])
    if not (data['schema'] == 'hepta-streaming-ridge-fp64-cases-v1' and prior['passed'] and
            prior['input_sha256'] == case['input']['sha256'] and data['unit_fixture_only'] and
            list(sorted(data['proposals'])) == case['candidates'] == sorted(prior['proposals'])):
        raise ValueError('reference schema, input identity or proposal set changed')
    x = [[decode(v) for v in r['features_bits_hex']] for r in data['rows']]
    y = [[decode(v) for v in r['targets_bits_hex']] for r in data['rows']]
    if len(x) != 4 or any(len(row) != 7 for row in x) or any(len(row) != 1 for row in y):
        raise ValueError('expected the exact 4-by-7 single-output reference')
    w, ridge = [F(1)] * len(x), decode(data['ridge_bits_hex'])
    s = sample_space(x, y, w, ridge)
    prior_opt = [[unhex(v) for v in row] for row in prior['optimum_parameters']]
    if prior_opt != s['slopes'] + [s['bias']] or s['optimum'] != unhex(prior['optimum_objective']):
        raise ArithmeticError('feature-space and sample-space optimum mismatch')
    reviews = {}
    for name in case['candidates']:
        p = data['proposals'][name]
        slopes = transpose([[decode(v) for v in row] for row in p['weights_bits_hex']])
        bias = [decode(v) for v in p['bias_bits_hex']]
        value = loss(x, y, w, ridge, slopes, bias)
        gap = value - s['optimum']
        prior_record = prior['proposals'][name]
        if value != unhex(prior_record['objective']) or gap != unhex(prior_record['excess_objective']) or gap < 0:
            raise ArithmeticError('candidate optimality gap mismatch')
        reviews[name] = {'objective': fraction_text(value), 'excess': fraction_text(gap),
                         'exact_match_to_saved_feature_space_result': True}
    return {'input': case['input'], 'feature_space_result': case['feature_space_result'],
            'rows': 4, 'features': 7, 'outputs': 1, 'exact_ldlt_factorizations': 1,
            'right_hand_side_columns': 1, 'positive_ldlt_pivots': [fraction_text(v) for v in s['pivots']],
            'alpha': [[fraction_text(v) for v in row] for row in s['alpha']],
            'slopes_and_bias': [[fraction_text(v) for v in row] for row in s['slopes'] + [s['bias']]],
            'optimum': fraction_text(s['optimum']), 'trace': fraction_text(s['trace']),
            'sample_residual_factor_upper_bound': fraction_text(s['trace'] / (s['trace'] + ridge)),
            'optimal_parameters_and_value_exact_match': True, 'candidate_reviews': reviews}


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: sample_space_exact_review.py NEW_OUTPUT_FILE')
    target = Path(sys.argv[1])
    if target.exists():
        raise FileExistsError(target)
    protocol_bytes = (HERE / 'PROTOCOL.json').read_bytes()
    protocol = json.loads(protocol_bytes)
    if sha(Path(__file__).read_bytes()) != protocol['source_sha256']:
        raise ValueError('frozen source changed')
    if sha((HERE / 'SAMPLE_SPACE_RIDGE.zh-CN.md').read_bytes()) != protocol['derivation_sha256']:
        raise ValueError('frozen derivation changed')
    controls = analytic_controls()
    references = {name: recorded_case(case) for name, case in protocol['references'].items()}
    if set(references) != {'baseline', 'partition'}:
        raise ValueError('expected both retained input domains')
    result = {'schema': 'hepta-sample-space-exact-review-v1', 'protocol_sha256': sha(protocol_bytes),
              'source_sha256': protocol['source_sha256'], 'passed': True,
              'analytic_controls': controls, 'actual_reference_domains': references,
              'exact_ldlt_factorizations': 4, 'total_right_hand_side_columns': 5,
              'prior_feature_solver_invocations': 0, 'floating_solver_invocations': 0,
              'native_readouts': 0, 'new_model_calls': 0, 'new_user_or_task_episodes': 0,
              'parameter_equivalence_gate': 'FAILED and unchanged',
              'production_adoption_or_timing_advantage_claimed': False}
    with target.open('x') as f:
        json.dump(result, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')
    print(json.dumps({'passed': True, 'exact_ldlt_factorizations': 4,
                      'total_right_hand_side_columns': 5, 'actual_reference_domains': 2,
                      'candidate_comparisons': 8, 'analytic_controls': 2,
                      'output_sha256': sha(target.read_bytes())}))


if __name__ == '__main__':
    main()
