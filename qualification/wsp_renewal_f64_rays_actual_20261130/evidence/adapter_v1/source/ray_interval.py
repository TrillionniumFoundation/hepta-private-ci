"""Conditional F64 ray enclosures; no source authority or model execution."""
from fractions import Fraction
import math
import struct
import numpy as np

ONE_KEY = 0x3ff0000000000000
MAX_ROWS = 20000


def charge(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def finite(value, shape):
    if (not isinstance(value, np.ndarray) or value.dtype != np.dtype('<f8')
            or value.shape != shape or not np.isfinite(value).all()):
        raise ValueError('complete finite little-endian F64 array required')


def parameter(key):
    if type(key) is not int or not 0 <= key <= ONE_KEY:
        raise ValueError('nonnegative finite parameter word in [0,1]')
    return struct.unpack('>d', struct.pack('>Q', key))[0]


def key_of(value):
    if type(value) is not float or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('F64 parameter in [0,1]')
    # The parameter family uses positive zero only. Head signed zeros are retained.
    return 0 if value == 0 else struct.unpack('>Q', struct.pack('>d', value))[0]


def head_at(parent, endpoint, key, work, budget):
    finite(parent, (4, 49)); finite(endpoint, (4, 49))
    if parent[3].tobytes() != endpoint[3].tobytes():
        raise ValueError('fixed B49 words required')
    value = parameter(key)
    charge(work, 'ray_head_requests'); budget()
    if key in (0, ONE_KEY):
        charge(work, 'endpoint_word_copies')
        return (parent if key == 0 else endpoint).copy()
    t = Fraction.from_float(value)
    answer = parent.copy()
    for i in range(3):
        for j in range(49):
            charge(work, 'exact_affine_words_attempted'); budget()
            left, right = Fraction(float(parent[i, j])), Fraction(float(endpoint[i, j]))
            exact = (1 - t) * left + t * right
            word = float(exact)
            charge(work, 'exact_affine_words_completed')
            if not math.isfinite(word):
                raise ArithmeticError('finite convex head interpolation')
            if word == 0 and (math.copysign(1., word) < 0) != (exact < 0):
                raise ArithmeticError('correct underflow sign or canonical interior +0 required')
            # Check RN-even independently of relying on an unqualified cast alone.
            candidates = [word, math.nextafter(word, -math.inf), math.nextafter(word, math.inf)]
            candidates = [x for x in candidates if math.isfinite(x)]
            distances = [abs(Fraction(x) - exact) for x in candidates]
            closest = min(distances)
            if distances[0] != closest:
                raise ArithmeticError('fraction conversion is not nearest F64')
            tied = [x for x, d in zip(candidates, distances) if d == closest]
            if len(tied) > 1 and struct.unpack('>Q', struct.pack('>d', word))[0] & 1:
                raise ArithmeticError('fraction conversion is not ties-to-even')
            answer[i, j] = word
    return answer


def word_box(parent, endpoint, lo, hi, work, budget):
    if type(lo) is not int or type(hi) is not int or lo > hi:
        raise ValueError('ordered inclusive parameter word interval')
    left, right = (head_at(parent, endpoint, k, work, budget) for k in (lo, hi))
    return np.minimum(left[:3], right[:3]), np.maximum(left[:3], right[:3])


def ball_box(parent, lower, upper, work, budget):
    finite(parent, (4, 49)); finite(lower, (3, 49)); finite(upper, (3, 49))
    if np.any(lower > upper):
        raise ValueError('ordered coordinate box')
    radius = sum((Fraction(float(x)) ** 2 for x in parent[:3].flat), Fraction()) / 4
    minimum, maximum = Fraction(), Fraction()
    for p, a, b in zip(parent[:3].flat, lower.flat, upper.flat):
        charge(work, 'exact_ball_box_words_attempted'); budget()
        center, left, right = map(lambda x: Fraction(float(x)), (p, a, b))
        nearest = left if center < left else right if center > right else center
        minimum += (nearest - center) ** 2
        maximum += max((left - center) ** 2, (right - center) ** 2)
        charge(work, 'exact_ball_box_words_completed')
    return dict(minimum_squared=minimum, maximum_squared=maximum, radius_squared=radius,
                excluded=minimum > radius, entirely_inside=maximum <= radius)


def _sum49(products, work, budget):
    """NumPy 2.3.5 contiguous 49-word eight-lane reduction plus outer +0."""
    r = [products[..., j].copy() for j in range(8)]
    count = products.shape[0] * products.shape[1]

    def add(a, b):
        charge(work, 'score_additions_attempted', count); budget()
        with np.errstate(over='ignore', invalid='ignore'):
            value = a + b
        charge(work, 'score_additions_completed', count)
        if not np.isfinite(value).all():
            raise ArithmeticError('nonfinite intermediate score bound; interval unresolved')
        return value

    for start in (8, 16, 24, 32, 40):
        for lane in range(8):
            r[lane] = add(r[lane], products[..., start + lane])
    value = add(add(add(r[0], r[1]), add(r[2], r[3])),
                add(add(r[4], r[5]), add(r[6], r[7])))
    return add(np.zeros_like(value), add(value, products[..., 48]))


def score_box(hidden, lower, upper, terminal_scores, work, budget):
    """Numerical lower/upper hull, including signed-zero equivalence for argmax."""
    n = len(hidden)
    if not 0 < n <= MAX_ROWS:
        raise ValueError('bounded complete H rows')
    finite(hidden, (n, 49)); finite(lower, (3, 49)); finite(upper, (3, 49))
    finite(terminal_scores, (n, 3))
    if (np.any(lower > upper) or np.any(abs(hidden) > 1) or not np.all(hidden[:, 48] == 1)
            or np.any(terminal_scores[:, 0] != 0)):
        raise ValueError('original H49, STOP and ordered head box')
    bounds = [np.empty((n, 6)), np.empty((n, 6))]
    for output in bounds:
        output[:, (0, 4, 5)] = terminal_scores
    for start in range(0, n, 256):
        h = hidden[start:start + 256, None, :]
        for side, output in enumerate(bounds):
            charge(work, 'score_bound_contexts_attempted'); budget()
            a, b = (lower, upper) if side == 0 else (upper, lower)
            selected = np.where(h >= 0, a[None, :, :], b[None, :, :])
            words = len(h) * 3 * 49
            charge(work, 'score_products_attempted', words)
            with np.errstate(over='ignore', invalid='ignore'):
                products = h * selected
            charge(work, 'score_products_completed', words)
            if not np.isfinite(products).all():
                raise ArithmeticError('nonfinite product bound; interval unresolved')
            output[start:start + 256, 1:4] = _sum49(products, work, budget)
            charge(work, 'score_bound_contexts_completed')
            charge(work, 'score_bound_rows_completed', len(h))
    if np.any(bounds[0] > bounds[1]):
        raise ArithmeticError('invalid score enclosure')
    return tuple(bounds)


def possible_actions(lower, upper, masks, work, budget):
    n = len(lower); finite(lower, (n, 6)); finite(upper, (n, 6))
    if (not isinstance(masks, np.ndarray) or masks.dtype != np.dtype('bool')
            or masks.shape != (n, 6) or np.any(lower > upper) or not np.all(masks.any(1))):
        raise ValueError('complete legal score enclosure')
    possible = masks.copy()
    for action in range(6):
        for rival in range(6):
            if action == rival:
                continue
            charge(work, 'tie_aware_comparison_rows_attempted', n); budget()
            dominates = lower[:, rival] >= upper[:, action] if rival < action else lower[:, rival] > upper[:, action]
            possible[:, action] &= ~(masks[:, rival] & dominates)
            charge(work, 'tie_aware_comparison_rows_completed', n)
    if not np.all(possible.any(1)):
        raise ArithmeticError('enclosure discarded every legal winner')
    return possible
