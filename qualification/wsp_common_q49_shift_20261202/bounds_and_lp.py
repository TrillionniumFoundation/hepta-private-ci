"""RN preimage box and possible-top outer halfspaces, with no discrete selectors."""
from fractions import Fraction as F
import math
import ctypes
import numpy as np
from scipy import sparse
from inputs import acts, outward, write

UNIT = F(1, 2**53)
TINY = F(1, 2**1074)
GAMMA = F(100, 2**53 - 100)


def primitive_admission():
    assert ctypes.CDLL(None).fegetround() == 0
    minimum = np.asarray([1], dtype="<u8").view("<f8")[0]
    probes = {
        "smallest_subnormal_times_one": int(np.multiply(minimum, np.float64(1.)).view(np.uint64)),
        "smallest_subnormal_plus_itself": int(np.add(minimum, minimum).view(np.uint64)),
        "minimum_normal_times_half": int(np.multiply(np.float64(np.finfo(np.float64).tiny), np.float64(.5)).view(np.uint64)),
        "nearest_even_one_plus_half_ulp": int(np.add(np.float64(1.), np.float64(2**-53)).view(np.uint64)),
    }
    assert probes == {"smallest_subnormal_times_one": 1, "smallest_subnormal_plus_itself": 2,
                      "minimum_normal_times_half": 1 << 51, "nearest_even_one_plus_half_ulp": 0x3ff0000000000000}
    return {"rounding_mode": 0, "primitive_probe_words": probes,
            "probe_model_forward_calls": 0, "floating_environment_changed": False}


def admit_box(problem, out):
    q0 = problem["q0"].reshape(3, 49)
    lows = problem["lower"].reshape(3, 49)
    highs = problem["upper"].reshape(3, 49)
    u_lo, u_hi = np.empty(49), np.empty(49)
    inverse_intervals = []
    for j in range(49):
        lower, upper = [], []
        for i in range(3):
            q, a, b = map(float, (q0[i, j], lows[i, j], highs[i, j]))
            pa, nb = math.nextafter(a, -math.inf), math.nextafter(b, math.inf)
            assert all(math.isfinite(x) for x in (q, a, b, pa, nb))
            lower.append((F(pa) + F(a)) / 2 - F(q))
            upper.append((F(b) + F(nb)) / 2 - F(q))
        a, b = max(lower), min(upper)
        assert a <= 0 <= b
        u_lo[j], u_hi[j] = outward(a, False), outward(b, True)
        inverse_intervals.append({"coordinate": j, "lower_exact": str(a), "upper_exact": str(b),
                                  "lower_word_hex": float(u_lo[j]).hex(), "upper_word_hex": float(u_hi[j]).hex()})
    rho, maximum, eta, checks = [], [], [], 0
    for i in range(3):
        rr, mm = [], []
        for j in range(49):
            q = F(float(q0[i, j]))
            a, b = q + F(float(u_lo[j])), q + F(float(u_hi[j]))
            exact_lower_rn, exact_upper_rn = float(a), float(b)
            assert math.isfinite(exact_lower_rn) and math.isfinite(exact_upper_rn)
            # Numeric equality suffices for the real enclosure; signed-zero words
            # remain separate in the actual serialized checkpoint.
            assert float(np.add(q0[i, j], u_lo[j])) == exact_lower_rn
            assert float(np.add(q0[i, j], u_hi[j])) == exact_upper_rn
            checks += 2
            rr.append(UNIT * max(abs(a), abs(b)) + TINY / 2)
            mm.append(max(abs(F(exact_lower_rn)), abs(F(exact_upper_rn))))
        old_abs = sum((abs(F(float(v))) for v in q0[i]), F(0))
        new_abs = sum(mm, F(0))
        assert (1 + GAMMA) * max(old_abs, new_abs) < F(2)**1023
        error = GAMMA * (old_abs + new_abs) + 200 * (1 + GAMMA) * TINY + sum(rr, F(0))
        enclosing = outward(error, True)
        assert enclosing > 0 and F(enclosing) >= error
        rho.append(rr)
        maximum.append(mm)
        eta.append(F(enclosing))
    assert np.all(np.isfinite(u_lo)) and np.all(np.isfinite(u_hi))
    record = {"schema": "hepta.common-q49.rn-inverse-domain.v1",
              "joint_radius2_exact": str(problem["total2"]), "fixed_B_delta2_exact": str(problem["bdelta2"]),
              "remaining_Q_radius2_exact": str(problem["remaining2"]),
              "u_box": inverse_intervals,
              "serialization_rho_exact": [[str(v) for v in row] for row in rho],
              "serialized_weight_abs_bounds_exact": [[str(v) for v in row] for row in maximum],
              "eta_enclosing_words_exact": [str(v) for v in eta],
              "eta_f64_hex": [float(v).hex() for v in eta],
              "gamma100_exact": str(GAMMA), "endpoint_parameter_RN_checks": checks,
              "every_norm_qualified_finite_common_shift_in_box": True,
              "sqrt3_shortcut_used": False, "source_hidden_abs_bound": 1,
              "old_capture_identity_is_input_premise_then_actual_gate": True}
    write(out / "ROUNDING_DOMAIN.json", record)
    np.savez_compressed(out / "COMMON_SHIFT_DOMAIN.private.npz", original_Q=q0, u_lower=u_lo,
                        u_upper=u_hi, eta=np.asarray([float(v) for v in eta]))
    return u_lo, u_hi, eta


