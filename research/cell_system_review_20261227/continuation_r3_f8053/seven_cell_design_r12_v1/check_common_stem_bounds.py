"""Exact saved-constant and algebra checks; no model or production execution."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import sys


def matvec(matrix, vector):
    return [sum(a * b for a, b in zip(row, vector)) for row in matrix]


def multiply(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(len(b)))
             for j in range(len(b[0]))] for i in range(len(a))]


def exact(row):
    return F(int(row['numerator']), int(row['denominator']))


def encode(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def main():
    root = Path(__file__).resolve().parent
    source = root / 'STEM_CASCADE_INPUT.json'
    data = source.read_bytes()
    expected_sha = '658d50fd7ba51bf7bf6eff7d0afb9b4f98ed4d4b6e186158f352fd37fe0bc0a4'
    if hashlib.sha256(data).hexdigest() != expected_sha:
        raise ValueError('Frozen cascade input identity changed')
    prior = json.loads(data)
    checks = {}

    def check(name, value):
        if not value:
            raise ValueError(name)
        checks[name] = True

    k, k1, r0 = [exact(prior[name]) for name in ['K', 'K1', 'R0']]
    check('positive_exact_cascade_gain', k > 0 and k == k1 * r0)
    r = F(40, 41)
    matrix = [[r, F(0)], [r * k, r]]
    w = [F(1), 80 * k]
    check('original_weight_recovered', exact(prior['weighted_norm_weight']) == 1 / w[1])
    ratios = [v / wi for v, wi in zip(matvec(matrix, w), w)]
    check('first_row_ratio', ratios[0] == F(40, 41))
    check('second_row_ratio', ratios[1] == F(81, 82))
    check('common_weight_row_inequality', max(ratios) == exact(prior['rational_contraction']) < 1)

    a = [[F(1, 2), F(2)], [F(0), F(1, 2)]]
    b = [[F(1, 2), F(0)], [F(2), F(1, 2)]]
    product = multiply(b, a)
    check('individual_triangular_spectral_radii',
          a[1][0] == b[0][1] == 0 and a[0][0] == a[1][1] == b[0][0] == b[1][1] == F(1, 2))
    check('switched_product_exact', product == [[F(1, 4), F(1)], [F(1), F(17, 4)]])
    v = [F(1), F(4)]
    check('strict_positive_growth_vector', all(x > 0 for x in v))
    check('switched_product_growth_at_least_four',
          all(x >= 4 * y for x, y in zip(matvec(product, v), v)))

    read = [[F(1), F(0)], [F(1, 4), F(1, 2)]]
    point0, point1 = [F(0), F(0)], [F(1), F(1, 2)]
    check('persistent_memory_distinct_fixed_points',
          point0 != point1 and matvec(read, point0) == point0 and matvec(read, point1) == point1)
    check('conditional_transient_contraction', read[1][1] == F(1, 2) < 1)
    contraction = F(81, 82)
    check('conditional_native_error_multiplier', 2 / (1 - contraction) == 164)

    result = {
        'schema': 'hepta.common-stem.composition-static-review.v1',
        'status': 'passed-under-stated-analytical-assumptions',
        'input_sha256': expected_sha,
        'input_publication_commit': '5730b47bc2a876d3a8592cfd3639712e2ba4b3e3',
        'checks': checks,
        'exact_check_count': len(checks),
        'common_weight': [encode(x) for x in w],
        'row_ratios': [encode(x) for x in ratios],
        'switched_product': [[encode(x) for x in row] for row in product],
        'native_error_multiplier_if_a_valid_local_error_bound_is_supplied': 164,
        'native_local_error_bound_supplied': False,
        'seven_family_circuit_gains_measured': False,
        'new_model_evaluations': 0,
        'new_gradient_calls': 0,
        'new_native_calls': 0,
        'scope': 'Frozen continuous cascade constants and exact mathematical counterexamples; no production stability, retention capacity, task-gain or RSI claim.'
    }
    destination = Path(sys.argv[1]) if len(sys.argv) == 2 else root / 'COMMON_STEM_STATIC_REVIEW.json'
    destination.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'checks': len(checks), 'new_model_evaluations': 0,
                      'result': str(destination), 'sha256': hashlib.sha256(destination.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()
