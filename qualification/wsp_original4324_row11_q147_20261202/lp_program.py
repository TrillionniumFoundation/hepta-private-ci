"""One Q147 action-map LP over cached native repaired hidden and Belief words."""
from fractions import Fraction as F
import hashlib
import os
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
import inputs as inp
import plan_math as pm


def save_arrays(path, **arrays):
    with Path(path).open("xb") as handle:
        np.savez_compressed(handle, **arrays)
        handle.flush()
        os.fsync(handle.fileno())


def construct(data, original_q, out, check):
    phi, targets, legal = data["candidate_hidden"], data["targets"], data["legal"]
    beliefs = data["candidate_belief_scores"]
    n = len(phi)
    assert phi.shape == (n, 49) and beliefs.shape == (n, 2)
    assert np.isfinite(phi).all() and np.all(np.abs(phi) <= 1) and np.all(phi[:, 48] == 1)
    assert np.isfinite(beliefs).all() and np.all(np.abs(beliefs) <= 1)
    assert original_q.shape == (147,) and np.all(np.abs(original_q) <= 8)
    max_rows = 3*n + 294
    continuation_count = int(np.count_nonzero((targets >= 1) & (targets <= 3)))
    terminal_count = int(np.count_nonzero((targets == 4) | (targets == 5)))
    assert continuation_count + terminal_count == n
    max_coefficients = 245*continuation_count + 147*terminal_count + 588
    coefficients = np.empty(max_coefficients, dtype="<f8")
    columns = np.empty(max_coefficients, dtype="<i4")
    pointers = np.empty(max_rows + 1, dtype="<i4")
    rhs = np.empty(max_rows, dtype="<f8")
    state = np.empty(max_rows, dtype="<i4")
    kind = np.empty(max_rows, dtype="u1")
    head_a = np.empty(max_rows, dtype="i1")
    head_b = np.full(max_rows, -1, dtype="i1")
    r = pos = 0
    counts = {"continuation_lower": 0, "Q_competition": 0, "terminal_upper": 0, "epigraph": 0}
    error, margin = F(pm.ERROR_UPPER), pm.MARGIN

    def add(index, row_kind, a, b, blocks, bound):
        nonlocal r, pos
        pointers[r] = pos
        for head, direction in sorted(blocks):
            coefficients[pos:pos+49] = direction * phi[index]
            columns[pos:pos+49] = np.arange(49*head, 49*(head+1), dtype="<i4")
            pos += 49
        rhs[r] = pm.directed(bound, False)
        state[r], kind[r], head_a[r], head_b[r] = index, row_kind, a, b
        r += 1

    for i in range(n):
        if i % 512 == 0:
            check()
        target = int(targets[i])
        assert legal[i, 0] and legal[i, 4] and legal[i, 5]
        if target in (1, 2, 3):
            assert target == int(data["old_actions"][i]) and legal[i, target]
            a = target - 1
            threshold = max(F(0), *(F(float(v)) for v in beliefs[i]))
            add(i, 0, a, -1, [(a, -1)], -threshold-error-margin)
            counts["continuation_lower"] += 1
            for b in range(3):
                if b != a and legal[i, b+1]:
                    add(i, 1, a, b, [(a, -1), (b, 1)], -2*error-margin)
                    counts["Q_competition"] += 1
        else:
            assert target in (4, 5)
            assert legal[i, target]
            threshold = F(float(beliefs[i, target-4]))
            assert threshold > 0 and threshold > F(float(beliefs[i, 5-target]))
            for b in range(3):
                if legal[i, b+1]:
                    add(i, 2, b, -1, [(b, 1)], threshold-error-margin)
                    counts["terminal_upper"] += 1
    action_rows = r
    for j, value in enumerate(original_q):
        for direction in (1, -1):
            pointers[r] = pos
            coefficients[pos:pos+2] = (direction, -1)
            columns[pos:pos+2] = (j, 147+j)
            rhs[r] = direction * value
            state[r], kind[r], head_a[r], head_b[r] = j, 3, direction, -1
            r += 1
            pos += 2
            counts["epigraph"] += 1
    pointers[r] = pos
    matrix = csr_matrix((coefficients[:pos], columns[:pos], pointers[:r+1]), shape=(r, 294), copy=False)
    rhs, state, kind, head_a, head_b = [v[:r] for v in (rhs, state, kind, head_a, head_b)]
    lower = np.r_[np.full(147, -8.), np.zeros(147)].astype("<f8")
    upper = np.r_[np.full(147, 8.), np.full(147, np.inf)].astype("<f8")
    objective = np.r_[np.zeros(147), np.ones(147)].astype("<f8")
    save_arrays(out / "LP_SUPPLIED.private.npz", coefficients=matrix.data, columns=matrix.indices,
        pointers=matrix.indptr, rhs=rhs, lower=lower, upper=upper, objective=objective,
        state_index=state, row_kind=kind, head_a=head_a, head_b=head_b, original_Q=original_q)
    inp.write_json(out / "AFFINE_BOUND.json", {"error_exact": str(pm.ERROR_EXACT),
        "error_upward_word": pm.words([pm.ERROR_UPPER]), "margin_exact": str(margin),
        "cached_native_B_scores_used": True, "new_libm_error_theorem_claimed": False})
    summary = {"states": n, "variables": 294, "Q_variables": 147, "epigraph_variables": 147,
        "rows": r, "action_rows": action_rows, "stored_coefficients": pos, "row_counts": counts,
        "new_model_calls": 0, "same_cached_representation_for_every_constraint": True}
    inp.write_json(out / "CONSTRUCTION.json", summary)
    return matrix, rhs, objective, list(zip(lower, upper)), state, kind, head_a, head_b, summary


