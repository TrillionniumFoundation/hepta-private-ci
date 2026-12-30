"""Independent saved-rational checker. No producer import, float, isqrt or solver.

This is a mathematical witness checker, not an actual source/lifecycle reader.
The future bounded outer must bind the full input/source/normal originals.
"""
from fractions import Fraction

SCHEMA = 'ndu.finite-probability-robust-dual.local.v1'


def require(value, message):
    if value is not True:
        raise ValueError(message)


def rational(raw):
    require(type(raw) is list and len(raw) == 2, 'Two original rational strings')
    require(all(type(s) is str and 1 <= len(s) <= 2500 for s in raw), 'Finite canonical strings')
    try:
        a, b = int(raw[0]), int(raw[1])
    except (ValueError, TypeError) as exc:
        raise ValueError('Exact decimal rational') from exc
    require(str(a) == raw[0] and str(b) == raw[1] and b > 0, 'Canonical integers')
    value = Fraction(a, b)
    require(value.numerator == a and value.denominator == b
            and max(abs(a).bit_length(), b.bit_length()) <= 8192, 'Reduced bounded rational')
    return value


def wire(x):
    require(type(x) is Fraction and max(abs(x.numerator).bit_length(),
                                      x.denominator.bit_length()) <= 8192,
            'Every returned derived number is finite and bounded')
    return [str(x.numerator), str(x.denominator)]


def bounds(lo, hi):
    require(lo <= hi, 'Ordered saved enclosure')
    return {'lower': wire(lo), 'upper': wire(hi)}


