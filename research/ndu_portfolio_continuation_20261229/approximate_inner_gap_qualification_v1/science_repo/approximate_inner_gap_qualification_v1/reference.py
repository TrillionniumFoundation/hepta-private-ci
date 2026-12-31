"""Independent integer common-denominator and corner enumeration reference."""

from math import gcd
from time import monotonic_ns

MAX_BITS = 16384
MAX_STEPS = 1024


def reference(data, *, deadline_ns, work):
    if type(work) is not dict or work:
        raise TypeError("FRESH_REFERENCE_WORK_REQUIRED")
    work.update(entered=1, returned=False, steps=0, deadline_ns=deadline_ns,
                last_stage="entry", completed_vertices=0, partial=None, pending=None,
                provisional_result=None)
    steps = 0

    def tick(stage="tick"):
        nonlocal steps
        steps += 1
        work.update(steps=steps, last_stage=stage)
        if steps > MAX_STEPS:
            raise ValueError("REFERENCE_BUDGET")
        if monotonic_ns() >= deadline_ns:
            raise TimeoutError("REFERENCE_DEADLINE")

    def bounded(number):
        if abs(number).bit_length() > MAX_BITS:
            raise ValueError("REFERENCE_BITS")
        return number

    def mul(a, b):
        work["pending"] = ["multiply", format(a, "x"), format(b, "x")]
        tick("multiply")
        if abs(a).bit_length() + abs(b).bit_length() > MAX_BITS:
            raise ValueError("REFERENCE_BITS")
        result = bounded(a * b)
        work["pending"] = None
        return result

    def add(a, b):
        work["pending"] = ["add", format(a, "x"), format(b, "x")]
        tick("add")
        if max(abs(a).bit_length(), abs(b).bit_length()) + 1 > MAX_BITS:
            raise ValueError("REFERENCE_BITS")
        result = bounded(a + b)
        work["pending"] = None
        return result

    def pair(n, d):
        work["pending"] = ["reduce_pair", format(n, "x"), format(d, "x")]
        tick("reduce_pair")
        common = gcd(abs(n), d)
        result = {"n_hex": format(n // common, "x"), "d_hex": format(d // common, "x")}
        work["pending"] = None
        return result

    epsilon = data["epsilon"]
    w, low, high = data["weights"], data["gradient_lower"], data["gradient_upper"]
    k = len(w)
    denominators = [epsilon[1]] + [d for _, d in w + low + high]
    common = 1
    for denominator in denominators:
        common = mul(common, denominator)
    def scaled(value):
        tick("scale_exact_division")
        return mul(value[0], common // value[1])
    e = scaled(epsilon)
    weight = [scaled(x) for x in w]
    lower, upper = [scaled(x) for x in low], [scaled(x) for x in high]
    rest = add(common, -mul(k, e))
    denominator = mul(common, common)
    maxima, raw_scores, directions = [], [], []
    work["partial"] = {"common_denominator_hex": format(common, "x"),
                       "corner_scores_numerator_hex": raw_scores,
                       "scaled_directions_hex": [], "active_scores": []}
    for vertex in range(k):
        direction = []
        work["partial"]["active_vertex"] = vertex
        work["partial"]["active_direction_hex"] = []
        for i in range(k):
            direction.append(add(add(e, rest if i == vertex else 0), -weight[i]))
            work["partial"]["active_direction_hex"].append(format(direction[-1], "x"))
        directions.append(direction)
        work["partial"]["scaled_directions_hex"].append([format(x, "x") for x in direction])
        scores = []
        work["partial"]["active_scores"] = []
        for mask in range(1 << k):
            total = 0
            work["partial"].update(active_mask=mask, active_sum_hex="0")
            for i in range(k):
                gradient = upper[i] if mask & (1 << i) else lower[i]
                total = add(total, mul(gradient, direction[i]))
                work["partial"]["active_sum_hex"] = format(total, "x")
            scores.append(total)
            work["partial"]["active_scores"].append(format(total, "x"))
        maxima.append(max(scores))
        raw_scores.append([format(x, "x") for x in scores])
        work["completed_vertices"] += 1
    support = max(maxima)
    tick()
    winner = maxima.index(support)
    u, ud = data["model_value_upper"]
    l, ld = data["value_lower"]
    raw_upper_n = add(mul(u, denominator), mul(support, ud))
    raw_upper_d = mul(ud, denominator)
    cap_n = min(0, raw_upper_n)
    gap_n = add(mul(cap_n, ld), -mul(l, raw_upper_d))
    gap_d = mul(raw_upper_d, ld)
    inner_n, inner_d = add(mul(u, ld), -mul(l, ud)), mul(ud, ld)
    out = {
        "support_upper": pair(support, denominator),
        "uncapped_value_upper": pair(raw_upper_n, raw_upper_d),
        "value_upper": pair(cap_n, raw_upper_d),
        "inner_error_upper": pair(inner_n, inner_d),
        "gap_upper": pair(gap_n, gap_d),
        "vertex_sums": [pair(x, denominator) for x in maxima],
        "maximizing_vertex": winner,
        "common_denominator_hex": format(common, "x"),
        "scaled_directions_hex": [[format(x, "x") for x in row] for row in directions],
        "corner_scores_numerator_hex": raw_scores,
        "corner_score_denominator_hex": format(denominator, "x"),
        "scope": "SYNTHETIC_FIXED_INPUT_REFERENCE_ONLY",
    }
    out["steps"] = steps + 1
    work["provisional_result"] = out
    tick("final")
    work.update(returned=True, result_steps=steps, provisional_result=None)
    return out
