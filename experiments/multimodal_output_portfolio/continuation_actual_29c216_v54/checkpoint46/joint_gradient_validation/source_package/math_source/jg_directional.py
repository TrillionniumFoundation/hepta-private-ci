"""Independent raw-moment JVP. No reverse/interval source imports, q or g.

This is a second mathematical path, not a whole-archive admission reader.
Its directed square roots use integer bisection rather than isqrt.
"""
from fractions import Fraction
import json
from hashlib import sha256
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(word):
    require(type(word) is list and len(word) == 2 and all(type(x) is str for x in word), 'Rational input')
    n, d = word
    require(len(n) <= 4096 and len(d) <= 4096 and re.fullmatch(r'0|-?[1-9][0-9]*', n)
            and re.fullmatch(r'[1-9][0-9]*', d), 'Canonical integer pair')
    value = Fraction(int(n), int(d))
    require([str(value.numerator), str(value.denominator)] == word, 'Reduced ratio')
    require(max(value.numerator.bit_length(), value.denominator.bit_length()) <= 12000, 'Bit cap')
    return value


def interval(left, right=None):
    right = left if right is None else right
    require(type(left) is Fraction and type(right) is Fraction and left <= right, 'Exact interval')
    require(max(left.numerator.bit_length(), left.denominator.bit_length(),
                right.numerator.bit_length(), right.denominator.bit_length()) <= 12000, 'Interval bit cap')
    return (left, right)


def plus(a, b):
    return interval(a[0] + b[0], a[1] + b[1])


def times(a, b):
    candidates = [x * y for x in a for y in b]
    return interval(min(candidates), max(candidates))


def minus(a, b):
    return plus(a, interval(-b[1], -b[0]))


def multiplier(a, c):
    return times(a, interval(c))


def divide(a, b):
    require(b[0] > 0, 'Positive denominator interval')
    return times(a, interval(1 / b[1], 1 / b[0]))


def squared(a):
    values = [a[0] * a[0], a[1] * a[1]]
    return interval(Fraction(0) if a[0] <= 0 <= a[1] else min(values), max(values))


def summation(items):
    result = interval(Fraction(0))
    for item in items:
        result = plus(result, item)
    return result


def intersection(a, b):
    return interval(max(a[0], b[0]), min(a[1], b[1]))


def root_bound(value):
    require(1 <= value <= 65, 'Registered root radicand range')
    unit = 1 << 96
    low, high = 0, 16 * unit
    steps = 0
    while low + 1 < high:
        middle = (low + high) // 2
        if middle * middle * value.denominator <= value.numerator * unit * unit:
            low = middle
        else:
            high = middle
        steps += 1
        require(steps <= 101, 'Finite root search')
    if low * low * value.denominator == value.numerator * unit * unit:
        high = low
    require(low * low * value.denominator <= value.numerator * unit * unit
            <= high * high * value.denominator, 'Independent square endpoints')
    return Fraction(low, unit), Fraction(high, unit)


def root_interval(a):
    lower, _ = root_bound(a[0])
    _, upper = root_bound(a[1])
    return interval(lower, upper)


def pack(a):
    return [[str(x.numerator), str(x.denominator)] for x in a]


