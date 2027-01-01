"""SOURCE_ONLY bounded integer qualification menu; no model, HIA or cloud execution."""
from itertools import product


def run(journal):
    import integer_affine_reference as r
    journal.update(division=[], words=[], rounding=[], simplex=[], probability=[],
                   discount=[], joint=[], action_corners=[], choice=[], refusals=[])
    divisors = tuple(range(1, 18))
    pairs = [(n, d) for n in range(-129, 130) for d in divisors]
    pairs += [(n, d) for n in (r.I64_MIN, r.I64_MIN + 1, -1, 0, 1, r.I64_MAX)
              for d in (1, 2, 3, 17, (1 << 31) - 1, r.I64_MAX)]
    for n, d in pairs:
        row = [str(n), str(d)]
        journal["division"].append(row)
        q, rem = r.trunc_divmod64(n, d)
        lo, hi = r.floor_div64(n, d), r.ceil_div64(n, d)
        assert n == q * d + rem and abs(rem) < d
        assert rem == 0 or (rem < 0) == (n < 0)
        assert (lo, hi) == (n // d, -((-n) // d))
        row += [str(q), str(rem), str(lo), str(hi)]
    values = (r.I64_MIN, r.I64_MIN + 1, -(1 << 62), -2, -1, 0, 1, 2,
              1 << 62, r.I64_MAX - 1, r.I64_MAX)
    for a, b in product(values, repeat=2):
        for name, function, expected in (("add", r.add64, a + b),
                                         ("sub", r.sub64, a - b),
                                         ("mul", r.mul64, a * b)):
            row = [name, str(a), str(b), str(expected)]
            journal["words"].append(row)
            try:
                observed = function(a, b)
            except ValueError:
                assert not r.I64_MIN <= expected <= r.I64_MAX
                row.append("REFUSED_BEFORE_OVERFLOW")
            else:
                assert r.I64_MIN <= expected <= r.I64_MAX and observed == expected
                row.append(str(observed))
    for n in range(-17, 18):
        for d in range(1, 10):
            for scale in (1, 2, 4, 16):
                row = [n, d, scale]
                journal["rounding"].append(row)
                actual = r.outward_band((n, d), (n + 1, d), scale, "value")
                assert actual == ((n * scale) // d, -((-(n + 1) * scale) // d))
                row += list(actual)
    for dimension in range(1, 5):
        for scale in (1, 2, 4, 8):
            for trial in range(8):
                center = [0] * dimension
                for unit in range(scale):
                    center[(3 * unit + trial) % dimension] += 1
                boxes = tuple((max(0, p - (i + trial) % 3),
                               min(scale, p + (2 * i + trial) % 3))
                              for i, p in enumerate(center))
                coefficients = tuple((7 * trial + 11 * i + scale) % 31 - 15
                                     for i in range(dimension))
                feasible = []
                for prefix in product(range(scale + 1), repeat=dimension - 1):
                    point = prefix + (scale - sum(prefix),)
                    if all(lo <= x <= hi for x, (lo, hi) in zip(point, boxes)):
                        feasible.append(point)
                vertices = set()
                for free in range(dimension):
                    fixed = [i for i in range(dimension) if i != free]
                    for endpoints in product((0, 1), repeat=dimension - 1):
                        point = [0] * dimension
                        for index, end in zip(fixed, endpoints):
                            point[index] = boxes[index][end]
                        point[free] = scale - sum(point)
                        if all(lo <= x <= hi for x, (lo, hi) in zip(point, boxes)):
                            vertices.add(tuple(point))
                scores = [sum(p * c for p, c in zip(point, coefficients)) for point in feasible]
                vertex_scores = [sum(p * c for p, c in zip(point, coefficients)) for point in vertices]
                row = {"n": dimension, "S": scale, "trial": trial, "boxes": boxes,
                       "coefficients": coefficients, "feasible_grid": len(feasible),
                       "vertices": len(vertices)}
                journal["simplex"].append(row)
                assert feasible and vertices and (min(scores), max(scores)) == (
                    min(vertex_scores), max(vertex_scores))
                low = r.lp_extreme(boxes, coefficients, scale, "minimum")
                high = r.lp_extreme(boxes, coefficients, scale, "maximum")
                assert (low[1], high[1]) == (min(scores), max(scores))
                assert low[2] in vertices and high[2] in vertices
                assert low[0] == low[1] // scale and high[0] == -((-high[1]) // scale)
                row.update(minimum=low, maximum=high)
    for denominator in (3, 5, 7, 12):
        for numerator in range(denominator + 1):
            for scale in (1, 2, 4, 8):
                boxes = tuple(r.outward_band((n, denominator), (n, denominator),
                                             scale, "probability")
                              for n in (numerator, denominator - numerator))
                r.probability_box(boxes, scale)
                low = r.lp_extreme(boxes, (-3, 7), scale, "minimum")[0]
                high = r.lp_extreme(boxes, (-3, 7), scale, "maximum")[0]
                truth_numerator = -3 * numerator + 7 * (denominator - numerator)
                assert low * denominator <= truth_numerator <= high * denominator
                for n, (lo, hi) in zip((numerator, denominator - numerator), boxes):
                    assert lo * denominator <= scale * n <= hi * denominator
                journal["probability"].append([numerator, denominator, scale, boxes, low, high])
    for scale in (1, 2, 4, 8):
        for dl in sorted({0, scale // 2, scale}):
            for du in sorted({dl, scale}):
                for vl, vu in ((-9, -4), (-1, 1), (0, 3), (2, 7)):
                    actual = r.discounted_band((dl, du), (vl, vu), scale)
                    products = [d * v for d, v in product((dl, du), (vl, vu))]
                    assert actual == (min(products) // scale, -((-max(products)) // scale))
                    journal["discount"].append([scale, dl, du, vl, vu, actual])
    assert r.discounted_band((1, 3), (-8, -4), 4) == (-6, -1)
    for scale, flow, base, gain in product((4, 16), (-2, 0, 3), (-9, -1, 2), (0, 1, 4)):
        actual = r.joint_coefficient(flow, (scale // 4, scale), base, gain, scale)
        expected = flow + min((scale // 4) * (base + gain), scale * (base + gain)) // scale
        assert actual == expected
        journal["joint"].append([scale, flow, base, gain, actual])
    scale, boxes = 8, ((2, 4), (4, 6))
    flows, discounts, continuations = ((-2, 1), (0, 3)), ((2, 8), (4, 6)), ((-7, -3), (2, 5))
    interval, _, _ = r.action_band(boxes, flows, discounts, continuations, scale)
    for p0 in range(2, 5):
        weights = (p0, scale - p0)
        for flow, discount, continuation in product(product(*flows), product(*discounts),
                                                   product(*continuations)):
            exact_numerator = sum(p * (f * scale + d * v)
                                  for p, f, d, v in zip(weights, flow, discount, continuation))
            assert interval[0] * scale * scale <= exact_numerator <= interval[1] * scale * scale
            journal["action_corners"].append([weights, flow, discount, continuation, exact_numerator])
    for bounds, baseline, expected in ((((2, 4), (5, 8)), 0, (1, 1)),
                                        (((2, 4), (4, 7)), 0, (0, 0)),
                                        (((5, 5), (2, 2), (5, 5)), 1, (0, 3))):
        assert r.safe_choice(bounds, baseline) == expected
        journal["choice"].append([bounds, baseline, expected])
    assert r.history_magnitude_cap(32, 1 << 30, 1 << 28) == 9 * (1 << 30)
    rejected = [
        ("bool_word", lambda: r.word(True)), ("float_word", lambda: r.word(1.0)),
        ("wide_word", lambda: r.word(1 << 63)), ("zero_divisor", lambda: r.floor_div64(1, 0)),
        ("negative_divisor", lambda: r.ceil_div64(1, -1)), ("nonpower_scale", lambda: r.scale_word(3)),
        ("large_scale", lambda: r.scale_word(1 << 21)), ("empty_box", lambda: r.probability_box((), 4)),
        ("infeasible_low", lambda: r.probability_box(((3, 4), (3, 4)), 4)),
        ("infeasible_high", lambda: r.probability_box(((0, 1), (0, 1)), 4)),
        ("negative_discount", lambda: r.discounted_band((-1, 4), (-2, 3), 4)),
        ("wide_ratio", lambda: r.outward_band((1 << 31, 1), (1 << 31, 1), 4, "value")),
        ("unordered_ratio", lambda: r.outward_band((2, 3), (1, 2), 4, "value")),
        ("scaled_value_cap", lambda: r.outward_band((1 << 30, 1), (1 << 30, 1), 1 << 20, "value")),
        ("large_coefficient", lambda: r.lp_extreme(((4, 4),), (r.COEFFICIENT_MAX + 1,), 4, "minimum")),
        ("large_history", lambda: r.history_magnitude_cap(33, 0, 1)),
        ("history_value_overflow", lambda: r.history_magnitude_cap(32, r.VALUE_MAX, 1)),
    ]
    for name, function in rejected:
        try:
            function()
        except ValueError as error:
            journal["refusals"].append([name, str(error)])
        else:
            raise AssertionError("invalid profile admitted: " + name)
    return {name: len(rows) for name, rows in journal.items()}
