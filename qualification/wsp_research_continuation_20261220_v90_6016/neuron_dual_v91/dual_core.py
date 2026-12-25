"""One normalized box-dual proposal; exact checks use the sole returned words."""
from fractions import Fraction as F
import struct
import warnings

ROWS, NONZERO, SLOTS, SUPPORT_CAP = 18251, 14734, 8, 32
METHOD = "highs-ds"
OPTIONS = {"presolve": True, "time_limit": 20.0, "maxiter": 1000,
           "primal_feasibility_tolerance": 1e-9,
           "dual_feasibility_tolerance": 1e-9, "threads": 1, "random_seed": 0}
SIGN = 1 << 63
ABS_MASK = SIGN-1


def need(ok, message):
    if not ok:
        raise ValueError(message)


def bounded(value):
    need(abs(value.numerator).bit_length() <= 65536
         and value.denominator.bit_length() <= 65536, "bounded exact accumulated scalar")
    return value


def fraction(text):
    need(type(text) is str and len(text) <= 4096, "bounded saved Fraction text")
    value = F(text)
    need(str(value) == text and abs(value.numerator).bit_length() <= 16384
         and value.denominator.bit_length() <= 16384, "canonical saved Fraction")
    return value


def f64(word):
    sign, exponent, mantissa = word >> 63, (word >> 52) & 2047, word & ((1 << 52)-1)
    need(0 <= word < 1 << 64 and exponent != 2047, "finite original F64 word")
    power = -1074 if exponent == 0 else exponent-1023-52
    if exponent:
        mantissa |= 1 << 52
    if sign:
        mantissa = -mantissa
    return F(mantissa << power) if power >= 0 else F(mantissa, 1 << -power)


def exact(value):
    return {"numerator_hex": hex(value.numerator),
            "denominator_hex": hex(value.denominator)}


def layer(g, rhs, strict_mass):
    maximum = bounded(sum((abs(v) for v in g), F(0)))
    margin = bounded(rhs-maximum)
    return {
        "g_exact": list(map(exact, g)), "weighted_rhs_exact": exact(rhs),
        "h": "1", "box_support_maximum_exact": exact(maximum),
        "margin_exact": exact(margin), "margin_sign": (margin > 0)-(margin < 0),
        "weak_box_conflict": margin > 0,
        "strict_positive_margin_conflict": margin == 0 and strict_mass > 0,
        "g_exactly_zero": all(v == 0 for v in g),
        "independent_of_h_if_conflict": all(v == 0 for v in g)
    }


