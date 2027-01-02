"""Saved Gap22 vertex bounds on one common epsilon simplex."""
from itertools import permutations
from math import comb
from joint_bounded_dag_v1.contract import need
from .contract import Cut
from .points import SCALE, weights


def prepare(epsilon, p, m):
    k = len(p.points[0].face.indices)
    en, ed = m.ratio(epsilon, 512)
    radius = m.op("add", ed, m.op("neg", m.op("mul", k, en)))
    need(radius >= 0, "BUNDLE_RADIUS")
    for ordinal, point in enumerate(p.points):
        face, gap = point.face, point.gap
        m.perform("cut_source", lambda: need(gap.source.weights is face.weights
            and gap.source.epsilon is epsilon and face.indices == p.points[0].face.indices
            and len(gap.vertices) == k, "BUNDLE_CUT_SOURCE"), 16)
        need(m.scaled(gap.radius, ed, 512) == radius, "BUNDLE_RADIUS_LINK")
        need(m.scaled(gap.source.value_lower, SCALE, 260) == point.lower_nodes[-1]
             and m.scaled(gap.source.model_value_upper, SCALE, 260) == point.point.value.hi,
             "BUNDLE_VALUE_LINK")
        for j, axis in enumerate(face.indices):
            lo = m.scaled(gap.source.gradient_lower[j], SCALE, 260)
            hi = m.scaled(gap.source.gradient_upper[j], SCALE, 260)
            need(-SCALE <= lo <= hi <= SCALE
                 and (lo, hi) == (point.point.gradient[axis].lo, point.point.gradient[axis].hi),
                 "BUNDLE_SIGNED_GRADIENT_LINK")
        d = weights(face.weights, k, (1 << k) - 1, (en, ed), m)
        denominator = m.op("mul", m.op("mul", SCALE, d), ed)
        need(denominator.bit_length() <= 896, "BUNDLE_ROW_DENOMINATOR")
        upper = m.scaled(gap.source.model_value_upper, denominator, 260)
        coefficients = []
        for j, vertex in enumerate(gap.vertices):
            m.perform("vertex_record", lambda: need(vertex.index == j
                and all(len(getattr(vertex, name)) == k for name in
                    ("vertex", "directions", "selected_gradient", "products", "cumulative")),
                "BUNDLE_VERTEX_RECORD"), 8)
            value = m.op("add", upper, m.scaled(vertex.cumulative[-1], denominator))
            need(value.bit_length() <= 900 and abs(value) <= m.op("mul", 11, denominator),
                 "BUNDLE_COEFFICIENT")
            coefficients.append(value)
        scalar = m.fraction(min(0, max(coefficients)), denominator)
        need(m.compare(scalar, gap.value_upper) == 0, "BUNDLE_VERTEX_UPPER_LINK")
        p.cuts.append(Cut(ordinal, point, d, denominator,
                          tuple(coefficients), gap.vertices))
    table = {}
    for s in range(1, k + 1):
        signed = []
        for permutation in permutations(range(s)):
            def parity():
                inversions = sum(permutation[i] > permutation[j]
                                 for i in range(s) for j in range(i + 1, s))
                return permutation, -1 if inversions % 2 else 1
            signed.append(m.perform("permutation", parity, s * s + 2))
        table[s] = tuple(signed)
    total = m.perform("basis_count", lambda: sum(comb(k, s) * comb(len(p.cuts), s)
        for s in range(1, min(k, len(p.cuts)) + 1)), 32)
    p.lp_state.update(k=k, radius_numerator=radius, epsilon_denominator=ed,
        total_bases=0 if k == 1 or radius == 0 else total,
        attempted_bases=0, completed_bases=0, best=None,
        permutations=table, status="PREPARED")
