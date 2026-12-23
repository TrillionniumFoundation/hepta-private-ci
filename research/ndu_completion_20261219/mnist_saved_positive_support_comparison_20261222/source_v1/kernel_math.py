"""Exact saved-vector comparison; called only after the source and input gates."""
from fractions import Fraction as F
import math

SCHEMA = "hepta.positive-support-midpoint.binary64-ratio.v1"
CHECK_NAMES = (
    "table_profile", "independent_Pstar", "integer_inventory", "original_zero_support",
    "exact_dyadic_mass", "exact_cumulative_mass", "strict_positive_width",
    "domination_and_TV_budget", "boundary_K", "reserved_residual_inventory",
    "original_bad_node_counts", "compiler_work_contract",
)


def pack(value):
    if isinstance(value, F):
        return str(value.numerator) + "/" + str(value.denominator)
    if isinstance(value, dict):
        return {str(k): pack(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [pack(v) for v in value]
    return value


def independent_law(probability):
    """Independent Fraction normalization; no call to the compiler's ratio code."""
    raw = tuple(F.from_float(p) for p in probability)
    total = sum(raw, F(0))
    if total <= 0:
        raise ValueError("independent_nonpositive_total")
    return tuple(p / total for p in raw), total


def cumulative(values):
    total, out = 0, []
    for value in values:
        total += value
        out.append(total)
    return tuple(out)


def compare(probability, grid, original_bad, compile_fn, ledger):
    """Return one record even for a declared compiler refusal; no old compiler."""
    with ledger.phase("independent_normalization"):
        p, raw_total = independent_law(probability)
        positive = tuple(x > 0 for x in p)
        k = sum(positive)
        record = {"input_hex": tuple(x.hex() for x in probability), "Pstar": p,
                  "raw_dyadic_total": raw_total, "positive_classes": k,
                  "original_guard_bad": original_bad, "grid_size": grid,
                  "compiled": False, "checks": {name: None for name in CHECK_NAMES},
                  "issues": [], "new_counts": None, "local_TV": None}
    ledger.count("compile_attempts")
    table, failure = None, None
    with ledger.phase("compile_only"):
        try:
            table = compile_fn(probability, grid)
        except ValueError as error:
            failure = {"type": type(error).__name__, "message": str(error)}
    if failure is not None:
        ledger.count("compile_refusals")
        record["issues"].append({"name": "compiler_refusal", **failure})
        return record, None
    ledger.count("compile_returns")
    with ledger.phase("comparison_checks"):
        counts = table["counts"]
        if (len(counts) != len(p) or any(type(x) is not int or x < 0 for x in counts)
                or len(table["mass"]) != len(p)):
            raise ValueError("returned_table_not_comparable")
        q = tuple(F(n, grid) for n in counts)
        remaining = grid - k
        alpha = F(1) if k == 1 else F(max(1, remaining), grid)
        tv = sum((abs(a - b) for a, b in zip(p, q)), F(0)) / 2
        boundaries = cumulative(counts)
        cdf, widths, total = [], [], 0.0
        for mass in table["mass"]:
            before = total
            total += mass
            cdf.append(total)
            widths.append(total - before)
        rest = table["remaining_counts"]
        work = table["work"]
        checks = {
            "table_profile": table["schema"] == SCHEMA and table["grid_size"] == grid
                and table["positive_classes"] == k and table["remaining_grid"] == remaining
                and table["input_hex"] == tuple(x.hex() for x in probability),
            "independent_Pstar": sum(p) == 1 and
                tuple(F(w, table["total_weight"]) for w in table["weights"]) == p,
            "integer_inventory": sum(counts) == grid and tuple(table["boundaries"]) == boundaries,
            "original_zero_support": all((n > 0) == yes for n, yes in zip(counts, positive))
                and table["positive_p_zero_q"] == (False,) * len(p),
            "exact_dyadic_mass": all(math.isfinite(x) for x in table["mass"])
                and tuple(F.from_float(x) for x in table["mass"]) == q and sum(q) == 1,
            "exact_cumulative_mass": all(math.isfinite(x) for x in cdf)
                and tuple(F.from_float(x) for x in cdf) == tuple(F(n, grid) for n in boundaries)
                and cdf[-1] == 1.0,
            "strict_positive_width": all((w > 0) if yes else (w == 0)
                for w, yes in zip(widths, positive)),
            "domination_and_TV_budget": F(*table["domination"]) == alpha
                and F(*table["tv_upper"]) == 1 - alpha
                and all(b >= alpha * a for a, b in zip(p, q))
                and tv <= 1 - alpha <= F(k, grid),
            "boundary_K": 1 <= k <= grid
                and (k != 1 or (q == p and tv == 0 and alpha == 1))
                and (k != grid or all(n == int(yes) for n, yes in zip(counts, positive))),
            "reserved_residual_inventory": len(rest) == len(p)
                and all(type(n) is int and n >= 0 for n in rest)
                and sum(rest) == remaining
                and all(n == int(yes) + r for n, yes, r in zip(counts, positive, rest))
                and table["remaining_boundaries"] == cumulative(rest),
            "original_bad_node_counts": not original_bad or counts == (grid - 1, 0, 1),
            "compiler_work_contract": work["ratio_conversions"] == len(p)
                and work["integer_divisions"] == len(p) and work["integer_boundary_count"] == len(p)
                and work["largest_weight_bits"] == max(w.bit_length() for w in table["weights"])
                and work["total_weight_bits"] == table["total_weight"].bit_length(),
        }
        if tuple(checks) != CHECK_NAMES:
            raise ValueError("named_check_plan")
        ledger.count("kernel_checks", len(checks))
        for name, passed in checks.items():
            if not passed:
                record["issues"].append({"name": name})
                ledger.count("failed_kernel_checks")
        for name in ("ratio_conversions", "integer_divisions", "integer_boundary_count"):
            ledger.count("compiler_" + name, work[name])
        record.update(compiled=True, checks=checks, new_counts=counts, new_mass_hex=tuple(x.hex() for x in table["mass"]),
            new_cdf_hex=tuple(x.hex() for x in cdf), new_width_hex=tuple(x.hex() for x in widths),
            exact_q=q, local_TV=tv, domination=alpha, domination_TV_upper=1-alpha, K_over_Q=F(k,grid),
            compiler_weights=table["weights"], compiler_total_weight=table["total_weight"],
            compiler_denominator_exponent=table["common_denominator_exponent"], compiler_work=work)
        numeric = {"counts": counts, "mass": table["mass"], "cdf": cdf, "width": widths,
                   "TV_display": float(tv), "positive_classes": k,
                   "checks": tuple(checks.values()), "passed": all(checks.values())}
    return record, numeric
