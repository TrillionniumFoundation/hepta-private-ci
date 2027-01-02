"""Independent row-marginal interpolation and exact quadratic minimum."""
from fractions import Fraction
from .q_decode import record

PREFIX = "affine_observation_floor_v1.contract."

def add(a, b, budget):
    budget.integer(a)
    budget.integer(b)
    budget.require(max(a.bit_length(), b.bit_length()) + 1 <= 512, "addition prebound")
    return budget.integer(a + b)

def mul(a, b, budget):
    budget.integer(a)
    budget.integer(b)
    budget.require(a.bit_length() + b.bit_length() <= 512, "multiplication prebound")
    return budget.integer(a * b)

def total(values, budget):
    out = 0
    for value in values:
        out = add(out, value, budget)
    return out

def ratio(n, d, budget):
    budget.integer(n)
    budget.integer(d)
    budget.require(d > 0, "reference denominator")
    return Fraction(n, d)

def endpoint(value, n, y, quantum, budget):
    value = record(value, PREFIX + "CountEndpoint", budget)
    b, k = value["belief"], value["kernel"]
    budget.require(type(b) is tuple and len(b) == n, "reference belief shape")
    budget.require(type(k) is tuple and len(k) == n, "reference kernel outer")
    rows = [b]
    for matrix in k:
        budget.require(type(matrix) is tuple and len(matrix) == n, "reference kernel middle")
        for row in matrix:
            budget.require(type(row) is tuple and len(row) == y, "reference kernel inner")
        rows.append(tuple(x for row in matrix for x in row))
    for row in rows:
        budget.require(all(type(x) is int and 0 <= x <= quantum for x in row), "reference counts")
        budget.require(total(row, budget) == quantum, "reference normalization")
    return b, k

def evaluate(b0, k0, b1, k1, p, d, budget):
    n, y = len(b0), len(k0[0][0])
    b = tuple(add(mul(d - p, a, budget), mul(p, c, budget), budget) for a, c in zip(b0, b1))
    # Marginalize next state first, then interpolate each observation row.
    rows0 = tuple(tuple(total((k0[i][j][v] for j in range(n)), budget) for v in range(y))
                  for i in range(n))
    rows1 = tuple(tuple(total((k1[i][j][v] for j in range(n)), budget) for v in range(y))
                  for i in range(n))
    return tuple(total(
        (mul(b[i], add(mul(d - p, rows0[i][v], budget), mul(p, rows1[i][v], budget), budget), budget)
         for i in range(n)), budget) for v in range(y))

def reference(spec, budget):
    spec = record(spec, PREFIX + "FloorRequest", budget)
    q, r, labels = spec["q"], spec["r"], spec["outcome_ids"]
    budget.require(type(q) is int and type(r) is int and 1 <= q <= 61
                   and 0 <= r <= 60 and q + r + 3 <= 64, "reference profile")
    budget.require(type(labels) is tuple and 1 <= len(labels) <= 4, "reference observations")
    base_fields = record(spec["base"], PREFIX + "CountEndpoint", budget)
    n, y, quantum = len(base_fields["belief"]), len(labels), 1 << q
    budget.require(1 <= n <= 4, "reference state count")
    b0, k0 = endpoint(spec["base"], n, y, quantum, budget)
    b1, k1 = endpoint(spec["end"], n, y, quantum, budget)
    nodes = ((0, 1), (1, 4), (1, 2), (3, 4), (1, 1))
    raw = tuple(evaluate(b0, k0, b1, k1, p, d, budget) for p, d in nodes)
    square = mul(quantum, quantum, budget)
    for (_, d), row in zip(nodes, raw):
        budget.require(total(row, budget) == d * d * square, "interpolated full law")
    a, c = raw[0], raw[-1]
    s = tuple(add(add(mid, -old, budget), -new, budget) for old, mid, new in zip(a, raw[2], c))
    minima, kinds, basic, improved = [], [], [], []
    for v in range(y):
        av, cv, sv = a[v], c[v], s[v]
        budget.require(0 <= av <= square and 0 <= cv <= square and 0 <= sv <= 2 * square,
                       "independent Bernstein coefficients")
        for (p, d), row in zip(nodes, raw):
            expected = (d - p) ** 2 * av + p * (d - p) * sv + p ** 2 * cv
            budget.require(row[v] == expected, "full quadratic identity")
        candidates = [ratio(av, square, budget), ratio(cv, square, budget)]
        curvature, vertex = av - sv + cv, 2 * av - sv
        if curvature > 0 and 0 < vertex < 2 * curvature:
            numerator = add(mul(4 * av, curvature, budget), -mul(vertex, vertex, budget), budget)
            denominator = mul(4 * curvature, square, budget)
            candidates.append(ratio(numerator, denominator, budget))
        minimum = min(candidates)
        first = min(av, cv)
        stronger = max(first, min(2 * av, sv, 2 * cv))
        budget.require(ratio(stronger, 2 * square, budget) <= minimum, "all-alpha floor")
        kind = ("CLOSED_SEGMENT_POSITIVE" if av > 0 and cv > 0 else
                "IDENTICALLY_ZERO" if av == cv == raw[2][v] == 0 else
                "BIRTH_AT_LEFT" if av == 0 and cv > 0 else
                "DEATH_AT_RIGHT" if av > 0 and cv == 0 else "INTERIOR_ONLY")
        budget.require((minimum > 0) == (kind == "CLOSED_SEGMENT_POSITIVE"), "closed positivity")
        minima.append(minimum)
        kinds.append(kind)
        basic.append(first)
        improved.append(stronger)
    return {"N": n, "Y": y, "Q": quantum, "a": a, "c": c, "s": s,
            "basic": tuple(basic), "improved": tuple(improved), "kinds": tuple(kinds),
            "minima": tuple(minima), "nodes": nodes, "raw_samples": raw,
            "denominator_exponent": 2 * q + 1}
