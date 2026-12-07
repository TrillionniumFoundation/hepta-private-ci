"""Independent integer/rational verifier; imports no NumPy, SciPy or model code."""
import argparse
import collections
import functools
import hashlib
import json
import resource
import time
import traceback
from fractions import Fraction as F
from pathlib import Path

import contract as C

S = 1 << C.PRECISION
STATS = collections.Counter()
START = time.monotonic()
MOMENTS = []


class Budget(Exception):
    pass


class EnclosureFailure(Exception):
    pass


def budget():
    if time.monotonic() - START > C.VERIFY_SECONDS:
        raise Budget("verifier wall cap")
    if STATS["norm_row_terms"] > C.MAX_NORM_TERMS:
        raise Budget("norm-row-term cap")


def integer(value):
    bits = abs(value).bit_length()
    STATS["max_integer_bits"] = max(STATS["max_integer_bits"], bits)
    if bits > C.MAX_INTEGER_BITS:
        raise Budget("integer bit cap")
    return value


def fraction(value):
    value = F(value)
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    STATS["max_fraction_bits"] = max(STATS["max_fraction_bits"], bits)
    if bits > C.MAX_FRACTION_BITS:
        raise Budget("rational Taylor bit cap")
    return value


def ceil_div(n, d):
    if d <= 0:
        raise EnclosureFailure("division denominator not strictly positive")
    return -((-n) // d)


class I:
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi):
        self.lo, self.hi = integer(lo), integer(hi)
        if lo > hi:
            raise ArithmeticError("empty interval")

    @staticmethod
    def point(value):
        if not isinstance(value, (int, F)):
            raise TypeError("proof kernel refuses floating-point constants")
        value = fraction(value)
        # Exact Taylor rationals have much larger denominators than an interval
        # endpoint. Bound that temporary under the separate rational bit cap.
        numerator = value.numerator * S
        bits = abs(numerator).bit_length()
        STATS["max_rational_scaling_bits"] = max(STATS["max_rational_scaling_bits"], bits)
        if bits > C.MAX_FRACTION_BITS + C.PRECISION:
            raise Budget("rational-to-dyadic scaling cap")
        return I(numerator // value.denominator, ceil_div(numerator, value.denominator))

    def __add__(self, other):
        STATS["interval_adds"] += 1
        other = other if isinstance(other, I) else I.point(other)
        return I(self.lo + other.lo, self.hi + other.hi)

    __radd__ = __add__

    def __neg__(self):
        return I(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + -(other if isinstance(other, I) else I.point(other))

    def __mul__(self, other):
        STATS["interval_multiplies"] += 1
        other = other if isinstance(other, I) else I.point(other)
        products = [integer(a * b) for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return I(min(products) // S, ceil_div(max(products), S))

    __rmul__ = __mul__

    def __truediv__(self, other):
        STATS["interval_divisions"] += 1
        other = other if isinstance(other, I) else I.point(other)
        if other.lo <= 0:
            raise EnclosureFailure("denominator lower bound is not positive")
        numerators = [integer(v * S) for v in (self.lo, self.hi)]
        return I(min(n // d for n in numerators for d in (other.lo, other.hi)),
                 max(ceil_div(n, d) for n in numerators for d in (other.lo, other.hi)))

    def restrict(self, lower, upper):
        lower, upper = I.point(lower), I.point(upper)
        return I(max(self.lo, lower.lo), min(self.hi, upper.hi))

    def abs_bounds(self):
        lower = 0 if self.lo <= 0 <= self.hi else min(abs(self.lo), abs(self.hi))
        return lower, max(abs(self.lo), abs(self.hi))

    def square(self):
        lo, hi = self.abs_bounds()
        return I(integer(lo * lo) // S, ceil_div(integer(hi * hi), S))

    def encoded(self):
        return [str(self.lo), str(self.hi)]


ZERO, ONE = I.point(0), I.point(1)


@functools.lru_cache(maxsize=None)
def moments(z):
    """Enclose exp(z), integral exp(tz), and integral t exp(tz), t in [0,1]."""
    STATS["moment_endpoints"] += 1
    if STATS["moment_endpoints"] > C.MAX_MOMENTS:
        raise Budget("moment endpoint cap")
    budget()
    original, small, doublings = z, fraction(z), 0
    while abs(small) > F(1, 2):
        small = fraction(small / 2)
        doublings += 1
        if doublings > C.MAX_DOUBLINGS:
            raise Budget("Taylor scaling cap")
    term, exponential, i0, i1 = F(1), F(0), F(0), F(0)
    for k in range(C.TAYLOR_ORDER + 1):
        exponential = fraction(exponential + term)
        i0 = fraction(i0 + term / (k + 1))
        i1 = fraction(i1 + term / (k + 2))
        term = fraction(term * small / (k + 1))
        STATS["taylor_terms"] += 1
    tail = fraction(abs(term) / (1 - abs(small) / (C.TAYLOR_ORDER + 2)))

    def enclosed(center, error):
        lo, hi = fraction(center - error), fraction(center + error)
        return I(I.point(lo).lo, I.point(hi).hi)

    e = enclosed(exponential, tail)
    a = enclosed(i0, fraction(tail / (C.TAYLOR_ORDER + 2)))
    b = enclosed(i1, fraction(tail / (C.TAYLOR_ORDER + 3)))
    if min(e.lo, a.lo, b.lo) <= 0:
        raise EnclosureFailure("positive moment lower bound unresolved")
    for _ in range(doublings):
        # All right-hand sides use the old exp/I0/I1 intervals.
        b, a, e = (e * a + (e + 1) * b) / 4, (e + 1) * a / 2, e * e
        STATS["moment_doublings"] += 1
    MOMENTS.append({"z": C.ratio(original), "doublings": doublings,
                    "exp": e.encoded(), "I0": a.encoded(), "I1": b.encoded()})
    return e, a, b


def bernoulli(z):
    _, a0, b0 = moments(F(z.lo, S))
    _, a1, b1 = moments(F(z.hi, S))
    i0, i1 = I(a0.lo, a1.hi), I(b0.lo, b1.hi)
    # I0 and I1 are increasing; B'= -I1/I0^2, with B' in [-1,0].
    return ONE / i0, (-(i1 / (i0 * i0))).restrict(-1, 0)


def geometry(left, right, physical, force, reset):
    STATS["geometry_evaluations"] += 1
    if STATS["geometry_evaluations"] > C.MAX_GEOMETRIES:
        raise Budget("shared geometry cap")
    budget()
    drive = I(I.point(left).lo, I.point(right).hi)
    dt, diffusion, dx, top = (physical[k] for k in ("dt", "diffusion", "dx", "top"))
    scale, kappa = I.point(diffusion / dx**2), I.point(diffusion / (dx * top))
    up, down, upp, downp = [], [], [], []
    for f in force:
        pe = I.point((physical["reference"] - f) * dx / diffusion) - drive * I.point(dx / top)
        bu, bpu = bernoulli(-pe)
        bd, bpd = bernoulli(pe)
        up.append(scale * bu)
        down.append(scale * bd)
        upp.append(kappa * bpu)
        downp.append(-(kappa * bpd))
    up[-1], upp[-1] = ZERO, ZERO
    h = I.point(dt)
    diagonal = [ONE + h * (up[i] + down[i]) for i in range(26)]
    lower, upper = [-h * up[i] for i in range(25)], [-h * down[i + 1] for i in range(25)]
    factors, pivots = [], [diagonal[0]]
    if pivots[0].lo <= 0:
        raise EnclosureFailure("Thomas pivot 0 unresolved")
    for i in range(1, 26):
        factor = lower[i - 1] / pivots[-1]
        pivot = diagonal[i] - factor * upper[i - 1]
        if pivot.lo <= 0:
            raise EnclosureFailure(f"Thomas pivot {i} unresolved")
        factors.append(factor)
        pivots.append(pivot)
    r = [[ZERO for _ in range(26)] for _ in range(26)]
    for column in range(26):
        rhs = [ONE if row == column else ZERO for row in range(26)]
        for row in range(1, 26):
            rhs[row] = rhs[row] - factors[row - 1] * rhs[row - 1]
        rhs[-1] = rhs[-1] / pivots[-1]
        for row in range(24, -1, -1):
            rhs[row] = (rhs[row] - upper[row] * rhs[row + 1]) / pivots[row]
        for row in range(26):
            r[row][column] = rhs[row].restrict(0, 1)
    qpr = [[ZERO for _ in range(26)] for _ in range(26)]
    for row in range(26):
        for column in range(26):
            value = -(upp[row] + downp[row]) * r[row][column]
            if row:
                value = value + upp[row - 1] * r[row - 1][column]
            if row < 25:
                value = value + downp[row + 1] * r[row + 1][column]
            qpr[row][column] = value
    rp = [[h * sum((r[row][k] * qpr[k][column] for k in range(26)), ZERO)
           for column in range(26)] for row in range(26)]
    a, ap = ([[ZERO for _ in range(28)] for _ in range(28)] for _ in range(2))
    for row in range(26):
        a[row][:26], ap[row][:26] = r[row], rp[row]
        a[row][26] = I.point(reset[row])
    a[26][27] = ONE
    for column in range(26):
        a[27][column] = (h * down[0] * r[0][column]).restrict(0, 1)
        ap[27][column] = h * (downp[0] * r[0][column] + down[0] * rp[0][column])
    for column in range(28):
        mass, tangent = sum((row[column] for row in a), ZERO), sum((row[column] for row in ap), ZERO)
        if not (mass.lo <= S <= mass.hi and tangent.lo <= 0 <= tangent.hi):
            raise ArithmeticError("computed enclosure excludes exact mass/tangent identity")
        STATS["mass_enclosure_checks"] += 2
    gain = (ONE - (drive / 30).square()).restrict(0, 1)
    return a, ap, gain, [p.encoded() for p in pivots]


def geometry_receipt(stream, left, right, a, ap, gain, pivots):
    encoded = [[[v.encoded() for v in row] for row in matrix] for matrix in (a, ap)]
    data = json.dumps(encoded, separators=(",", ":")).encode()
    C.log_line(stream, {"left": C.ratio(left), "right": C.ratio(right),
                       "matrix_interval_sha256": hashlib.sha256(data).hexdigest(),
                       "positive_pivot_intervals": pivots, "g": gain.encoded()})


def project(a, ap, order):
    pa, pap, row, derivative = [], [], [ZERO] * 28, [ZERO] * 28
    for index in order[:-1]:
        row = [row[j] + a[index][j] for j in range(28)]
        derivative = [derivative[j] + ap[index][j] for j in range(28)]
        pa.append(row)
        pap.append(derivative)
    base = [[row[order[j]] - row[order[j + 1]] for j in range(27)] for row in pa]
    return base, pap


def column_bound(base, vectors, gain, differences, weights, column):
    budget()
    if STATS["norm_row_terms"] + 27 > C.MAX_NORM_TERMS:
        raise Budget("norm-row-term cap")
    STATS["norm_row_terms"] += 27
    low, high = 0, 0
    for row in range(27):
        value = base[row][column] + gain * vectors[row] * differences[column]
        a, b = value.abs_bounds()
        low = integer(low + integer(weights[row] * a))
        high = integer(high + integer(weights[row] * b))
    return low, high


def above_target(bound, weight):
    return integer(bound * C.CERT_Q.denominator) > integer(C.CERT_Q.numerator * weight * S)


def encoded_norm(low, high, weight):
    return {"lower": C.ratio(F(low, S * weight)), "upper": C.ratio(F(high, S * weight))}


def verify_box(base, pap, gain, differences, weights):
    worst = F(0)
    hull = [I(min(x.lo for x in row), max(x.hi for x in row)) for row in pap]
    for column in range(27):
        _, high = column_bound(base, hull, gain, differences, weights, column)
        if above_target(high, weights[column]):
            break
        worst = max(worst, F(high, S * weights[column]))
    else:
        return True, {"method": "state_component_hull", "norm_upper": C.ratio(worst)}
    worst = F(0)
    for vertex in range(28):
        vector = [row[vertex] for row in pap]
        for column in range(27):
            low, high = column_bound(base, vector, gain, differences, weights, column)
            if above_target(high, weights[column]):
                return False, {"method": "simplex_vertices", "first_unresolved_vertex": vertex,
                               "first_unresolved_column": column, **encoded_norm(low, high, weights[column])}
            worst = max(worst, F(high, S * weights[column]))
    return True, {"method": "simplex_vertices", "norm_upper": C.ratio(worst)}


def exact_guards():
    # Exact rational oracle covers signs, outward division, and zero-crossing square.
    values = [F(-7, 3), F(-1, 5), F(0), F(2, 7), F(5, 2)]
    for x in values:
        for y in values:
            for actual, enclosed in ((x + y, I.point(x) + I.point(y)),
                                     (x * y, I.point(x) * I.point(y))):
                C.require(F(enclosed.lo, S) <= actual <= F(enclosed.hi, S), "exact arithmetic guard")
                STATS["exact_kernel_guards"] += 1
            if y > 0:
                enclosed = I.point(x) / I.point(y)
                C.require(F(enclosed.lo, S) <= x / y <= F(enclosed.hi, S), "exact division guard")
                STATS["exact_kernel_guards"] += 1
    squared = I(-2 * S, 3 * S).square()
    C.require(squared.lo == 0 and squared.hi == 9 * S, "zero-crossing square guard")
    STATS["exact_kernel_guards"] += 1
    for actual, enclosed in zip((F(1), F(1), F(1, 2)), moments(F(0))):
        C.require(F(enclosed.lo, S) == actual == F(enclosed.hi, S), "zero-moment exact guard")
        STATS["exact_kernel_guards"] += 1


def main():
    global START
    START = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--tables", required=True)
    parser.add_argument("--proposals", required=True)
    parser.add_argument("--proposals-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    physical, force, reset, cells, dedup = C.read_inputs(args.tables)
    raw_proposals = Path(args.proposals).read_bytes()
    C.require(hashlib.sha256(raw_proposals).hexdigest() == args.proposals_sha256, "sealed proposal bytes differ")
    proposal = json.loads(raw_proposals)
    C.require(proposal["schema"] == "hepta.hcsn.signed-self-proposals.v1"
              and proposal["tables_sha256"] == C.TABLE_SHA256 and proposal["parents"] == dedup
              and proposal["cert_q"] == C.ratio(C.CERT_Q), "proposal provenance/target differs")
    candidates = proposal["candidates"]
    expected = [f"{cell['id']}_path{path_index}" for cell in cells for path_index in range(2)]
    C.require(len(candidates) == 96 and [v["id"] for v in candidates] == expected, "candidate set/order differs")
    by_cell = {c["id"]: c for c in cells}
    entries = []
    for candidate in candidates:
        path = candidate["path_index"]
        C.require(type(path) is int and path in (0, 1) and candidate["order"] == list(C.PATHS[path]), "path differs")
        C.require(candidate["cell_id"] in by_cell and candidate["id"] == f"{candidate['cell_id']}_path{path}", "candidate identity differs")
        weights = candidate["weight_numerators"]
        C.require(candidate["weight_denominator"] == 1 << C.WEIGHT_BITS and len(weights) == 27
                  and all(type(v) is int and (1 << C.WEIGHT_BITS) <= v <= (C.WEIGHT_MAX << C.WEIGHT_BITS) for v in weights), "weight bounds differ")
        witnesses = candidate["witnesses"]
        C.require(len(witnesses) == 9 and [w["anchor_index"] for w in witnesses] == list(range(9)), "point witness coverage differs")
        for w in witnesses:
            C.require(type(w["vertex"]) is int and 0 <= w["vertex"] < 28 and type(w["column"]) is int and 0 <= w["column"] < 27, "witness index invalid")
        c, order = by_cell[candidate["cell_id"]]["c"], C.PATHS[path]
        differences = [I.point(c[order[j]] - c[order[j + 1]]) for j in range(27)]
        entries.append({"candidate": candidate, "differences": differences, "remaining": 0,
                        "status": None, "reason": None, "visited_boxes": 0, "point_checks": 0,
                        "passed_leaves": [], "witness": None})
    fatal = None
    try:
        exact_guards()
        with (output / "POINT_CHECKS.jsonl").open("x") as points, (output / "BOX_CHECKS.jsonl").open("x") as boxes, (output / "GEOMETRY_CHECKS.jsonl").open("x") as geometry_log:
            for anchor_index, anchor in enumerate(C.ANCHORS):
                a, ap, gain, pivots = geometry(anchor, anchor, physical, force, reset)
                geometry_receipt(geometry_log, anchor, anchor, a, ap, gain, pivots)
                projections = [project(a, ap, order) for order in C.PATHS]
                for entry in entries:
                    if entry["status"] == "FAIL":
                        continue
                    candidate = entry["candidate"]
                    witness = candidate["witnesses"][anchor_index]
                    base, pap = projections[candidate["path_index"]]
                    vector = [row[witness["vertex"]] for row in pap]
                    column, weights = witness["column"], candidate["weight_numerators"]
                    low, high = column_bound(base, vector, gain, entry["differences"], weights, column)
                    record = {"candidate": candidate["id"], "u": C.ratio(anchor),
                              "vertex": witness["vertex"], "column": column,
                              "strict_lower_exceeds_target": above_target(low, weights[column]),
                              **encoded_norm(low, high, weights[column])}
                    entry["point_checks"] += 1
                    C.log_line(points, record)
                    if record["strict_lower_exceeds_target"]:
                        entry.update(status="FAIL", reason="fixed_candidate_refuted_in_relaxed_family", witness=record)
            active = [i for i, entry in enumerate(entries) if entry["status"] is None]
            for i in active:
                entries[i]["remaining"] = 1
            queue = collections.deque([(F(-30), F(30), 0, active)] if active else [])
            while queue:
                left, right, depth, indices = queue.popleft()
                indices = [i for i in indices if entries[i]["status"] is None]
                if not indices:
                    continue
                budget()
                geometry_error = None
                try:
                    a, ap, gain, pivots = geometry(left, right, physical, force, reset)
                    geometry_receipt(geometry_log, left, right, a, ap, gain, pivots)
                    projections = [project(a, ap, order) for order in C.PATHS]
                except EnclosureFailure as error:
                    geometry_error = str(error)
                refined = []
                for i in indices:
                    entry, candidate = entries[i], entries[i]["candidate"]
                    entry["visited_boxes"] += 1
                    record = {"candidate": candidate["id"], "left": C.ratio(left), "right": C.ratio(right), "depth": depth}
                    if geometry_error:
                        passed, detail = False, {"geometry_unresolved": geometry_error}
                    else:
                        base, pap = projections[candidate["path_index"]]
                        passed, detail = verify_box(base, pap, gain, entry["differences"], candidate["weight_numerators"])
                    record.update(detail)
                    record["covered"] = passed
                    C.log_line(boxes, record)
                    if passed:
                        entry["remaining"] -= 1
                        entry["passed_leaves"].append(record)
                        if entry["remaining"] == 0:
                            entry.update(status="PASS", reason="continuous_relaxed_self_family_covered")
                    elif depth == C.MAX_DEPTH:
                        entry.update(status="INCONCLUSIVE", reason="predeclared_partition_depth_exhausted")
                    else:
                        entry["remaining"] += 1  # Replace one open box by its two children.
                        refined.append(i)
                if refined:
                    middle = (left + right) / 2
                    queue.append((left, middle, depth + 1, refined))
                    queue.append((middle, right, depth + 1, refined))
    except Budget as error:
        for entry in entries:
            if entry["status"] is None:
                entry.update(status="INCONCLUSIVE", reason=str(error))
    except Exception:
        fatal = traceback.format_exc()
        for entry in entries:
            if entry["status"] is None:
                entry.update(status="INCONCLUSIVE", reason="execution_error")
    results = []
    for entry in entries:
        candidate = entry["candidate"]
        weights = candidate["weight_numerators"]
        results.append({k: v for k, v in entry.items() if k not in ("candidate", "differences")}
                       | {"id": candidate["id"], "cell_id": candidate["cell_id"], "path_index": candidate["path_index"],
                          "candidate_source": candidate["source"], "weight_numerators": weights,
                          "weight_denominator": 1 << C.WEIGHT_BITS, "norm_TV_condition_bound": C.ratio(F(sum(weights), min(weights))),
                          "attempted": bool(entry["point_checks"] or entry["visited_boxes"])})
    cell_results = []
    for cell in cells:
        pair = [r for r in results if r["cell_id"] == cell["id"]]
        status = "PASS" if any(r["status"] == "PASS" for r in pair) else (
                 "FAIL" if all(r["status"] == "FAIL" for r in pair) else "INCONCLUSIVE")
        cell_results.append({"cell_id": cell["id"], "status": status,
                             "claim": "finite_predeclared_candidates_only", "candidate_ids": [r["id"] for r in pair]})
    usage = resource.getrusage(resource.RUSAGE_SELF)
    C.create_json(output / "MOMENT_ENCLOSURES.json", {"denominator": str(S), "entries": MOMENTS})
    C.create_json(output / "VERIFICATION.json", {"schema": "hepta.hcsn.signed-self-verification.v1",
                  "tables_sha256": C.TABLE_SHA256, "proposals_sha256": hashlib.sha256(raw_proposals).hexdigest(),
                  "cert_q": C.ratio(C.CERT_Q), "interval_denominator": str(S), "parents": dedup,
                  "candidate_results": results, "cell_results": cell_results,
                  "candidate_counts": dict(collections.Counter(r["status"] for r in results)),
                  "cell_counts": dict(collections.Counter(r["status"] for r in cell_results)),
                  "counts": dict(STATS), "fatal_error": fatal,
                  "wall_seconds": time.monotonic() - START, "cpu_user_seconds": usage.ru_utime,
                  "cpu_system_seconds": usage.ru_stime, "network_forwards": 0, "fits": 0, "fresh_episodes": 0})
    if fatal:
        raise RuntimeError("strict verifier execution error preserved in VERIFICATION.json")


if __name__ == "__main__":
    main()
