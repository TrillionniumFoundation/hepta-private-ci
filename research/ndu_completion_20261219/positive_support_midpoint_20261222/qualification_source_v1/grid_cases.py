"""Independent finite references; no compiler import and no cases run at import."""
from fractions import Fraction as F

GRIDS = (1, 2, 4, 8, 16)


def law(probability):
    raw = tuple(F.from_float(value) for value in probability)
    total = sum(raw, F(0))
    return tuple(value / total for value in raw)


def residual_reference(p, remaining, work):
    """Count strict midpoint inequalities, never use a ceil formula."""
    work["reference_residual_tables"] += 1
    counts = [0] * len(p)
    if remaining <= 16:
        work["reference_small_cells"] += remaining
        for cell in range(remaining):
            u, cumulative = F(2 * cell + 1, 2 * remaining), F(0)
            for index, mass in enumerate(p):
                cumulative += mass
                if u < cumulative:
                    counts[index] += 1
                    break
            else:
                raise AssertionError("Reference midpoint outside unit interval")
    else:
        work["reference_binary_tables"] += 1
        cumulative, previous = F(0), 0
        for index, mass in enumerate(p):
            cumulative += mass
            lo, hi = 0, remaining
            while lo < hi:
                work["reference_binary_comparisons"] += 1
                middle = (lo + hi) // 2
                if F(2 * middle + 1, 2 * remaining) < cumulative:
                    lo = middle + 1
                else:
                    hi = middle
            counts[index], previous = lo - previous, lo
    return tuple(counts)


def reference(probability, grid, work):
    work["reference_calls"] += 1
    p = law(probability)
    residual = residual_reference(p, grid - sum(x > 0 for x in p), work)
    counts = tuple(int(x > 0) + count for x, count in zip(p, residual))
    return p, residual, counts


def boundaries(counts):
    out, total = [], 0
    for count in counts:
        total += count
        out.append(total)
    return tuple(out)


def cell_reference(counts, cell):
    for index, count in enumerate(counts):
        if cell < count:
            return index
        cell -= count
    raise AssertionError("Reference final cell outside table")


def tv(p, q):
    return sum((abs(a - b) for a, b in zip(p, q)), F(0)) / 2


def domination(positive, grid):
    return F(1) if positive == 1 else F(max(1, grid - positive), grid)


def compile_call(compile_fn, probability, grid, work):
    work["compile_calls"] += 1
    try:
        result = compile_fn(probability, grid)
    except ValueError:
        work["compile_refusals"] += 1
        raise
    work["successful_compiles"] += 1
    return result


def select_call(select_fn, table, cell, work):
    work["select_calls"] += 1
    try:
        result = select_fn(table, cell)
    except ValueError:
        work["select_refusals"] += 1
        raise
    work["successful_selects"] += 1
    return result


def audit_profile(log, compile_fn, select_fn, work, name, probability, grid):
    log.begin(name, {"probability": probability, "grid": grid})
    work["profile_cases"] += 1
    positive = sum(value > 0 for value in probability)
    if positive > grid:
        try:
            compile_call(compile_fn, probability, grid, work)
        except ValueError as error:
            code = str(error)
        else:
            code = None
        log.check("support_refusal", code == "positive_support_exceeds_grid", {"code": code})
        return None, None
    table = compile_call(compile_fn, probability, grid, work)
    p, residual, expected = reference(probability, grid, work)
    q = tuple(F(count, grid) for count in table["counts"])
    remaining, alpha = grid - positive, domination(positive, grid)
    log.check("profile_layout", table["schema"] == "hepta.positive-support-midpoint.binary64-ratio.v1"
              and table["grid_size"] == grid and table["positive_classes"] == positive
              and table["remaining_grid"] == remaining
              and table["input_hex"] == tuple(x.hex() for x in probability))
    log.check("exact_input_law", tuple(F(w, table["total_weight"]) for w in table["weights"]) == p,
              {"p": p, "weights": table["weights"], "total_weight": table["total_weight"]})
    log.check("independent_counts", table["counts"] == expected,
              {"actual": table["counts"], "reference": expected})
    log.check("independent_boundaries", table["boundaries"] == boundaries(expected),
              {"boundaries": table["boundaries"]})
    log.check("total_and_support", sum(table["counts"]) == grid
              and all((x > 0) == (count > 0) for x, count in zip(p, table["counts"]))
              and table["positive_p_zero_q"] == (False,) * len(p))
    log.check("residual_identity", table["remaining_counts"] == residual
              and table["remaining_boundaries"] == boundaries(residual)
              and sum(residual) == remaining, {"residual": residual})
    log.check("exact_float_mass", tuple(F.from_float(x) for x in table["mass"]) == q,
              {"q": q, "mass_hex": tuple(x.hex() for x in table["mass"])})
    log.check("local_domination", F(*table["domination"]) == alpha
              and all(b >= alpha * a for a, b in zip(p, q)), {"alpha": alpha})
    delta = tv(p, q)
    log.check("tv_domination_bound", F(*table["tv_upper"]) == 1 - alpha and delta <= 1 - alpha,
              {"tv": delta, "upper": 1 - alpha})
    uniform = tuple(F(1, positive) if x else F(0) for x in p)
    refined = F(positive, grid) * tv(p, uniform) + F(positive - 1, 2 * grid)
    log.check("refined_mixture_bound", delta <= refined if remaining else q == uniform,
              {"tv": delta, "mixture_upper": refined if remaining else tv(p, uniform)})
    pf, qf, rf, seen, errors, cdf_ok = F(0), F(0), 0, 0, [], True
    for mass, allocated, rest in zip(p, q, residual):
        pf, qf, rf, seen = pf + mass, qf + allocated, rf + rest, seen + int(mass > 0)
        error = rf - remaining * pf
        cdf_ok &= qf - pf == (seen - positive * pf + error) / grid
        cdf_ok &= (-F(1, 2) <= error < F(1, 2)) if remaining else error == 0
        errors.append((qf - pf, error))
    log.check("exact_cdf_identity", cdf_ok, {"cdf_error_and_residual_error": errors})
    observed = table["work"]
    log.check("compiler_work_contract", observed["ratio_conversions"] == len(p)
              and observed["integer_divisions"] == len(p) and observed["integer_boundary_count"] == len(p)
              and observed["largest_weight_bits"] == max(w.bit_length() for w in table["weights"])
              and observed["total_weight_bits"] == table["total_weight"].bit_length(), {"work": observed})
    cells = range(grid) if grid <= 16 else sorted(
        {0, grid - 1} | {j for end in boundaries(expected) for j in (end - 1, end) if 0 <= j < grid})
    for cell in cells:
        actual = select_call(select_fn, table, cell, work)
        log.check("cell", actual == cell_reference(expected, cell), {"cell": cell, "index": actual})
    return table, delta


