"""Exact post-verification for the previously published 677d occupancy LP."""
import itertools
import math
import warnings
from fractions import Fraction as F

MAX_BITS = 4096


def need(ok, message):
    if not ok:
        raise ValueError(message)


def bounded(value):
    value = F(value)
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= MAX_BITS,
         "exact rational exceeds 4096 bits")
    return value


def pair(value):
    return F(int(value[0]), int(value[1]))


def encode(value):
    if isinstance(value, F):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def row(raw):
    terms = {j: pair((n, d)) for j, n, d in raw["terms"]}
    need(len(terms) == len(raw["terms"]), "duplicate sparse column")
    return {**raw, "terms": terms, "rhs": pair(raw["rhs"])}


def dot(terms, values):
    return bounded(sum((v * values[j] for j, v in terms.items()), F(0)))


def primal_check(equalities, inequalities, values):
    need(len(values) == 360 and all(bounded(v) >= 0 for v in values), "primal nonnegativity")
    need(all(dot(r["terms"], values) == r["rhs"] for r in equalities), "primal equality")
    slacks = [bounded(dot(r["terms"], values) - r["rhs"]) for r in inequalities]
    need(min(slacks) >= 0, "original exact primal inequality")
    return slacks


def dual_check(equalities, inequalities, costs, y, lam):
    """Independent column traversal; does not trust the repair's accumulated vector."""
    need(len(y) == len(equalities) and len(lam) == len(inequalities), "dual dimensions")
    need(all(bounded(v) >= 0 for v in lam), "negative inequality multiplier")
    for value in y:
        bounded(value)
    slack = []
    for j in range(360):
        lhs = sum((r["terms"].get(j, F(0)) * v for r, v in zip(equalities, y)), F(0))
        lhs += sum((r["terms"].get(j, F(0)) * v for r, v in zip(inequalities, lam)), F(0))
        slack.append(bounded(costs[j] - lhs))
    need(min(slack) >= 0, "original exact dual column")
    lower = bounded(sum((r["rhs"] * v for r, v in zip(equalities, y)), F(0))
                    + sum((r["rhs"] * v for r, v in zip(inequalities, lam)), F(0)))
    return lower, slack


def repair_dual(equalities, inequalities, costs, y, lam, flows):
    lhs, changes = [F(0)] * 360, []
    for rows, weights in ((equalities, y), (inequalities, lam)):
        for r, weight in zip(rows, weights):
            for j, coefficient in r["terms"].items():
                lhs[j] = bounded(lhs[j] + coefficient * weight)
    before = bounded(sum((r["rhs"] * v for r, v in zip(equalities, y)), F(0))
                     + sum((r["rhs"] * v for r, v in zip(inequalities, lam)), F(0)))
    for c in range(8):
        for h in (*range(1, 9), 0):
            index = flows[c, h]
            columns = range(45 * c + 5 * h, 45 * c + 5 * h + 5)
            delta = max(F(0), *(lhs[j] - costs[j] for j in columns))
            y[index] = bounded(y[index] - delta)
            for j, coefficient in equalities[index]["terms"].items():
                lhs[j] = bounded(lhs[j] - delta * coefficient)
            changes.append({"context": c, "node": h, "row": index, "decrease": delta})
    lower, slack = dual_check(equalities, inequalities, costs, y, lam)
    loss = sum((r["decrease"] for r in changes if r["node"] == 0), F(0))
    need(before - lower == loss, "dual repair objective accounting")
    return {"y": y, "lambda": lam, "cost_lower": lower, "column_slacks": slack,
            "pre_repair_objective": before, "root_objective_loss": loss, "repairs": changes}


def scale_quality(equalities, inequalities, flows):
    scaled, transforms = [], []
    for r in inequalities:
        terms, rhs, indices = dict(r["terms"]), r["rhs"], []
        if r["kind"] == "quality":
            indices = [flows[r["context"], h] for h in range(9)]
            for index in indices:
                for j, value in equalities[index]["terms"].items():
                    terms[j] = terms.get(j, F(0)) - value
                rhs -= equalities[index]["rhs"]
        magnitude = max(abs(rhs), *(abs(v) for v in terms.values()))
        scale = F(1)
        while magnitude and magnitude * scale < F(1, 2):
            scale *= 2
        while magnitude * scale > 1:
            scale /= 2
        scaled.append({**r, "terms": {j: bounded(v * scale) for j, v in terms.items() if v},
                       "rhs": bounded(rhs * scale)})
        transforms.append((scale, indices))
    return scaled, transforms


def propose(equalities, scaled, costs, transforms, options):
    from scipy.optimize import linprog
    dense = lambda rows: [[float(r["terms"].get(j, 0)) for j in range(360)] for r in rows]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = linprog([float(v) for v in costs],
                         A_ub=[[-v for v in r] for r in dense(scaled)],
                         b_ub=[-float(r["rhs"]) for r in scaled], A_eq=dense(equalities),
                         b_eq=[float(r["rhs"]) for r in equalities], bounds=(0, None),
                         method="highs-ds", options=options)
    raw_y, raw_lam = result.eqlin.marginals, result.ineqlin.marginals
    usable = (raw_y is not None and raw_lam is not None
              and all(math.isfinite(float(v)) for v in itertools.chain(raw_y, raw_lam)))
    y, lam = [F(0)] * len(equalities), [F(0)] * len(scaled)
    if usable:
        y = [F(float(v)) for v in raw_y]
        for i, ((scale, indices), value) in enumerate(zip(transforms, raw_lam)):
            lam[i] = bounded(scale * max(F(0), -F(float(value))))
            for index in indices:
                y[index] = bounded(y[index] - lam[i])
    x = None if result.x is None else [float(v) for v in result.x]
    if x is not None and not all(math.isfinite(v) for v in x):
        x = None
    report = {"status": int(result.status), "success": bool(result.success),
              "message": str(result.message), "iterations": int(result.nit or 0),
              "warnings": [str(w.message) for w in caught], "usable_dual_proposal": usable,
              "x_hex": None if x is None else [v.hex() for v in x],
              "y_hex": None if raw_y is None else [float(v).hex() for v in raw_y],
              "inequality_marginals_hex": None if raw_lam is None else [float(v).hex() for v in raw_lam],
              "float_optimum_is_not_a_dual_bound": True}
    return y, lam, x, report


