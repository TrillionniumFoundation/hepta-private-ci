"""Source-only: fixed-R3 eight-slot proposal, one endpoint and exact validation.

The caller owns byte binding, the qualified NumPy/SciPy runtime, resource limits,
and the finite create-only evidence sink. No numerical import/work at import.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import struct
import warnings

EDITABLE = (0, 1, 2, 3, 4, 5, 6, 9)
H = F(1)
R32 = F(1, 1 << 24)
U64 = F(1, 1 << 53)
TINY64 = F(1, 1 << 1075)
METHOD = "highs-ds"
OPTIONS = {"presolve": True, "time_limit": 20.0, "maxiter": 1000,
           "primal_feasibility_tolerance": 1e-9,
           "dual_feasibility_tolerance": 1e-9, "threads": 1, "random_seed": 0}


def need(value, message):
    if not value:
        raise ValueError(message)


def exact_hex(value):
    need(set(value) == {"numerator_hex", "denominator_hex"}, "original exact scalar fields")
    result = F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))
    need(max(abs(result.numerator).bit_length(), result.denominator.bit_length()) <= 16384,
         "bounded original dual scalar")
    return result


def f64(word):
    sign, exponent, mantissa = word >> 63, (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent != 2047, "finite original word")
    power = -1074 if exponent == 0 else exponent - 1023 - 52
    if exponent:
        mantissa |= 1 << 52
    if sign:
        mantissa = -mantissa
    return F(mantissa << power) if power >= 0 else F(mantissa, 1 << -power)


def ceil64(value):
    seed = float(value)
    need(math.isfinite(seed), "finite outward RHS seed")
    if F.from_float(seed) < value:
        seed = math.nextafter(seed, math.inf)
    need(math.isfinite(seed) and F.from_float(seed) >= value, "outward RHS enclosure")
    previous = math.nextafter(seed, -math.inf)
    need(math.isfinite(previous) and F.from_float(previous) < value, "least outward F64")
    return seed


def coefficient_vector(target, opponent, taps):
    need(len(taps) == 5 and all(type(x) is F for x in taps), "exact unscaled five taps")
    d1 = int(target == 1) - int(opponent == 1)
    d2 = int(target == 2) - int(opponent == 2)
    return tuple(d1 * x for x in taps) + (d2 * taps[0], d2 * taps[1], d2 * taps[4])


@dataclass(frozen=True)
class Row:
    index: int
    family: str
    identity: tuple
    target: int
    opponent: int
    members: tuple
    taps: tuple
    c: tuple
    rhs: F
    strict: bool
    original_Q_RN32_reserve: F
    original_upper_RHS: F


def dual_precheck(rows, proof, weights, budget, count, emit):
    """One inherited positive support, never a dual search or a rank recomputation."""
    need(proof["independent_all147_adjoints_zero"] is True and
         proof["normalization_exact"] == "1" and len(proof["positive_support"]) == 99,
         "inherited exact adjoint/normalization result")
    need([w["original_row"] for w in weights] == proof["positive_support"] and
         [w["support_position"] for w in weights] == list(range(99)), "same original support")
    g, residual, mass, strict_mass = [F(0) for _ in range(8)], F(0), F(0), F(0)
    for position, item in enumerate(weights):
        budget("dual_fixed_support", position)
        row, weight = rows[item["original_row"]], exact_hex(item["weight"])
        need(weight > 0 and row.index == item["original_row"] < 18251, "positive existing row weight")
        reference = proof["support_identity_references"][position]
        need(reference["original_row"] == row.index and reference["original_strict"] is row.strict,
             "original row and strict direction")
        identity = reference["identity_reference"]
        if row.family == "old_original":
            need(identity["role"] == "old_original" and
                 (identity["origin"], identity["original_comparison_row"], identity["group_index"],
                  identity["witness"], identity["competitor"]) == row.identity[1:],
                 "all inherited row identity fields")
        else:
            need(identity["role"] == "new_root" and
                 (identity["ordinal"], identity["case_id"], identity["state"],
                  identity["target"], identity["opponent"]) == row.identity[1:],
                 "all original root row identity fields")
        mass += weight; strict_mass += weight * int(row.strict)
        residual += weight * row.rhs
        for j in range(8):
            g[j] += weight * row.c[j]
        count["dual_weighted_C_products"] = count.get("dual_weighted_C_products", 0) + 8
        count["dual_original_rhs_products"] = count.get("dual_original_rhs_products", 0) + 1
    need(mass == 1 and strict_mass == exact_hex(proof["strict_mass"]), "original exact positive normalization")
    need(residual == exact_hex(proof["layers"]["O"]["g"]), "original O-layer gap, not guarded or numeric layer")
    # A^T lambda = 0 is inherited from the fixed original byte proof, not recomputed here.
    cap = sum((abs(x) * H for x in g), F(0))
    norm2 = sum((x*x for x in g), F(0))
    impossible = residual > cap or (strict_mass > 0 and residual >= cap)
    report = {"support_rows": 99, "lambda_A_zero_inherited": True, "new_adjoint_or_rank_computation": False,
        "fixed_Q_residual_exact": str(residual), "strict_mass_exact": str(strict_mass),
        "g_exact": list(map(str, g)), "h": str(H), "box_maximum_exact": str(cap),
        "strict_original_target_requires_g_dot_z_gt_residual": strict_mass > 0,
        "box_proves_original_system_infeasible": impossible,
        "necessary_squared_norm_lower_bound": None if norm2 == 0 or residual <= 0 else str(residual*residual/norm2),
        "norm_bound_is_strict": strict_mass > 0 and residual > 0,
        "raw_eight_slot_units_only": True, "full_problem_feasibility_inferred_from_passing": False}
    emit("DUAL_PRECHECK.json", report)
    return impossible, report


def solve_and_validate(np, linprog, bound, matrix_pages, rounding, retention,
                       budget, count, emit, write_bytes, record_row):
    rows, q = bound["rows"], bound["q147"]
    need(len(rows) == 18251 and len(q) == 147 and len(bound["all_domain_rows"]) == 147,
         "fixed complete inherited comparison and original box axes")
    D = bound["original_head_distance_squared"]
    need(D + 8*H*H <= 16 and bound["original_R3_box_passed"], "same original16 with declared eight-slot absolute box")
    blocked, dual = dual_precheck(rows, bound["dual_proof"], bound["dual_weights"], budget, count, emit)
    if blocked:
        return {"status": "ORIGINAL_DUAL_PROVES_FIXED_H1_BOX_INFEASIBLE", "solver_calls": 0,
                "candidate": None, "quality_execution": "no candidate was generated", "dual": dual}
    A = np.zeros((18251, 9), dtype="<f8")
    b = np.empty(18251, dtype="<f8")
    c = np.zeros(9, dtype="<f8"); c[8] = -1.0
    # Bounds for the saved exact head reference; actual Actor roundoff is checked separately.
    magnitude = {a: sum((abs(x) for x in q[(a-1)*49:a*49]), F(0)) for a in (1, 2)}
    base, e64s = [None]*18251, [None]*18251
    next_row = 0
    for first, last, raw_A, raw_b in matrix_pages():
        need(first == next_row and len(raw_A) == (last-first)*148*8 and len(raw_b) == (last-first)*8,
             "complete original matrix pages")
        for i in range(first, last):
            budget("fixed_Q_exact_row_and_proposal", i)
            row, offset = rows[i], (i-first)*148*8
            value, terms = F(0), 0
            words = struct.unpack_from("<148Q", raw_A, offset)
            for j, word in enumerate(words[:147]):
                count["original_Q_coefficient_words_scanned"] = count.get("original_Q_coefficient_words_scanned", 0) + 1
                active_new_block = row.family == "new_root" and (j//49+1) in (row.target, row.opponent)
                if (word & ((1 << 63)-1)) or active_new_block:
                    coefficient = -f64(word)  # original retained LP contains -A, not A
                    need(abs(coefficient) <= 1, "original tanh/bias coefficient domain")
                    value += coefficient*q[j]; terms += 1
            count["fixed_Q_exact_products"] = count.get("fixed_Q_exact_products", 0) + terms
            need(terms == bound["joint_metadata"][i]["terms"] and
                 f64(words[147]) == int(row.strict), "original row coefficient count and tau sign")
            original_upper = -f64(struct.unpack_from("<Q", raw_b, (i-first)*8)[0])
            need(original_upper == row.original_upper_RHS and row.original_Q_RN32_reserve >= 0
                 and original_upper >= row.rhs + row.original_Q_RN32_reserve,
                 "old RHS contains old Q RN32 reserve; not fixed-parent execution error")
            old_previous = bound["old_previous_RHS"][i]
            need(old_previous < row.rhs + row.original_Q_RN32_reserve, "original unique ceil64 RHS")
            base[i] = value
            conversion = F(0)
            for j, coefficient in enumerate(row.c):
                converted = float(coefficient)
                need(math.isfinite(converted), "finite non-dyadic C conversion")
                A[i, j] = -converted
                conversion += abs(F.from_float(converted)-coefficient)*H
            A[i, 8] = int(row.strict)
            reserve32 = R32*sum((abs(x) for x in row.c), F(0))
            taps = row.taps
            max_residual = {1: sum((abs(x)*H for x in taps), F(0)),
                            2: (abs(taps[0])+abs(taps[1])+abs(taps[4]))*H}
            reserve64 = sum((U64*(magnitude[a]+max_residual[a])+TINY64
                             for a in (row.target, row.opponent) if a in (1, 2)), F(0))
            e64s[i] = reserve64
            rhs = row.rhs-value+reserve32+conversion+reserve64
            upper = ceil64(rhs); b[i] = -upper
            record_row("ASSEMBLY", {"row": i, "source_identity": list(row.identity),
                "original_rhs_exact": str(row.rhs), "fixed_Q_dot_exact": str(value),
                "C_exact": list(map(str, row.c)), "old_future_Q_RN32_reserve_not_reused": str(row.original_Q_RN32_reserve),
                "sidecar_RN32_reserve_exact": str(reserve32), "C_F64_conversion_reserve_exact": str(conversion),
                "ideal_head_reference_RN64_reserve_exact": str(reserve64),
                "actual_Actor_bridge_inferred": False, "proposal_rhs_exact": str(rhs),
                "outward_proposal_RHS_F64_LE": struct.pack("<d", upper).hex(), "strict": row.strict})
        next_row = last
    need(next_row == 18251 and count["original_Q_coefficient_words_scanned"] == 2682897
         and count["fixed_Q_exact_products"] == 915173, "fixed full original coefficient work")
    count.setdefault("retained_numeric_array_bytes", 0)
    pages = []
    for first in range(0, 18251, 256):
        last = min(first+256, 18251)
        pages.append({"first": first, "last": last,
            "A": retention.record_array(np, "FKEEP_A_%05d" % first, A[first:last], write_bytes, count),
            "b": retention.record_array(np, "FKEEP_b_%05d" % first, b[first:last], write_bytes, count)})
    bounds = ((-1.0, 1.0),)*8 + ((0.0, 1.0),)
    emit("FKEEP_ACTUAL_PROBLEM.json", {"rows": 18251, "columns": 9, "parameters": 8,
         "original_box_rows_inherited_and_not_duplicated": 294, "original_total_constraints": 18545,
         "method": METHOD, "options": OPTIONS, "bounds": bounds, "matrix_pages": pages,
         "objective": retention.record_array(np, "FKEEP_OBJECTIVE", c, write_bytes, count),
         "sense": "min -tau; -Ctilde*z + strict*tau <= -ceil64(b-AqR3+Ez+Ematrix+E64ref)",
         "old_Q_RN32_reserve_reused": False, "fixed_original_Q_F64_bytes": True,
         "coefficient_rescaling": False, "actual_Actor_bridge_required_separately": True})
    need(count.get("solver_calls_started", 0) == 0, "one fixed LP call")
    budget("before_unique_LP", 0); count["solver_calls_started"] = 1
    caught = []
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = linprog(c, A_ub=A, b_ub=b, bounds=bounds, method=METHOD, options=dict(OPTIONS))
        count["solver_calls_returned"] = 1
    except BaseException as error:
        emit("SOLVER_EXCEPTION.json", {"type": type(error).__name__, "message": str(error),
             "no_retry": True, "warnings": [str(w.message) for w in caught]})
        raise
    emit("SOLVER_RETURN_ORIGINAL.json", {"fields": retention.retain_result(np, result, write_bytes, count),
         "warnings": [{"category": type(w.message).__name__, "message": str(w.message),
                       "filename": w.filename, "lineno": w.lineno} for w in caught],
         "no_tolerance_or_status_is_exact_proof": True})
    endpoint = result.get("x")
    valid = isinstance(endpoint, np.ndarray) and endpoint.shape == (9,) and endpoint.dtype.str == "<f8"
    if valid:
        valid = bool(np.isfinite(endpoint).all())
    if not valid:
        return {"status": "NO_FINITE_SOLE_ENDPOINT", "candidate": None, "solver_calls": 1,
                "full_F32_infeasibility_proved": False}
    raw = endpoint.tobytes()
    write_bytes("SOLE_ENDPOINT_9.f64le", raw)
    stored = [0]*10
    endpoint_in_box = True
    for j, flat in enumerate(EDITABLE):
        original_word = struct.unpack_from("<Q", raw, 8*j)[0]
        endpoint_in_box = (abs(f64(original_word)) <= 1) and endpoint_in_box
        word = rounding.round_f64_word_to_f32(original_word)
        rounding.verify_nearest_even(original_word, word)
        stored[flat] = word
        count["unique_sidecar_RN32_calls"] = count.get("unique_sidecar_RN32_calls", 0)+1
        record_row("STORAGE", {"coordinate": j, "flat": flat, "original_endpoint_F64_word": format(original_word, "016x"),
            "actual_F32_word": format(word, "08x"), "nearest_even_verified": True})
    write_bytes("SOLE_STORED_SIDECAR_10.f32le", struct.pack("<10I", *stored))
    values = [f64(rounding.lift_f32_word_to_f64(stored[flat])) for flat in EDITABLE]
    tau = f64(struct.unpack_from("<Q", raw, 64)[0])
    square = sum((v*v for v in values), F(0))
    storage_pass = all(abs(v) <= H for v in values) and stored[7] == stored[8] == 0
    global_pass = D+square <= 16
    failed_original, failed_ref_round, failed_tau = [], [], []
    for i, row in enumerate(rows):
        budget("actual_stored_exact_comparison", i)
        delta = sum((a*z for a, z in zip(row.c, values)), F(0))
        lhs = base[i]+delta
        original_ok = lhs > row.rhs if row.strict else lhs >= row.rhs
        ref_ok = lhs > row.rhs+e64s[i] if row.strict else lhs >= row.rhs+e64s[i]
        tau_ok = tau > 0 and lhs >= row.rhs+e64s[i]+int(row.strict)*tau
        if not original_ok: failed_original.append(i)
        if not ref_ok: failed_ref_round.append(i)
        if not tau_ok: failed_tau.append(i)
        record_row("EXACT_VALIDATION", {"row": i, "source_identity": list(row.identity), "lhs_exact": str(lhs),
            "original_rhs_exact": str(row.rhs), "strict": row.strict, "original_pass": original_ok,
            "ideal_reference_RN64_pass": ref_ok, "retained_positive_tau_pass": tau_ok})
    report = {"status": "SOLE_STORED_ENDPOINT_CHECKED", "solver_calls": 1,
        "original_endpoint_in_closed_box": endpoint_in_box, "actual_storage_passed": storage_pass,
        "sidecar_squared_norm_exact": str(square), "original_head_squared_distance_exact": str(D),
        "zero_extended_research_norm_squared_exact": str(D+square), "same_16_bound_passed": global_pass,
        "tau_exact": str(tau), "original_failed_rows": failed_original,
        "ideal_reference_RN64_failed_rows": failed_ref_round, "retained_positive_tau_failed_rows": failed_tau,
        "original_Q_box_checks_inherited_unchanged": 147, "original_Q_box_inequalities": 294,
        "original_total_constraints": 18545, "owner_global_budget_approved": False,
        "exact_saved_system_passed": storage_pass and global_pass and not failed_original,
        "actual_policy_or_NDU_passed": False, "no_repair_clipping_or_second_point": True}
    emit("SOLE_CANDIDATE_EXACT_RESULT.json", report)
    # A valid stored domain point is evaluated once even if saved-system comparisons fail.
    # No numerical failure triggers a replacement endpoint, training, or radius change.
    return {**report, "candidate": tuple(stored) if storage_pass and global_pass else None,
            "fixed_Q_row_dots": tuple(base), "rows": rows}
