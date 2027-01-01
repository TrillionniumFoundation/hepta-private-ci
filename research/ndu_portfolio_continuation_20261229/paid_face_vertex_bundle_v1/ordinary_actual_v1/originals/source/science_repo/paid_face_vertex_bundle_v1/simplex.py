"""All support/active-cut bases, with signed integer cofactors and no LP library."""
from itertools import combinations
from joint_bounded_dag_v1.contract import need
from .meter import Meter


def basis(support, active, p, m, record):
    s = len(support)
    m.perform("basis_metadata", lambda: None, 32)
    matrix = []
    for i in active:
        row = p.cuts[i]
        matrix.append(tuple(row.coefficients[j] for j in support)
                      + (m.op("neg", row.denominator),))
    record["matrix"] = m.perform("matrix", lambda: tuple(matrix), s * (s + 1))
    cofactors = record["cofactors"]
    for column in range(s + 1):
        minor = m.perform("minor", lambda: tuple(
            tuple(row[j] for j in range(s + 1) if j != column)
            for row in matrix), s * s)
        part = dict(column=column, matrix=minor, term_index=0, subtotal=0, product=None)
        record["minor"] = part
        for permutation, sign in p.lp_state["permutations"][s]:
            product = sign
            part["permutation"] = permutation
            for i in range(s):
                product = m.op("mul", product, minor[i][permutation[i]])
                part["product"] = product
            part["subtotal"] = m.op("add", part["subtotal"], product)
            part["term_index"] += 1
        value = part["subtotal"] if column % 2 == 0 else m.op("neg", part["subtotal"])
        cofactors.append(value)
    denominator = 0
    for value in cofactors[:-1]:
        denominator = m.op("add", denominator, value)
    record["raw_denominator"] = denominator
    if denominator == 0:
        record["status"] = "SINGULAR"
        return
    numerators = tuple(cofactors)
    if denominator < 0:
        denominator = m.op("neg", denominator)
        numerators = tuple(m.op("neg", x) for x in numerators)
    record["denominator"], record["numerators"] = denominator, numerators
    need(denominator.bit_length() <= 3607
         and all(x.bit_length() <= 3605 for x in numerators), "BUNDLE_COFACTOR_BITS")
    total = 0
    for value in numerators[:-1]:
        if value < 0:
            record["status"] = "NEGATIVE_WEIGHT"
            return
        total = m.op("add", total, value)
    need(total == denominator, "BUNDLE_BARYCENTRIC_SUM")
    for i, row in enumerate(p.cuts):
        left = 0
        for j, value in zip(support, numerators[:-1]):
            left = m.op("add", left, m.op("mul", row.coefficients[j], value))
        right = m.op("mul", row.denominator, numerators[-1])
        comparison = m.op("cmp", right, left)
        record["row_checks"].append((i, right, left, comparison))
        if comparison > 0:
            record["status"] = "CUT_VIOLATION"
            return
    record["status"] = "FEASIBLE"
    best = p.lp_state["best"]
    if best is None or m.op("cmp",
            m.op("mul", numerators[-1], best["denominator"]),
            m.op("mul", best["numerators"][-1], denominator)) > 0:
        p.lp_state["best"] = record


def enumerate_bases(work, p):
    state, count = p.lp_state, len(p.cuts)
    state["status"] = "ENUMERATING"
    for size in range(1, min(state["k"], count) + 1):
        for support in combinations(range(state["k"]), size):
            for active in combinations(range(count), size):
                record = dict(support=support, active=active, cofactors=[],
                              minor=None, row_checks=[], status="ENTERED")
                p.basis_records.append(record)
                state["attempted_bases"] += 1
                m = Meter(work, p, "basis")
                basis(support, active, p, m, record)
                m.finish()
                state["completed_bases"] += 1
    need(state["completed_bases"] == state["total_bases"]
         and state["best"] is not None, "BUNDLE_INCOMPLETE_ENUMERATION")
    work.check()
    state["status"] = "EXHAUSTED"


def finish_lp(epsilon, p, m):
    state, k = p.lp_state, p.lp_state["k"]
    if state["total_bases"] == 0:
        state["status"] = "SINGLETON"
        upper = p.points[0].gap.source.model_value_upper
        for point in p.points[1:]:
            candidate = point.gap.source.model_value_upper
            if m.compare(candidate, upper) < 0:
                upper = candidate
        n, d = m.ratio(upper, 260)
        numerators = (d,) + (0,) * (k - 1)
        support = (0,)
    else:
        need(state["status"] == "EXHAUSTED", "BUNDLE_LP_NOT_COMPLETE")
        chosen = state["best"]
        n, d = chosen["numerators"][-1], chosen["denominator"]
        support = chosen["support"]
        full = [0] * k
        for axis, value in zip(support, chosen["numerators"][:-1]):
            full[axis] = value
        numerators = tuple(full)
    raw = m.fraction(n, d)
    upper = m.fraction(min(0, n), d)
    need(m.compare(upper, p.scalar_upper) <= 0, "BUNDLE_NOT_DOMINATING")
    from .points import SCALE
    gap_n = m.op("add", m.op("mul", min(0, n), SCALE),
                 m.op("neg", m.op("mul", p.lower_units, d)))
    need(gap_n >= 0, "BUNDLE_REVERSED_BOUND")
    gap = m.fraction(gap_n, m.op("mul", d, SCALE))
    en, ed = m.ratio(epsilon, 512)
    mapped = tuple(m.fraction(m.op("add", m.op("mul", en, d),
        m.op("mul", state["radius_numerator"], x)), m.op("mul", ed, d))
        for x in numerators)
    p.completed_lp_upper = upper
    witness = dict(support=support, barycentric_numerators=numerators,
        denominator=d, weights=mapped, basis=state["best"],
        original_query_admission=None, is_evaluated_point=False)
    state["witness"] = witness
    return raw, upper, gap, witness
