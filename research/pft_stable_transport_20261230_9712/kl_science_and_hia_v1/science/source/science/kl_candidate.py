"""New lambda=0 candidate: exact four-mass surrogate, then explicit F64 lifting."""
from fractions import Fraction
import math
import time
import numpy as np
import compressed_projection
from kl_io import ROWS, require, exact_float_hex, fraction_record, json_rationals, array_record

BITS = 8192


def checked_fraction(value):
    require(type(value) is Fraction and max(abs(value.numerator).bit_length(),
            value.denominator.bit_length()) <= BITS, "ADAPTER_FRACTION_CAP")
    return value


def log_fraction(value, counts):
    """No float(Fraction): tiny positive masses must not silently become zero."""
    checked_fraction(value)
    require(value > 0, "POSITIVE_LOG_ARGUMENT")
    counts["log_attempted"] += 1
    left = math.log(value.numerator)
    counts["log_returned"] += 1
    counts["log_attempted"] += 1
    right = math.log(value.denominator)
    counts["log_returned"] += 1
    result = left-right
    require(math.isfinite(left) and math.isfinite(right) and math.isfinite(result), "FINITE_LOG_FRACTION")
    return result


def supplied_problem(row, alpha_hex, counts):
    summary = row["binary64_probability_summary"]
    raw = summary["edited_unnormalized_hex"]
    require(type(raw) is list and len(raw) == 3, "THREE_EDITED_MASSES")
    values = [exact_float_hex(x, True) for x in raw]
    outside = exact_float_hex(summary["outside_unnormalized_hex"], True)
    maximum = exact_float_hex(summary["outside_max_unnormalized_hex"], True)
    shift = exact_float_hex(summary["shift_hex"])
    require(maximum <= outside, "OUTSIDE_MASS_ORDER")
    alpha = checked_fraction(Fraction(exact_float_hex(alpha_hex, True)))
    masses = tuple(checked_fraction(Fraction(x)) for x in values+[outside])
    total = checked_fraction(sum(masses, Fraction(0)))
    require(total > 0 and alpha > 1, "MASS_TOTAL_OR_ALPHA")
    p = tuple(checked_fraction(x/total) for x in masses)
    ratio = checked_fraction(Fraction(maximum)/Fraction(outside))
    require(row["target_id"] in ROWS, "TARGET_IN_FIXED_ROWS")
    target = ROWS.index(row["target_id"])
    counts["mass_problems_prepared"] += 1
    return p, target, alpha, ratio, outside, shift


def minimum_lift(hd, kd, wanted, counts):
    """Fixed-score Euclidean minimum via two F64 SVDs; no model or backprop."""
    require(all(x.dtype == np.float64 and x.ndim == 2 and np.isfinite(x).all()
                for x in (hd, kd, wanted)), "LIFT_FINITE_F64_MATRICES")
    n, d = hd.shape
    m = kd.shape[0]
    require(1 <= m < d <= 128 and kd.shape[1] == d and 1 <= n <= d-m and
            wanted.shape == (n, 3), "LIFT_DIMENSIONS")
    counts["protection_svd_attempted"] += 1
    _, ps, pvt = np.linalg.svd(kd, full_matrices=True)
    counts["protection_svd_returned"] += 1
    cutoff_p = np.finfo(np.float64).eps*max(kd.shape)*ps[0]
    require(np.isfinite(ps).all() and np.isfinite(pvt).all() and
            np.all(ps > cutoff_p), "PROTECTED_FULL_ROW_RANK")
    counts["protection_svd_validated"] += 1
    basis = pvt[m:].T
    x = hd @ basis
    counts["target_svd_attempted"] += 1
    u, singular, vt = np.linalg.svd(x, full_matrices=False)
    counts["target_svd_returned"] += 1
    cutoff_t = np.finfo(np.float64).eps*max(x.shape)*singular[0]
    require(all(np.isfinite(a).all() for a in (u, singular, vt)) and
            np.all(singular > cutoff_t), "TARGET_PROTECTED_FULL_ROW_RANK")
    counts["target_svd_validated"] += 1
    delta = (basis @ (vt.T @ ((u.T @ wanted)/singular[:, None]))).T
    require(delta.shape == (3, d) and np.isfinite(delta).all(), "FINITE_LIFT")
    info = {"protection_singular_values": ps.tolist(), "target_singular_values": singular.tolist(),
            "protection_rank_cutoff": float(cutoff_p), "target_rank_cutoff": float(cutoff_t),
            "target_condition_number": float(singular[0]/singular[-1]),
            "protection_basis_orthogonality": float(np.max(np.abs(basis.T@basis-np.eye(d-m)))),
            "protection_basis_residual": float(np.max(np.abs(kd@basis))),
            "specified_score_residual": float(np.max(np.abs(hd@delta.T-wanted))),
            "ideal_protection_residual": float(np.max(np.abs(kd@delta.T))),
            "scope": "F64 SVD realization of fixed-score minimum-norm formula, no exact native optimum claim"}
    return delta, info


def exact_norm_squared(old_rows, new_rows):
    require(old_rows.dtype == new_rows.dtype == np.float32 and old_rows.shape == new_rows.shape and
            np.isfinite(old_rows).all() and np.isfinite(new_rows).all(), "NORM_STORED_FINITE_F32")
    return sum(((Fraction(float(b))-Fraction(float(a)))**2
                for a, b in zip(old_rows.flat, new_rows.flat)), Fraction(0))


def clock(fn, trace, point):
    try:
        value = fn()
        require(type(value) is float and math.isfinite(value), "CLOCK_VALUE")
        return value
    except Exception as error:
        trace["timing_errors"].append({"point": point, "type": type(error).__name__})
        return None