def construct(problem, out, protocol, budget):
    u_lo, u_hi, eta = admit_box(problem, out)
    H, safe, legal = problem["H"], problem["safe"], problem["legal"]
    count = len(H)
    kinds = np.zeros(count, dtype=np.uint8)
    possible = np.zeros(count, dtype=np.uint8)
    safe_possible = np.zeros(count, dtype=np.uint8)
    fixed_actions = np.zeros(count, dtype=np.uint8)
    rhs = np.zeros(count, dtype=np.float64)
    witnesses = []
    ambiguous, mixed, both_safe, terminal_only = 0, 0, 0, 0
    for k in range(count):
        if k % 128 == 0:
            budget()
        fixed_values = {0: 0., 4: float(problem["new_terminal"][k, 0]), 5: float(problem["new_terminal"][k, 1])}
        assert int(legal[k]) & 49 == 49
        f = max((0, 4, 5), key=lambda a: (fixed_values[a], -a))
        fixed_actions[k] = f
        fixed_safe = bool(int(safe[k]) & (1 << f))
        q = [a for a in (1, 2, 3) if int(legal[k]) & (1 << a)]
        if not q:
            terminal_only += 1
            if fixed_safe:
                continue
            tops, st = [], []
        else:
            lower = {a: F(float(problem["old_scores"][k, a])) - eta[a - 1] for a in q}
            upper = {a: F(float(problem["old_scores"][k, a])) + eta[a - 1] for a in q}
            max_lower = max(lower.values())
            tops = [a for a in q if upper[a] >= max_lower]
            assert tops
            st = [a for a in tops if int(safe[k]) & (1 << a)]
            possible[k] = sum(1 << a for a in tops)
            safe_possible[k] = sum(1 << a for a in st)
            ambiguous += int(len(tops) > 1)
            mixed += int(bool(st) and len(st) < len(tops))
        if fixed_safe and st:
            both_safe += 1
        elif fixed_safe:
            kinds[k] = 1
            rhs[k] = outward(F(fixed_values[f]) - max(lower.values()), True)
        elif st:
            kinds[k] = 2
            # Lower t>=L becomes -H.u<=-L, outward upper rounding.
            rhs[k] = outward(max(upper[a] for a in st) - F(fixed_values[f]), True)
        else:
            kinds[k] = 3
            witnesses.append({"global_state": k, "legal_mask": int(legal[k]), "safe_mask": int(safe[k]),
                              "fixed_winner": f, "fixed_score_hex": fixed_values[f].hex(),
                              "possible_Q": tops, "safe_possible_Q": st,
                              "captured_Q_hex": [float(problem["old_scores"][k, a]).hex() for a in q],
                              "legal_Q": q, "eta_exact": [str(x) for x in eta],
                              "claim": "No locally nonnegative-A common shift in the admitted full-norm outer u-box, under old-program premises."})
    np.savez_compressed(out / "STATE_CLASSIFICATION.private.npz", row_kind=kinds, possible_Q_mask=possible,
                        safe_possible_Q_mask=safe_possible, fixed_winner=fixed_actions, upper_rhs=rhs)
    classification = {"states": count, "upper_rows": int(np.count_nonzero(kinds == 1)),
                      "lower_rows": int(np.count_nonzero(kinds == 2)), "analytic_impossible_states": len(witnesses),
                      "both_sides_possible_safe": both_safe, "terminal_only_states": terminal_only,
                      "multiple_possible_top_Q_states": ambiguous, "mixed_safe_unsafe_possible_top_Q_states": mixed,
                      "all_states_retained": True, "grouping_used": False}
    write(out / "CLASSIFICATION.json", classification)
    write(out / "ANALYTIC_IMPOSSIBILITY_WITNESSES.private.json", witnesses)
    if witnesses:
        return None, classification
    active = np.flatnonzero((kinds == 1) | (kinds == 2))
    rows = 98 + len(active)
    entries = 196 + int(np.count_nonzero(H[active]))
    assert rows <= protocol["resources"]["rows_max"] and entries <= protocol["resources"]["stored_coefficients_max"]
    values = np.empty(entries, dtype=np.float64)
    indices = np.empty(entries, dtype=np.int32)
    indptr = np.empty(rows + 1, dtype=np.int32)
    b = np.zeros(rows, dtype=np.float64)
    state_index = np.full(rows, -1, dtype=np.int32)
    cursor = 0
    indptr[0] = 0
    for j in range(49):
        for sign in (1., -1.):
            row = 2 * j + int(sign < 0)
            indices[cursor:cursor+2] = [j, 49+j]
            values[cursor:cursor+2] = [sign, -1.]
            cursor += 2
            indptr[row+1] = cursor
    for row, k in enumerate(active, start=98):
        nz = np.flatnonzero(H[k])
        sign = 1. if kinds[k] == 1 else -1.
        end = cursor + len(nz)
        indices[cursor:end] = nz
        values[cursor:end] = sign * H[k, nz]
        b[row] = rhs[k]
        state_index[row] = k
        cursor = end
        indptr[row+1] = cursor
    assert cursor == entries
    csr = sparse.csr_array((values, indices, indptr), shape=(rows, 98))
    matrix = csr.tocsc()
    matrix.sort_indices()
    del csr, values, indices, indptr
    assert matrix.indices.dtype == np.int32 and matrix.indptr.dtype == np.int32
    assert np.isfinite(matrix.data).all() and np.isfinite(b).all()
    z_hi = np.maximum(np.abs(u_lo), np.abs(u_hi))
    lower = np.r_[u_lo, np.zeros(49)]
    upper = np.r_[u_hi, z_hi]
    bounds = np.column_stack([lower, upper])
    objective = np.r_[np.zeros(49), np.ones(49)]
    sparse.save_npz(out / "LP_CSC.private.npz", matrix, compressed=True)
    np.savez_compressed(out / "LP_METADATA.private.npz", objective=objective, bounds=bounds,
                        rhs=b, row_state=state_index, original_Q=problem["q0"])
    construction = {"rows": rows, "variables": 98, "weight_shift_variables": 49,
                    "continuous_absolute_value_auxiliaries": 49, "selector_binaries": 0,
                    "stored_coefficients": entries,
                    "matrix_bytes": matrix.data.nbytes + matrix.indices.nbytes + matrix.indptr.nbytes,
                    "L2_ball_in_solver": False, "first_index_ties_relaxed_only_in_outer_LP": True,
                    "all_states_covered": count, "classifications": classification,
                    "minimum_L2_or_NDU_claimed": False}
    write(out / "CONSTRUCTION.json", construction)
    return (objective, matrix, b, bounds), construction