def directional(spec, theta_words, direction_words):
    require(type(spec) is dict and set(spec) == {'schema', 'theta_radius', 'K', 'nodes', 'root', 'semantics'}
            and spec['schema'] == 'ndu.joint-gradient.affine-data.v1'
            and spec['semantics'] == 'synthetic-affine-data-not-actual-model', 'Independent input schema')
    require(type(spec['theta_radius']) is list and type(theta_words) is list
            and type(direction_words) is list, 'Parameter arrays')
    radii = tuple(number(x) for x in spec['theta_radius'])
    theta, direction = tuple(number(x) for x in theta_words), tuple(number(x) for x in direction_words)
    dimension = len(radii)
    require(1 <= dimension <= 8 and len(theta) == len(direction) == dimension
            and all(0 < r <= 1 and abs(x) <= r for r, x in zip(radii, theta)), 'Shared parameter domain')
    require(type(spec['K']) is list and len(spec['K']) == 2, 'Fixed value box')
    box = interval(number(spec['K'][0]), number(spec['K'][1]))
    width = box[1] - box[0]
    require(0 < width <= 2 and type(spec['nodes']) is list and 1 <= len(spec['nodes']) <= 64, 'Finite bounds')
    values, slopes, ranges, depth = {}, {}, {}, {}
    edge_count, trace = 0, []

    def data(obj):
        require(type(obj) is dict and set(obj) == {'base', 'jac'}
                and type(obj['jac']) is list and len(obj['jac']) == dimension, 'Independent affine input')
        a, jac = number(obj['base']), tuple(number(x) for x in obj['jac'])
        point = a + sum((x * y for x, y in zip(jac, theta)), Fraction(0))
        slope = sum((x * y for x, y in zip(jac, direction)), Fraction(0))
        radius = sum((abs(x) * y for x, y in zip(jac, radii)), Fraction(0))
        return point, slope, interval(a - radius, a + radius), a, jac

    for n in spec['nodes']:
        require(type(n) is dict and type(n.get('id')) is str and 1 <= len(n['id']) <= 48
                and n['id'].isascii() and n['id'] not in values, 'Unique node')
        key, kind = n['id'], n.get('kind')
        require(kind in ('leaf', 'reset', 'expectation', 'risk'), 'No implicit action selection')
        require(kind == 'leaf' or type(n.get('children')) is list, 'Child array')
        children = () if kind == 'leaf' else tuple(n['children'])
        base_fields = {'id', 'kind', 'offset'}
        expected = base_fields if kind == 'leaf' else base_fields | {'children'}
        if kind == 'expectation': expected |= {'weights'}
        if kind == 'risk': expected |= {'p', 'h', 'beta', 'gamma'}
        require(set(n) == expected and all(type(c) is str and c in values for c in children), 'Complete DAG fields')
        require(kind == 'leaf' or (len(children) == 1 if kind == 'reset' else 2 <= len(children) <= 16), 'Arity')
        depth[key] = 0 if not children else 1 + max(depth[c] for c in children)
        edge_count += len(children)
        require(depth[key] <= 8 and edge_count <= 1024, 'Finite topology cap')
        offset, offset_slope, offset_range, _, offset_jac = data(n['offset'])
        require(kind == 'leaf' or all(x == 0 for x in offset_jac), 'Fixed non-leaf costs')
        require(kind == 'leaf' or offset <= 0, 'Nonnegative net fixed cost')
        if kind == 'leaf':
            value, derivative, whole_range = interval(offset), interval(offset_slope), offset_range
        elif kind == 'reset':
            require(offset <= 0, 'Reset is not a reward/refund')
            value = plus(values[children[0]], interval(offset))
            derivative = plus(slopes[children[0]], interval(offset_slope))
            whole_range = plus(ranges[children[0]], offset_range)
        elif kind == 'expectation':
            require(type(n['weights']) is list, 'Fixed weights array')
            weights = tuple(number(x) for x in n['weights'])
            require(len(weights) == len(children) and all(x >= 0 for x in weights)
                    and sum(weights, Fraction(0)) == 1, 'Fixed request law')
            value = plus(summation(multiplier(values[c], w) for c, w in zip(children, weights)), interval(offset))
            derivative = plus(summation(multiplier(slopes[c], w) for c, w in zip(children, weights)), interval(offset_slope))
            whole_range = plus(summation(multiplier(ranges[c], w) for c, w in zip(children, weights)), offset_range)
        else:
            h, beta, gamma = number(n['h']), number(n['beta']), number(n['gamma'])
            require(Fraction(1, 16) <= h <= 1 and beta >= 0 and beta * width < 1
                    and 0 < gamma <= 1, 'Risk domain')
            require(type(n['p']) is list, 'Full probability array')
            rows = [data(x) for x in n['p']]
            require(len(rows) == len(children) and all(0 < x[2][0] <= x[2][1] <= 1 for x in rows)
                    and sum((x[3] for x in rows), Fraction(0)) == 1
                    and all(sum((x[4][j] for x in rows), Fraction(0)) == 0 for j in range(dimension)),
                    'Whole-box normalized affine law')
            p, dp = [x[0] for x in rows], [x[1] for x in rows]
            v, dv = [values[c] for c in children], [slopes[c] for c in children]
            mean = summation(multiplier(x, w) for x, w in zip(v, p))
            second = summation(multiplier(squared(x), w) for x, w in zip(v, p))
            variance = intersection(minus(second, squared(mean)), interval(Fraction(0), width * width / 4))
            root = root_interval(plus(interval(Fraction(1)), multiplier(variance, 1 / h)))
            dm = summation(plus(multiplier(x, dw), multiplier(dx, w)) for x, dx, w, dw in zip(v, dv, p, dp))
            dsecond = summation(plus(multiplier(squared(x), dw), multiplier(times(x, dx), 2 * w))
                                 for x, dx, w, dw in zip(v, dv, p, dp))
            dvariance = minus(dsecond, multiplier(times(mean, dm), Fraction(2)))
            raw_value = minus(mean, multiplier(minus(root, interval(Fraction(1))), h * beta))
            raw_slope = minus(dm, multiplier(divide(dvariance, root), beta / 2))
            value = plus(multiplier(raw_value, gamma), interval(offset))
            derivative = plus(multiplier(raw_slope, gamma), interval(offset_slope))
            hull = interval(min(ranges[c][0] for c in children), max(ranges[c][1] for c in children))
            whole_range = plus(multiplier(hull, gamma), offset_range)
        require(box[0] <= whole_range[0] <= whole_range[1] <= box[1], 'Independent all-theta value induction')
        values[key], slopes[key], ranges[key] = intersection(value, whole_range), derivative, whole_range
        trace.append({'id': key, 'value': pack(values[key]), 'directional_derivative': pack(derivative)})
    require(type(spec['root']) is str and spec['root'] in values, 'Independent root')
    return {'schema': 'ndu.joint-gradient.raw-moment-jvp.v1', 'root': spec['root'],
            'value': pack(values[spec['root']]), 'directional_derivative': pack(slopes[spec['root']]),
            'trace': trace, 'uses_reverse_q_or_g': False, 'imports_producer': False,
            'actual_model_gradient_qualified': False}


def compare(spec, result, direction_words):
    """Necessary independent consistency; NOT whole-result approval."""
    encoded = json.dumps(spec, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
    require(result['schema'] == 'ndu.joint-gradient.reference-result.v1'
            and result['input_canonical_sha256'] == sha256(encoded).hexdigest(), 'Same complete input')
    independent = directional(spec, result['theta'], direction_words)
    direction = tuple(number(x) for x in direction_words)
    require(len(result['gradient']) == len(direction), 'Complete shared gradient width')
    reverse_dot = summation(multiplier(interval(number(a[0]), number(a[1])), d)
                            for a, d in zip(result['gradient'], direction))
    jvp = interval(number(independent['directional_derivative'][0]), number(independent['directional_derivative'][1]))
    overlap = max(reverse_dot[0], jvp[0]) <= min(reverse_dot[1], jvp[1])
    return {'schema': 'ndu.joint-gradient.necessary-comparison.v1', 'independent': independent,
            'reverse_direction_interval': pack(reverse_dot), 'necessary_overlap': overlap,
            'whole_saved_reader_admission': None, 'runtime_admission': None,
            'overlap_alone_proves_reverse_implementation': False}