def construct(h, k, parent_rows, capsule, *, trace):
    require(type(trace) is dict and not trace, "EMPTY_CONSTRUCTION_TRACE")
    counts = {name: 0 for name in ("mass_problems_prepared", "projection_attempted", "projection_returned",
        "log_attempted", "log_returned", "protection_svd_attempted", "protection_svd_returned",
        "protection_svd_validated", "target_svd_attempted", "target_svd_returned",
        "target_svd_validated", "f32_cast_attempted", "f32_cast_returned")}
    trace.update(status="entered", attempted=1, completed=0, counts=counts, row_solutions=[],
                 timing_errors=[], wall_seconds=None, cpu_seconds=None, lambda_value="0",
                 native_global_KL_optimality_claimed=False, true_softmax_enclosure_claimed=False)
    wall = cpu = None
    try:
        wall, cpu = clock(time.perf_counter, trace, "wall_start"), clock(time.process_time, trace, "cpu_start")
        require(h.shape == (12, 128) and k.shape == (32, 128) and parent_rows.shape == (3, 128) and
                all(a.dtype == np.float32 and np.isfinite(a).all() for a in (h, k, parent_rows)), "CACHED_GEOMETRY")
        require(capsule["edited_rows"] == list(ROWS) and capsule["gamma"] == "5001/5000" and
                len(capsule["target_prefixes"]) == 12, "FIXED_SURROGATE_PROTOCOL")
        hd, kd, old = h.astype(np.float64), k.astype(np.float64), parent_rows.astype(np.float64)
        linear = hd @ old.T
        ell = np.empty((12, 3), dtype=np.float64)
        for i, row in enumerate(capsule["target_prefixes"]):
            entry = {"index": i, "prefix_id": row["id"], "projection_trace": {}}
            trace["row_solutions"].append(entry)
            p, y, alpha, ratio, outside, shift = supplied_problem(row, capsule["alpha_binary64_hex"], counts)
            entry["supplied_problem"] = json_rationals({"p": p, "target": y, "alpha": alpha, "outside_max_fraction": ratio})
            counts["projection_attempted"] += 1
            solution = compressed_projection.project_compressed(p, y, alpha, ratio, trace=entry["projection_trace"])
            counts["projection_returned"] += 1
            entry["exact_surrogate_solution"] = json_rationals(solution)
            counts["log_attempted"] += 1
            outside_log = math.log(outside)
            counts["log_returned"] += 1
            outside_logmass = shift+outside_log
            q_outside_log = log_fraction(solution["q"][3], counts)
            for j in range(3):
                ell[i, j] = outside_logmass+log_fraction(solution["q"][j], counts)-q_outside_log
            require(math.isfinite(outside_logmass) and np.isfinite(ell[i]).all(), "ABSOLUTE_LOGIT_FINITE")
            entry["outside_logmass_f64_hex"] = outside_logmass.hex()
        wanted = ell-linear
        require(np.isfinite(wanted).all(), "FINITE_SCORE_DELTA")
        trace["native_parent_edited_f32_anchor"] = capsule["arrays"]["target_native_edited"]
        trace["f64_linear_parent_edited"] = [[float(x).hex() for x in row] for row in linear]
        trace["desired_absolute_edited_f64"] = [[float(x).hex() for x in row] for row in ell]
        trace["wanted_delta_f64"] = [[float(x).hex() for x in row] for row in wanted]
        delta, info = minimum_lift(hd, kd, wanted, counts)
        trace["lift"] = info
        absolute = old+delta
        require(np.isfinite(absolute).all(), "F64_CANDIDATE_FINITE")
        counts["f32_cast_attempted"] += 1
        with np.errstate(over="ignore", invalid="ignore"):
            stored = absolute.astype(np.float32)
        counts["f32_cast_returned"] += 1
        require(np.isfinite(stored).all(), "F32_CANDIDATE_FINITE")
        norm2 = exact_norm_squared(parent_rows, stored)
        patch = {"row_ids": np.array(ROWS, dtype=np.int64), "rows": stored, "original_rows": parent_rows.copy()}
        trace.update(stored_update_squared_exact=fraction_record(norm2),
                     stored_update_norm_approximate=math.sqrt(float(norm2)),
                     stored_arrays={name: array_record(a) for name, a in patch.items()},
                     stored_target_residual=float(np.max(np.abs(hd@(stored.astype(np.float64)-old).T-wanted))),
                     stored_protection_linear_residual=float(np.max(np.abs(kd@(stored.astype(np.float64)-old).T))),
                     candidate_f32_ready=True, completed=1, status="completed")
        require(counts["projection_attempted"] == counts["projection_returned"] == 12 and
                counts["protection_svd_attempted"] == counts["protection_svd_returned"] == 1 and
                counts["target_svd_attempted"] == counts["target_svd_returned"] == 1 and
                counts["log_attempted"] == counts["log_returned"] == 108, "CONSTRUCTION_ACTION_COVERAGE")
        return patch
    except Exception as error:
        trace.update(status="failed", completed=0, error_type=type(error).__name__, error_message=str(error))
        raise
    finally:
        for key, begin, fn in (("wall_seconds", wall, time.perf_counter), ("cpu_seconds", cpu, time.process_time)):
            end = clock(fn, trace, key+"_end")
            value = None if begin is None or end is None else end-begin
            if value is not None and (not math.isfinite(value) or value < 0):
                trace["timing_errors"].append({"point": key, "type": "InvalidInterval"})
                value = None
            trace[key] = value

