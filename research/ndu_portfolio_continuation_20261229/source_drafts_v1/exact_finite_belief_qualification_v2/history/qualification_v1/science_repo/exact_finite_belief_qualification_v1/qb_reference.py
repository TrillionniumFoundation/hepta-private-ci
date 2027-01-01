"""Independent integer common-denominator reference; no core or Fraction import."""
from math import gcd


def read_pair(value, budget):
    budget.charge('reference_pair_reads')
    budget.charge('integer_parses', 2)
    n, d = (budget.integer(int(x)) for x in value)
    budget.charge('integer_comparisons', 3)
    budget.require(d > 0 and 0 <= n <= d, 'REFERENCE_PAIR_RANGE')
    return n, d


def add(a, b, budget):
    budget.charge('integer_additions')
    return budget.integer(a + b)


def mul(a, b, budget):
    budget.charge('integer_multiplications')
    return budget.integer(a * b)


def divide(a, b, budget):
    budget.charge('integer_divisions')
    q, r = divmod(a, b)
    budget.charge('integer_comparisons')
    budget.require(r == 0, 'REFERENCE_EXACT_DIVISION')
    return budget.integer(q)


def common(ds, budget):
    value = 1
    for denominator in ds:
        budget.charge('integer_gcd_calls')
        factor = gcd(value, denominator)
        value = mul(divide(value, factor, budget), denominator, budget)
    return value


def reduced(n, d, budget):
    budget.charge('reference_pair_reductions')
    budget.charge('integer_comparisons')
    budget.require(d > 0, 'REFERENCE_POSITIVE_DENOMINATOR')
    budget.charge('integer_gcd_calls')
    factor = gcd(n, d)
    return [str(divide(n, factor, budget)), str(divide(d, factor, budget))]


def evaluate(request, budget):
    budget.charge('reference_cases')
    prior = [read_pair(v, budget) for v in request['prior']]
    a = request['actions'].index(request['selected_action'])
    rows = [[[read_pair(v, budget) for v in col] for col in row]
            for row in request['kernel'][a]]
    db = common([d for _, d in prior], budget)
    dk = common([d for row in rows for col in row for _, d in col], budget)
    denominator = mul(db, dk, budget)
    weights = [mul(n, divide(db, d, budget), budget) for n, d in prior]
    integers = [[[mul(n, divide(dk, d, budget), budget) for n, d in col]
                  for col in row] for row in rows]
    qs, posts, mass_totals = [], [], []
    for y in range(len(request['outcomes'])):
        mass = []
        for xp in range(len(prior)):
            total = 0
            for x in range(len(prior)):
                total = add(total, mul(weights[x], integers[x][xp][y], budget), budget)
            mass.append(total)
        total = 0
        for value in mass:
            total = add(total, value, budget)
        mass_totals.append(total)
        qs.append(reduced(total, denominator, budget))
        posts.append(None if total == 0 else [reduced(v, total, budget) for v in mass])
    check_total = 0
    for value in mass_totals:
        check_total = add(check_total, value, budget)
    budget.require(check_total == denominator, 'REFERENCE_TOTAL_MASS')
    return {'q': qs, 'posteriors': posts}


def manual(case_id):
    one, zero = ['1', '1'], ['0', '1']
    if case_id == 'P01':
        return {'q': [one], 'posteriors': [[one]]}
    if case_id == 'P02':
        return {'q': [one], 'posteriors': [[['2', '3'], ['1', '3']]]}
    if case_id in ('P03', 'P07'):
        return {'q': [['1', '2'], ['1', '2']],
            'posteriors': [[['3', '4'], ['1', '4']], [['1', '4'], ['3', '4']]]}
    if case_id in ('P04', 'P05'):
        return {'q': [one, zero], 'posteriors': [[one], None]}
    if case_id == 'P06':
        return {'q': [['1', '9223372036854775808'],
                      ['9223372036854775807', '9223372036854775808']],
                'posteriors': [[one, zero], [zero, one]]}
    if case_id == 'P08':
        return {'q': [['1', '16'] for _ in range(16)],
                'posteriors': [[['1', '8'] for _ in range(8)] for _ in range(16)]}
    raise ValueError('MANUAL_REFERENCE_CASE')