def exact_residuals(data, x, rhs, state, kind, head_a, head_b, original_q, out, check):
    assert x.shape == (294,)
    ratios = [pm.ratios(x[49*a:49*(a+1)]) for a in range(3)]
    dots = []
    for i, hidden in enumerate(data["candidate_hidden"]):
        if i % 256 == 0:
            check()
        dots.append([pm.dyadic_dot(hidden, values) for values in ratios])
    lower, upper = np.empty(len(rhs)), np.empty(len(rhs))
    minimum = None
    violations = action_violations = 0
    digest = hashlib.sha256()
    witnesses = []
    for row in range(len(rhs)):
        if row % 512 == 0:
            check()
        index, a = int(state[row]), int(head_a[row])
        if kind[row] == 0:
            lhs = -dots[index][a]
        elif kind[row] == 1:
            lhs = dots[index][int(head_b[row])] - dots[index][a]
        elif kind[row] == 2:
            lhs = dots[index][a]
        else:
            assert kind[row] == 3
            lhs = a*F(float(x[index])) - F(float(x[147+index]))
        residual = F(float(rhs[row])) - lhs
        digest.update((str(residual) + "\n").encode())
        lower[row], upper[row] = pm.directed(residual, False), pm.directed(residual, True)
        if minimum is None or residual < minimum:
            minimum = residual
        if residual < 0:
            violations += 1
            action_violations += kind[row] != 3
            if len(witnesses) < 8:
                witnesses.append({"row": row, "kind": int(kind[row]), "state_or_parameter": index,
                                  "residual_exact": str(residual)})
    box_violations = sum(not -8 <= F(float(v)) <= 8 for v in x[:147])
    nonnegative = all(F(float(v)) >= 0 for v in x[147:])
    report = {"rows_exactly_checked": len(rhs), "all_row_violations": violations,
        "action_row_violations": int(action_violations), "coefficient_box_violations": box_violations,
        "epigraph_nonnegative": nonnegative, "minimum_exact_residual": str(minimum),
        "ordered_residuals_sha256": digest.hexdigest(), "witnesses": witnesses,
        "exact_Q_l1_displacement": str(sum((abs(F(float(a))-F(float(b))) for a,b in zip(x[:147], original_q)), F(0))),
        "exact_inner_feasibility": violations == 0 and box_violations == 0 and nonnegative,
        "native_action_gate_is_independent": True, "exact_optimality_certified": False}
    save_arrays(out / "EXACT_RESIDUALS.private.npz", lower=lower, upper=upper)
    inp.write_json(out / "EXACT_RESIDUAL_AUDIT.private.json", report)
    return report