def exactly(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(exactly(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(exactly(x, y) for x, y in zip(a, b))
    return a == b


def square_record(record, x):
    require(type(record) is dict and set(record) == {'radicand', 'bits', 'lower', 'upper'},
            'Complete square witness fields')
    require(type(record['bits']) is int and record['bits'] == 96
            and rational(record['radicand']) == x, 'Fixed positive square relation')
    lo, hi = rational(record['lower']), rational(record['upper'])
    scale = 1 << 96
    require(x >= 0 and 0 <= lo <= hi
            and (lo * scale).denominator == (hi * scale).denominator == 1,
            'Original dyadic nonnegative endpoints')
    require((lo == hi and lo * lo == x)
            or (hi - lo == Fraction(1, scale) and lo * lo < x < hi * hi),
            'Complete canonical endpoint-square proof; no root construction')
    return lo, hi


def check_row(row, saved):
    require(type(row) is dict and set(row) == {'name', 'p', 'v', 'h', 'beta', 'box', 'candidate_q'},
            'Exact complete input row')
    require(type(row['name']) is str and 1 <= len(row['name']) <= 80
            and type(row['p']) is list and type(row['v']) is list
            and 1 <= len(row['p']) == len(row['v']) <= 16, 'Finite unique supported row')
    p, v = [rational(x) for x in row['p']], [rational(x) for x in row['v']]
    h, beta = rational(row['h']), rational(row['beta'])
    require(type(row['box']) is list and len(row['box']) == 2, 'Original declared box')
    lower, upper = map(rational, row['box'])
    require(sum(p) == 1 and min(p) > 0 and 0 < h <= 4 and 0 <= beta <= 4
            and -16 <= lower <= upper <= 16 and all(lower <= x <= upper for x in v),
            'No surrogate probabilities or clipped values')
    require(type(saved) is dict and type(saved.get('probability_certificate')) is dict,
            'Complete saved row and candidate')
    # Independent path: first and second raw moments, not producer pairwise sums.
    mean = sum((p[i] * v[i] for i in range(len(p))), Fraction(0))
    second = sum((p[i] * v[i] * v[i] for i in range(len(p))), Fraction(0))
    var = second - mean * mean
    centered = [v[i] - mean for i in range(len(p))]
    require(var >= 0 and sum((p[i] * centered[i] for i in range(len(p))), Fraction(0)) == 0,
            'Raw moments and exact centered mass')
    sx = (h + var) / h
    slo, shi = square_record(saved['S'], sx)
    tlo, thi = beta / shi, beta / slo
    q_intervals, g_intervals = [], []
    for i in range(len(p)):
        # q from derivative of raw variance; g has an explicit shared gauge.
        dq1 = p[i] - p[i] * beta * centered[i] / slo
        dq2 = p[i] - p[i] * beta * centered[i] / shi
        q_intervals.append(bounds(min(dq1, dq2), max(dq1, dq2)))
        g_intervals.append(bounds(v[i] - beta * centered[i] ** 2 / (2 * slo),
                                  v[i] - beta * centered[i] ** 2 / (2 * shi)))
    gl, gu = mean - h * beta * (shi - 1), mean - h * beta * (slo - 1)
    span = upper - lower
    radius = h * beta * beta
    margins = [1 + (w - w * w) * span * span / h
               - beta * beta * (1 - w) * (1 - w) * span * span for w in p]
    whole_ball = all(radius * (1 - w) <= w for w in p)
    point_legal = all(z <= 0 or beta * beta * z * z <= sx for z in centered)
    zero = [i for i, z in enumerate(centered) if z > 0 and beta * beta * z * z == sx]
    supplied = row['candidate_q']
    if supplied is None:
        qhat = [w * (1 - tlo * z) for w, z in zip(p, centered)] if point_legal else list(p)
        choice = 'radial_lower_t' if point_legal else 'nominal_p'
    else:
        require(type(supplied) is list and len(supplied) == len(p), 'All candidate coordinates')
        qhat, choice = [rational(x) for x in supplied], 'explicit_preregistered'
    require(sum(qhat) == 1 and min(qhat) >= 0, 'Candidate probability feasibility')
    # Uses normalization-dependent identity, independently also checks the norm.
    div = sum((q * q / w for q, w in zip(qhat, p)), Fraction(0)) - 1
    require(div == sum(((q - w) ** 2 / w for q, w in zip(qhat, p)), Fraction(0))
            and div >= 0, 'Complete chi-square identity and simplex link')
    cert = saved['probability_certificate']
    if beta == 0:
        require(qhat == p and div == 0, 'Exact beta-zero singleton')
        expected_cert = {'candidate': [wire(x) for x in qhat], 'choice': choice,
                         'divergence': wire(div), 'tau': None,
                         'objective': bounds(mean, mean), 'e': None,
                         'gap_upper': wire(Fraction(0)),
                         'probability_value': bounds(mean, mean)}
        squares = 1
    else:
        require(div < radius, 'Saved candidate strictly inside radius')
        tl, tu = square_record(cert['tau'], (radius - div) / h)
        require(tl > 0, 'Strict positive denominator witness')
        linear = sum((q * x for q, x in zip(qhat, v)), Fraction(0))
        jl, ju = linear + h * (beta - tu), linear + h * (beta - tl)
        slopes = []
        for q, w, value in zip(qhat, p, v):
            a, b = (value * tl + q / w - 1) / tl, (value * tu + q / w - 1) / tu
            slopes.append((min(a, b), max(a, b)))
        residual = sum((q * hi for q, (_, hi) in zip(qhat, slopes)), Fraction(0)) - min(lo for lo, _ in slopes)
        require(residual >= 0, 'Variational lower bound uses a nonnegative residual')
        pl, pu = max(min(v), jl - residual), min(mean, ju)
        if point_legal:
            pl, pu = max(pl, gl), min(pu, gu)
        require(pl <= pu, 'Nonempty intersection with signed G only when justified')
        expected_cert = {'candidate': [wire(x) for x in qhat], 'choice': choice,
                         'divergence': wire(div), 'tau': cert['tau'],
                         'objective': bounds(jl, ju), 'e': [bounds(a, b) for a, b in slopes],
                         'gap_upper': wire(residual), 'probability_value': bounds(pl, pu)}
        squares = 2
    expected = {'schema': SCHEMA, 'name': row['name'], 'n': len(p),
                'mean': wire(mean), 'variance': wire(var), 'S': saved['S'],
                't': bounds(tlo, thi), 'signed_G': bounds(gl, gu),
                'q': q_intervals, 'g': g_intervals,
                'q_star_divergence': bounds(tlo * tlo * var, thi * thi * var),
                'q_star_radius_slack': bounds(h * tlo * tlo, h * thi * thi),
                'radius_squared': wire(radius), 'whole_affine_ball_is_probability': whole_ball,
                'whole_box_q_margins_squared': [wire(x) for x in margins],
                'whole_box_q_nonnegative': min(margins) >= 0,
                'this_point_G_equals_Gplus': point_legal,
                'exact_zero_q_coordinates': zero, 'probability_certificate': expected_cert,
                'no_clipping_or_objective_substitution': True, 'actual': None}
    require(exactly(saved, expected), 'Every typed original field and full relation, no ignored extras')
    return {'name': row['name'], 'passed': True, 'positive_square_witnesses': squares,
            'raw_moments_not_producer_pairwise_variance': True, 'distinct_q_and_g_fields_checked': True,
            'candidate_probability_checked': True, 'value_bound_is_local_not_actual_model': True}


def verify(inputs, result):
    require(type(inputs) is dict and set(inputs) == {'schema', 'cases', 'actual'}
            and inputs['schema'] == SCHEMA + '.inputs' and inputs['actual'] is None,
            'Full finite original input document')
    rows = inputs['cases']
    require(type(rows) is list and 1 <= len(rows) <= 16
            and all(type(r) is dict and type(r.get('name')) is str for r in rows)
            and len({r['name'] for r in rows}) == len(rows), 'Unique complete case inventory')
    require(type(result) is dict and set(result) == {'schema', 'records', 'sqrt_constructions_cap',
            'candidate_calls', 'model_native_calls', 'actual'}
            and result['schema'] == SCHEMA + '.result' and result['actual'] is None,
            'Full source-only result; runtime admission is not forged')
    require(type(result['records']) is list and len(result['records']) == len(rows)
            and type(result['sqrt_constructions_cap']) is type(result['candidate_calls']) is int
            and result['sqrt_constructions_cap'] == 2 * len(rows)
            and result['candidate_calls'] == len(rows)
            and type(result['model_native_calls']) is int and result['model_native_calls'] == 0,
            'Whole finite work/case counts')
    records = [check_row(row, saved) for row, saved in zip(rows, result['records'])]
    return {'schema': SCHEMA + '.saved-relations', 'passed': True, 'records': records,
            'candidate_imports': 0, 'root_constructions': 0, 'model_native_calls': 0,
            'actual_source_or_runtime_admission_claimed': False, 'actual': None}