def run(np, linprog, original_A, original_b, nonzero_indices,
        load_support_row, evidence, retention, budget, count):
    need(original_A.shape == (ROWS, 9) and original_b.shape == (ROWS,)
         and original_A.dtype.str == original_b.dtype.str == "<f8"
         and original_A.flags.c_contiguous and original_b.flags.c_contiguous,
         "same full saved matrix arrays")
    need(bool(np.isfinite(original_A).all()) and bool(np.isfinite(original_b).all()),
         "finite saved numeric problem")
    need(type(nonzero_indices) is tuple and len(nonzero_indices) == NONZERO
         and tuple(sorted(set(nonzero_indices))) == nonzero_indices
         and 0 <= nonzero_indices[0] <= nonzero_indices[-1] < ROWS,
         "fixed original nonzero row axis")
    words_A, words_b = original_A.view("<u8"), original_b.view("<u8")
    tau_words = words_A[:, 8]
    need(bool(((tau_words == 0) | (tau_words == 0x3ff0000000000000)).all())
         and int(np.count_nonzero(tau_words)) == 2506, "original tau direction")
    keep = np.zeros(ROWS, dtype=bool)
    keep[list(nonzero_indices)] = True
    zero = np.flatnonzero(~keep)
    need(len(zero) == 3517 and bool(((words_A[zero, :8] & ABS_MASK) == 0).all())
         and bool((original_b[zero] >= 0).all())
         and bool((original_b[zero[tau_words[zero] != 0]] > 0).all()),
         "saved zero-row reduction preserves weak and positive-tau feasibility")
    m, n = NONZERO, NONZERO+8
    indices = np.asarray(nonzero_indices, dtype="<i8")
    Aub = np.zeros((16, n), dtype="<f8")
    for j in range(8):
        Aub[2*j, :m] = -original_A[indices, j]
        Aub[2*j+1, :m] = original_A[indices, j]
        Aub[2*j:2*j+2, m+j] = -1.0
    bub = np.zeros(16, dtype="<f8")
    Aeq = np.zeros((1, n), dtype="<f8")
    Aeq[0, :m] = 1.0
    beq = np.ones(1, dtype="<f8")
    objective = np.empty(n, dtype="<f8")
    objective[:m] = original_b[indices]
    objective[m:] = 1.0
    count["new_LP_Aub_elements"] = int(Aub.size)
    count["saved_F64_coefficient_sign_changes"] = 8*m
    count["retained_numeric_array_bytes"] = 0
    pages = []
    for first in range(0, 16, 4):
        pages.append({"first": first, "last": first+4,
                      "array": retention.record_array(np, "DUAL_AUB_%02d" % first,
                                Aub[first:first+4], evidence.raw, count)})
    problem = {
        "schema": "saved-eight-slot-normalized-box-dual-v91",
        "method": METHOD, "options": dict(OPTIONS), "lambda_count": m,
        "t_count": 8, "variables": n, "inequality_rows": 16, "equality_rows": 1,
        "nonzero_original_row_indices": list(nonzero_indices),
        "Aub_pages": pages,
        "bub": retention.record_array(np, "DUAL_BUB", bub, evidence.raw, count),
        "Aeq": retention.record_array(np, "DUAL_AEQ", Aeq, evidence.raw, count),
        "beq": retention.record_array(np, "DUAL_BEQ", beq, evidence.raw, count),
        "objective": retention.record_array(np, "DUAL_OBJECTIVE", objective, evidence.raw, count),
        "bounds": {"all_variables": [0.0, None]},
        "sense": "min saved_b^T lambda + sum(t); t >= +/- saved_Ctilde^T lambda",
        "new_saved_parent_response_dots": 0, "coefficient_rescaling": False,
        "positive_tau_not_optimized": True, "maximum_solver_calls": 1
    }
    evidence.json("DUAL_ACTUAL_PROBLEM.json", problem)
    need(count.get("solver_calls_started", 0) == 0, "one independent dual LP")
    budget("before_unique_dual_LP", 0)
    count["solver_calls_started"] = 1
    caught = []
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = linprog(objective, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq,
                             bounds=(0.0, None), method=METHOD, options=dict(OPTIONS))
        count["solver_calls_returned"] = 1
    except BaseException as error:
        evidence.json("DUAL_SOLVER_EXCEPTION.json", {
            "type": type(error).__name__, "message": str(error)[:2000],
            "warnings": [str(w.message) for w in caught], "no_retry": True})
        raise
    evidence.json("DUAL_SOLVER_RETURN_ORIGINAL.json", {
        "fields": retention.retain_result(np, result, evidence.raw, count),
        "warnings": [{"category": type(w.message).__name__, "message": str(w.message),
                      "filename": w.filename, "lineno": w.lineno} for w in caught],
        "floating_solver_status_or_objective_is_not_exact_proof": True})
    budget("after_unique_dual_LP", 0)
    endpoint = result.get("x")
    valid = (isinstance(endpoint, np.ndarray) and endpoint.shape == (n,)
             and endpoint.dtype.str == "<f8" and bool(np.isfinite(endpoint).all()))
    if not valid:
        return {"status": "NO_FINITE_SOLE_DUAL_ENDPOINT", "exact_conflict": False}
    raw = endpoint.tobytes(order="C")
    endpoint_pin = evidence.raw("SOLE_DUAL_ENDPOINT.f64le", raw)
    words = struct.unpack("<%dQ" % n, raw)
    negative = [j for j, w in enumerate(words[:m]) if w & ABS_MASK and w >> 63]
    support = [j for j, w in enumerate(words[:m]) if w & ABS_MASK]
    evidence.json("SOLE_SUPPORT_SELECTION.json", {
        "endpoint": endpoint_pin, "lambda_count": m, "support_count": len(support),
        "support_columns": support, "negative_lambda_columns": negative,
        "support_original_rows": [nonzero_indices[j] for j in support],
        "support_cap": SUPPORT_CAP, "selection": "all nonzero original F64 lambda words",
        "no_threshold_pruning_reconstruction_or_renormalization": True})
    if negative:
        return {"status": "NEGATIVE_RETURNED_LAMBDA", "exact_conflict": False}
    if not support:
        return {"status": "ZERO_RETURNED_LAMBDA", "exact_conflict": False}
    if len(support) > SUPPORT_CAP:
        return {"status": "SUPPORT_EXCEEDS_FIXED_CAP", "support_count": len(support),
                "exact_conflict": False}
    raw_g, guarded_g = [F(0)]*8, [F(0)]*8
    raw_rhs = guarded_rhs = strict_mass = mass = rhs_difference = F(0)
    saved_support = []
    for position, column in enumerate(support):
        budget("exact_sole_weight_support", position)
        original_row = nonzero_indices[column]
        row, reference = load_support_row(original_row)
        need(row["row"] == original_row and len(row["source_identity"]) == 6
             and row["source_identity"][0] == (original_row if original_row < 13165 else original_row-13165)
             and type(row["strict"]) is bool and row["actual_Actor_bridge_inferred"] is False,
             "same original ASSEMBLY identity")
        need(int(row["strict"]) == int(words_A[original_row, 8] != 0),
             "same saved strict direction")
        weight = f64(words[column])
        need(weight > 0, "sole positive original F64 weight")
        raw_c = tuple(fraction(v) for v in row["C_exact"])
        need(len(raw_c) == 8, "all eight original exact coefficients")
        raw_r = bounded(fraction(row["original_rhs_exact"])-fraction(row["fixed_Q_dot_exact"]))
        guarded_c = tuple(-f64(int(v)) for v in words_A[original_row, :8])
        u_word = int(words_b[original_row]) ^ SIGN
        need(struct.pack("<Q", u_word).hex() == row["outward_proposal_RHS_F64_LE"],
             "saved matrix RHS and ASSEMBLY word agree")
        guarded_r = f64(u_word)
        mass = bounded(mass+weight)
        strict_mass = bounded(strict_mass+weight*int(row["strict"]))
        raw_rhs = bounded(raw_rhs+bounded(weight*raw_r))
        guarded_rhs = bounded(guarded_rhs+bounded(weight*guarded_r))
        rhs_difference = bounded(rhs_difference+bounded(weight*(guarded_r-raw_r)))
        for j in range(8):
            raw_g[j] = bounded(raw_g[j]+bounded(weight*raw_c[j]))
            guarded_g[j] = bounded(guarded_g[j]+bounded(weight*guarded_c[j]))
        count["exact_support_products"] = count.get("exact_support_products", 0)+20
        count["raw_fixed_Q_saved_gap_subtractions"] = count.get("raw_fixed_Q_saved_gap_subtractions", 0)+1
        count["saved_fraction_fields_parsed"] = count.get("saved_fraction_fields_parsed", 0)+10
        count["saved_F64_words_decoded"] = count.get("saved_F64_words_decoded", 0)+10
        saved_support.append({
            "original_row": original_row, "dual_lambda_column": column,
            "lambda_F64_LE": struct.pack("<Q", words[column]).hex(),
            "lambda_exact": exact(weight), "source_frame": reference,
            "saved_ASSEMBLY": row,
            "saved_primal_A_row_F64_LE": original_A[original_row].tobytes().hex(),
            "saved_primal_b_word_F64_LE": struct.pack("<Q", int(words_b[original_row])).hex(),
            "raw_rhs_exact": exact(raw_r), "guarded_rhs_exact": exact(guarded_r)
        })
    need(mass > 0 and rhs_difference == guarded_rhs-raw_rhs
         and count["exact_support_products"] == 20*len(support) <= 640,
         "same homogeneous finite support in both layers")
    raw_layer = layer(raw_g, raw_rhs, strict_mass)
    guarded_layer = layer(guarded_g, guarded_rhs, strict_mass)
    proofs = {
        "raw_fixed_R3_declared_h1_box_impossible":
            raw_layer["weak_box_conflict"] or raw_layer["strict_positive_margin_conflict"],
        "guarded_weak_LP_impossible": guarded_layer["weak_box_conflict"],
        "guarded_positive_tau_impossible":
            guarded_layer["weak_box_conflict"] or guarded_layer["strict_positive_margin_conflict"],
        "whole_original16_ball_impossible_inferred": False,
        "actual_Actor_or_NDU_impossibility_inferred": False,
        "variable_old_Q_or_body_families_excluded": False
    }
    evidence.json("EXACT_SOLE_WEIGHT_BOX_CHECK.json", {
        "schema": "two-layer-exact-box-weak-dual-v91",
        "support_count": len(support), "support": saved_support,
        "lambda_mass_exact": exact(mass), "lambda_mass_exactly_one": mass == 1,
        "exact_normalization_required": False, "strict_mass_exact": exact(strict_mass),
        "raw": raw_layer, "guarded": guarded_layer,
        "weighted_guarded_minus_raw_rhs_exact": exact(rhs_difference),
        "guarded_minus_raw_g_exact": [exact(bounded(g-r)) for g, r in zip(guarded_g, raw_g)],
        "proofs": proofs, "old_future_Q_RN32_reserve_reused": False,
        "exact_linear_reconstruction_or_new_solver_calls": 0,
        "model_parameter_candidates": 0, "same_single_returned_support": True})
    budget("after_exact_two_layer_box_check", len(support))
    return {"status": "SOLE_DYADIC_WEIGHT_CHECKS_COMPLETED", "support_count": len(support),
            "proofs": proofs, "lambda_mass_exactly_one": mass == 1,
            "normalization_or_projection_applied": False,
            "original_model_parameter_candidates": 0}