def exact_endpoint_diagnostics(endpoint, matrix, rhs, bounds, out, budget):
    csr = matrix.tocsr()
    x = [F(float(v)) for v in endpoint]
    counts = {"epigraph_rows": 0, "state_necessary_rows": 0, "u_bounds": 0, "z_bounds": 0}
    maxima = {name: F(0) for name in counts}
    examples = {name: [] for name in counts}

    def violation(kind, index, residual):
        if residual <= 0:
            return
        counts[kind] += 1
        maxima[kind] = max(maxima[kind], residual)
        if len(examples[kind]) < 8:
            examples[kind].append({"index": index, "violation_exact": str(residual)})

    for i in range(csr.shape[0]):
        if i % 128 == 0:
            budget()
        start, end = csr.indptr[i], csr.indptr[i+1]
        residual = sum((F(float(a)) * x[int(j)] for a, j in zip(csr.data[start:end], csr.indices[start:end])), F(0)) - F(float(rhs[i]))
        violation("epigraph_rows" if i < 98 else "state_necessary_rows", i, residual)
    for j, (lo, hi, value) in enumerate(zip(bounds[:, 0], bounds[:, 1], x)):
        violation("u_bounds" if j < 49 else "z_bounds", j, max(F(float(lo))-value, value-F(float(hi))))
    record = {"exact_violation_counts": counts,
              "maximum_violation_exact": {name: str(value) for name, value in maxima.items()},
              "examples": examples,
              "assembled_F64_rows_violated_exactly": counts["epigraph_rows"] + counts["state_necessary_rows"],
              "variable_bounds_violated_exactly": counts["u_bounds"] + counts["z_bounds"],
              "necessary_outer_conditions_violated": counts["state_necessary_rows"] > 0 or counts["u_bounds"] > 0,
              "objective_epigraph_certificate_violated": counts["epigraph_rows"] > 0 or counts["z_bounds"] > 0,
              "actual_endpoint_modified": False,
              "consistency_rule": "If actual old-program identity, every actual safe winner and exact joint norm pass, any state necessary-row/u-box violation is MATHEMATICAL_CONSISTENCY_FAILURE; prohibit qualification/native submission.",
              "epigraph_residuals_alone_invalidate_actual_candidate": False,
              "exact_optimality_or_infeasibility_certificate": False}
    write(out / "EXACT_ENDPOINT_DIAGNOSTICS.json", record)
    return record