def compositions(total, width):
    if width == 1:
        yield (total,)
    else:
        for first in range(total + 1):
            for tail in compositions(total - first, width - 1):
                yield (first,) + tail


def manual_cases():
    return (
        ("halves", (0.5, 0.5), 4, (2, 2), F(0)),
        ("bias_increases", (15 / 16, 1 / 16), 4, (3, 1), F(3, 16)),
        ("non_power_remainder", (0.5, 0.25, 0.25), 8, (3, 3, 2), F(1, 8)),
        ("zero_slots", (0.0, 0.25, 0.0, 0.75), 4, (0, 1, 0, 3), F(0)),
        ("zero_remainder", (0.75, 0.25), 2, (1, 1), F(1, 4)),
        ("support_exceeds_grid", (0.5, 0.5), 1, None, None),
        ("rare_positive", (1.0, 2.0 ** -80), 1 << 52, ((1 << 52) - 1, 1),
         F(1, 1 << 52) - F(1, (1 << 80) + 1)),
        ("smaller_bound_false", (3 / 64, 29 / 32, 3 / 64), 16, (2, 12, 2), F(5, 32)),
    )


def run_grid(log, compile_fn, select_fn, work):
    base = None
    for name, probability, grid, expected, expected_tv in manual_cases():
        work["manual_cases"] += 1
        table, delta = audit_profile(log, compile_fn, select_fn, work, "manual/" + name, probability, grid)
        ok = table is None if expected is None else table["counts"] == expected and delta == expected_tv
        extra = {"expected_counts": expected, "expected_tv": expected_tv}
        if name == "bias_increases":
            p = law(probability)
            old = residual_reference(p, grid, work)
            old_tv = tv(p, tuple(F(x, grid) for x in old))
            ok &= old == (4, 0) and old_tv == F(1, 16) and delta > old_tv
            extra.update(old_counts=old, old_tv=old_tv)
        if name == "smaller_bound_false":
            ok &= delta > F(2, grid)
        log.check("manual_expected_and_negative", ok, extra)
        if name == "halves":
            base = table
    for width in range(1, 5):
        for weights in compositions(4, width):
            probability = tuple(value / 4 for value in weights)
            for grid in GRIDS:
                work["composition_profiles"] += 1
                name = "grid/" + str(width) + "/" + "_".join(map(str, weights)) + "/" + str(grid)
                audit_profile(log, compile_fn, select_fn, work, name, probability, grid)
    return base


def run_refusals(log, compile_fn, select_fn, work, base):
    bad = (
        ("empty", [], 4, "probability_layout"), ("eleven", [0.1] * 11, 16, "probability_layout"),
        ("scalar", 0.5, 4, "probability_layout"), ("int_probability", [1], 4, "probability_value"),
        ("bool_probability", [True], 4, "probability_value"),
        ("nan", [float("nan")], 4, "probability_value"), ("inf", [float("inf")], 4, "probability_value"),
        ("negative", [-0.1, 1.0], 4, "probability_value"), ("above_one", [1.1], 4, "probability_value"),
        ("all_zero", [0.0], 4, "zero_mass"), ("total_low", [0.8], 4, "probability_total"),
        ("total_high", [0.6, 0.6], 4, "probability_total"),
        ("grid_zero", [1.0], 0, "grid_size"), ("grid_three", [1.0], 3, "grid_size"),
        ("grid_large", [1.0], 1 << 53, "grid_size"), ("grid_bool", [1.0], True, "grid_size"),
        ("grid_float", [1.0], 4.0, "grid_size"),
    )
    for name, probability, grid, expected in bad:
        log.begin("compile_refusal/" + name, {"probability": probability, "grid": grid})
        try:
            compile_call(compile_fn, probability, grid, work)
        except ValueError as error:
            code = str(error)
        else:
            code = None
        log.check("compile_refusal_code", code == expected, {"code": code, "expected": expected})
    for name, cell in (("negative", -1), ("upper", 4), ("bool", False), ("float", 0.0)):
        log.begin("cell_refusal/" + name, {"cell": cell})
        try:
            select_call(select_fn, base, cell, work)
        except ValueError as error:
            code = str(error)
        else:
            code = None
        log.check("cell_refusal_code", code == "cell_range", {"code": code})
