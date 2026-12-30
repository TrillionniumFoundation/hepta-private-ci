"""Unexecuted finite exact-rational reference; no project, model or native import.

One local row, at most two sqrt constructions. It returns bounds on BOTH
the signed G and the probability-constrained Gplus, never silently clips G.
This module does not provide a runtime/actual/source-admission wrapper.
"""
from fractions import Fraction as F
from math import isqrt

SCHEMA = 'ndu.finite-probability-robust-dual.local.v1'
BITS = 96
FIELDS = {'name', 'p', 'v', 'h', 'beta', 'box', 'candidate_q'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def bounded(x):
    need(type(x) is F and max(abs(x.numerator).bit_length(),
                             x.denominator.bit_length()) <= 8192,
         'Exact bounded Fraction including intermediates')
    return x


def unpack(x):
    need(type(x) is list and len(x) == 2
         and all(type(t) is str and 1 <= len(t) <= 2500 for t in x),
         'Complete rational decimal strings')
    try:
        a, b = int(x[0]), int(x[1])
    except (ValueError, TypeError) as exc:
        raise ValueError('Rational decimal integers') from exc
    need(str(a) == x[0] and str(b) == x[1] and b > 0,
         'Canonical signed numerator and positive denominator')
    value = bounded(F(a, b))
    need(value.numerator == a and value.denominator == b,
         'Reduced canonical rational')
    return value


def pack(x):
    x = bounded(x)
    return [str(x.numerator), str(x.denominator)]


def interval(a, b):
    need(a <= b, 'Ordered complete interval')
    return {'lower': pack(a), 'upper': pack(b)}


def root(x):
    x = bounded(x)
    need(x >= 0, 'Nonnegative exact radicand')
    scale = 1 << BITS
    k = isqrt((x.numerator << (2 * BITS)) // x.denominator)
    lo = F(k, scale)
    hi = lo if k * k * x.denominator == x.numerator * scale * scale else F(k + 1, scale)
    need(lo * lo <= x <= hi * hi, 'Whole exact positive square enclosure')
    return {'radicand': pack(x), 'bits': BITS, **interval(lo, hi)}


def parsed(row):
    need(type(row) is dict and set(row) == FIELDS
         and type(row['name']) is str and 1 <= len(row['name']) <= 80,
         'Fixed complete local input fields')
    need(type(row['p']) is list and type(row['v']) is list
         and 1 <= len(row['p']) == len(row['v']) <= 16,
         'Finite complete n<=16 row')
    p, v = tuple(map(unpack, row['p'])), tuple(map(unpack, row['v']))
    h, beta = unpack(row['h']), unpack(row['beta'])
    need(type(row['box']) is list and len(row['box']) == 2, 'Explicit value box')
    lo, hi = map(unpack, row['box'])
    need(0 < h <= 4 and 0 <= beta <= 4 and -16 <= lo <= hi <= 16
         and all(lo <= x <= hi for x in v)
         and min(p) > 0 and sum(p) == 1,
         'Registered local rational domain, positive normalized law')
    candidate = row['candidate_q']
    if candidate is not None:
        need(type(candidate) is list and len(candidate) == len(p),
             'Whole optional probability candidate')
        candidate = tuple(map(unpack, candidate))
    return p, v, h, beta, lo, hi, candidate


def calculate(row):
    p, v, h, beta, low, high, supplied = parsed(row)
    m = bounded(sum((a * b for a, b in zip(p, v)), F(0)))
    # Producer path: pairwise differences, no subtractive raw-moment variance.
    variance = bounded(sum((p[i] * p[j] * (v[i] - v[j]) ** 2
                            for i in range(len(p)) for j in range(i)), F(0)))
    c = tuple(bounded(x - m) for x in v)
    square = bounded(1 + variance / h)
    sw = root(square)
    sl, su = unpack(sw['lower']), unpack(sw['upper'])
    tl, tu = bounded(beta / su), bounded(beta / sl)
    qi, gi = [], []
    for weight, value, delta in zip(p, v, c):
        q_ends = (weight * (1 - tl * delta), weight * (1 - tu * delta))
        qi.append(interval(min(q_ends), max(q_ends)))
        gi.append(interval(value - tu * delta * delta / 2,
                           value - tl * delta * delta / 2))
    g0 = bounded(m + h * beta * (1 - su))
    g1 = bounded(m + h * beta * (1 - sl))
    width = high - low
    whole_ball = all(beta * beta * h * (1 - weight) <= weight for weight in p)
    box_margins = tuple(bounded(1 + w * (1 - w) * width * width / h
                               - beta * beta * (1 - w) ** 2 * width * width) for w in p)
    point_legal = all(delta <= 0 or beta * beta * delta * delta <= square for delta in c)
    zero_coordinates = [i for i, delta in enumerate(c)
                        if delta > 0 and beta * beta * delta * delta == square]
    if supplied is None:
        candidate = tuple(bounded(w * (1 - tl * delta)) for w, delta in zip(p, c)) if point_legal else p
        choice = 'radial_lower_t' if point_legal else 'nominal_p'
    else:
        candidate, choice = supplied, 'explicit_preregistered'
    need(min(candidate) >= 0 and sum(candidate) == 1, 'Candidate is a complete probability vector')
    divergence = bounded(sum(((q - w) ** 2 / w for q, w in zip(candidate, p)), F(0)))
    radius = bounded(beta * beta * h)
    if beta == 0:
        need(candidate == p and divergence == 0, 'Beta-zero singleton, no division by zero')
        cert = {'candidate': list(map(pack, candidate)), 'choice': choice,
                'divergence': pack(divergence), 'tau': None,
                'objective': interval(m, m), 'e': None, 'gap_upper': pack(F(0)),
                'probability_value': interval(m, m)}
    else:
        need(divergence < radius, 'Strict sphere interior for finite KKT derivative')
        tw = root(bounded(beta * beta - divergence / h))
        al, au = unpack(tw['lower']), unpack(tw['upper'])
        need(al > 0, 'Positive tau lower endpoint, otherwise require a finer registered witness')
        linear = bounded(sum((q * x for q, x in zip(candidate, v)), F(0)))
        jl, ju = bounded(linear + h * beta - h * au), bounded(linear + h * beta - h * al)
        slopes = []
        for q, weight, value in zip(candidate, p, v):
            z = bounded(q / weight - 1)
            ends = (value + z / al, value + z / au)
            slopes.append((bounded(min(ends)), bounded(max(ends))))
        gap = bounded(sum((q * b for q, (_, b) in zip(candidate, slopes)), F(0))
                      - min(a for a, _ in slopes))
        need(gap >= 0, 'Variational inequality residual is nonnegative')
        lower, upper = max(min(v), jl - gap), min(m, ju)
        if point_legal:
            lower, upper = max(lower, g0), min(upper, g1)
        need(lower <= upper, 'Nonempty valid intersection; never clip an inconsistency')
        cert = {'candidate': list(map(pack, candidate)), 'choice': choice,
                'divergence': pack(divergence), 'tau': tw,
                'objective': interval(jl, ju),
                'e': [interval(a, b) for a, b in slopes],
                'gap_upper': pack(gap), 'probability_value': interval(lower, upper)}
    return {'schema': SCHEMA, 'name': row['name'], 'n': len(p),
            'mean': pack(m), 'variance': pack(variance), 'S': sw, 't': interval(tl, tu),
            'signed_G': interval(g0, g1), 'q': qi, 'g': gi,
            'q_star_divergence': interval(tl * tl * variance, tu * tu * variance),
            'q_star_radius_slack': interval(h * tl * tl, h * tu * tu),
            'radius_squared': pack(radius), 'whole_affine_ball_is_probability': whole_ball,
            'whole_box_q_margins_squared': list(map(pack, box_margins)),
            'whole_box_q_nonnegative': min(box_margins) >= 0,
            'this_point_G_equals_Gplus': point_legal,
            'exact_zero_q_coordinates': zero_coordinates, 'probability_certificate': cert,
            'no_clipping_or_objective_substitution': True, 'actual': None}


def produce(document):
    need(type(document) is dict and set(document) == {'schema', 'cases', 'actual'}
         and document['schema'] == SCHEMA + '.inputs' and document['actual'] is None,
         'Complete source-only finite input document')
    rows = document['cases']
    need(type(rows) is list and 1 <= len(rows) <= 16
         and len({r['name'] for r in rows}) == len(rows), 'Finite unique exact cases')
    return {'schema': SCHEMA + '.result', 'records': [calculate(r) for r in rows],
            'sqrt_constructions_cap': 2 * len(rows), 'candidate_calls': len(rows),
            'model_native_calls': 0, 'actual': None}