def reconstruct(equalities, inequalities, scaled, x):
    """One frozen active-set proposal, exact RREF; rejection never relaxes a floor."""
    need(x is not None, "no finite primal proposal")
    active = [i for i, r in enumerate(scaled)
              if abs(sum(float(v) * x[j] for j, v in r["terms"].items()) - float(r["rhs"])) <= 1e-8]
    selected = equalities + [inequalities[i] for i in active]
    values, ranks = [], []
    for c in range(8):
        base = 45 * c
        rows = [r for r in selected if r["terms"] and min(r["terms"]) // 45 == c]
        need(all(all(base <= j < base + 45 for j in r["terms"]) for r in rows), "block recovery only")
        matrix = [[r["terms"].get(base + j, F(0)) for j in range(45)] + [r["rhs"]] for r in rows]
        pivots, rank = [], 0
        for column in range(45):
            pivot = next((i for i in range(rank, len(matrix)) if matrix[i][column]), None)
            if pivot is None:
                continue
            matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
            divisor = matrix[rank][column]
            matrix[rank] = [bounded(v / divisor) for v in matrix[rank]]
            for i, r in enumerate(matrix):
                if i != rank and r[column]:
                    factor = r[column]
                    matrix[i] = [bounded(a - factor * b) for a, b in zip(r, matrix[rank])]
            pivots.append(column)
            rank += 1
        need(all(any(r[:45]) or not r[45] for r in matrix), "inconsistent proposed active set")
        block = [F(v) for v in x[base:base + 45]]
        for i, column in reversed(list(enumerate(pivots))):
            block[column] = bounded(matrix[i][45] - sum(
                (matrix[i][j] * block[j] for j in range(45) if j != column), F(0)))
        values.extend(block)
        ranks.append(rank)
    slacks = primal_check(equalities, inequalities, values)
    return {"values": values, "active_inequalities": active, "block_ranks": ranks, "slacks": slacks}


def round_d16(values, equalities, inequalities):
    counts = []
    for start in range(0, 360, 5):
        reach = sum(values[start:start + 5], F(0))
        quota = [16 * v / reach for v in values[start:start + 5]]
        k = [v.numerator // v.denominator for v in quota]
        order = sorted(range(5), key=lambda j: (-(quota[j] - k[j]), j))
        for j in order[:16 - sum(k)]:
            k[j] += 1
        need(min(k) >= 1 and sum(k) == 16, "rounded D16 menu")
        counts.append(k)
    rounded = []
    for c in range(8):
        for h in range(9):
            reach = F(1) if h == 0 else F(counts[9 * c][(h - 1) // 2], 32)
            rounded.extend(reach * F(k, 16) for k in counts[9 * c + h])
    slacks = primal_check(equalities, inequalities, rounded)
    return {"counts": counts, "values": rounded, "slacks": slacks, "nn_realization_claimed": False}


def independent_controls(equalities, inequalities, costs, flows):
    rows = []
    for cut in itertools.combinations(range(1, 16), 4):
        endpoints = (0, *cut, 16)
        rows.append(tuple(endpoints[i + 1] - endpoints[i] for i in range(5)))
    first = lambda k: 1 - F(k[0], 32)
    second = lambda k: 1 - F(k[1], 32)
    separate = (min(map(first, rows)) + min(map(second, rows))) / 2
    shared = min((first(k) + second(k)) / 2 for k in rows)
    restricted = [k for k in rows if k[0] >= 12]
    constrained_separate = (min(map(first, restricted)) + min(map(second, restricted))) / 2
    constrained_shared = min((first(k) + second(k)) / 2 for k in restricted)
    need(len(rows) == 1365 and separate == F(5, 8) and shared == F(51, 64), "analytic alias fixture")
    need(constrained_separate == constrained_shared == F(51, 64), "floor reverses local-conflict inference")
    rejected = []
    for kind in ("negative_lambda", "root_column_violation"):
        y, lam = [F(0)] * len(equalities), [F(0)] * len(inequalities)
        if kind == "negative_lambda":
            lam[0] = F(-1)
        else:
            y[flows[0, 0]] = F(1)
        try:
            dual_check(equalities, inequalities, costs, y, lam)
        except ValueError:
            rejected.append(kind)
    need(len(rejected) == 2, "corrupt dual_bound was accepted")
    return {"positive_D16_tables": len(rows), "separate": separate, "shared": shared,
            "same_counts_distinct_inputs_do_not_require_alias": True,
            "floor_constrained_separate": constrained_separate, "floor_constrained_shared": constrained_shared,
            "rejected_dual_bounds": rejected}
