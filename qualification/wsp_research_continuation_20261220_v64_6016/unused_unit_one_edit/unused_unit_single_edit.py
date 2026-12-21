"""One finite LP for the preregistered zero-unit intervention.

This module has no import-time numerical work. It receives training features
and logits only; there is no test-data argument, search loop, or retry path.
The caller owns input digests, model inference, storage and the actual gate.
"""

from __future__ import annotations

import hashlib
import time
import warnings
from fractions import Fraction


DESIGN_SHA256 = "d9d9c959bb6335cfe9a606d02c9bc895682516d167b6fa151e0f7758a24436f0"
EPSILON = 2.0 ** -20
RADIUS_CAP = 4.0


def _array_record(value):
    import numpy as np
    a = np.ascontiguousarray(value)
    return {"shape": list(a.shape), "dtype": str(a.dtype),
            "sha256": hashlib.sha256(a.tobytes()).hexdigest()}


def _rational_residual(row, bound, vector):
    value = Fraction.from_float(float(bound))
    for a, x in zip(row, vector):
        value -= Fraction.from_float(float(a)) * Fraction.from_float(float(x))
    return value


def propose(hidden1, base_logits, labels):
    """Return one rounded proposal and a complete training-only LP record.

    hidden1 is the original first hidden layer, shape (32,18), in F64.
    base_logits is the original classifier output, shape (32,2), in F64.
    labels is the original training split in its frozen order, in {0,1}.
    A proposal has 19 F32-lifted incoming/bias values and two exact outgoing
    weights. It does not constitute an accepted model: gate_actual must pass.
    """
    import numpy as np
    from scipy.optimize import linprog

    h = np.asarray(hidden1)
    logits = np.asarray(base_logits)
    y = np.asarray(labels)
    if h.shape != (32, 18) or logits.shape != (32, 2) or y.shape != (32,):
        raise ValueError("frozen training shapes differ")
    if h.dtype != np.float64 or logits.dtype != np.float64:
        raise ValueError("training features and base logits must be F64")
    if y.dtype.kind not in "iu" or not np.isin(y, [0, 1]).all():
        raise ValueError("binary integer training labels required")
    if not np.isfinite(h).all() or not np.isfinite(logits).all() or (h < 0).any():
        raise ValueError("invalid original ReLU features/logits")
    predicted = logits.argmax(axis=1)
    correct = predicted == y
    errors = np.flatnonzero(~correct)
    record = {"schema": "wsp_unused_unit_single_lp_v1", "design_sha256": DESIGN_SHA256,
              "input": {"hidden1": _array_record(h), "base_logits": _array_record(logits),
                        "labels": _array_record(y)},
              "base_correct": int(correct.sum()), "base_predictions": predicted.tolist(),
              "protected_indices": np.flatnonzero(correct).tolist(),
              "solver_calls": 0, "target_epsilon_hex": EPSILON.hex(),
              "radius_cap_hex": RADIUS_CAP.hex(), "test_data_used": False}
    if len(errors) == 0:
        record.update(status="NO_TRAINING_ERROR_NO_EDIT", proposed=False)
        return None, record

    target = int(errors[0])
    sign = 1 if int(y[target]) == 1 else -1
    gap = logits[:, 1] - logits[:, 0]
    if not np.isfinite(gap).all():
        raise ValueError("nonfinite binary logit difference")
    phi = np.column_stack([h, np.ones(32, dtype=np.float64)])
    rows, bounds, descriptions = [], [], []

    def add_row(coefficients, bound, description):
        rows.append(list(map(float, coefficients)))
        bounds.append(float(bound))
        descriptions.append(description)

    # g_new = g_old + sign * max(phi @ v, 0). Target is initially wrong.
    target_lower = EPSILON - sign * float(gap[target])
    if not target_lower > 0 or not np.isfinite(target_lower):
        raise ValueError("target lower bound contradicts original prediction")
    add_row([*-phi[target], 0.0], -target_lower,
            {"kind": "target", "train_index": target, "lower_hex": target_lower.hex()})

    for i in np.flatnonzero(correct):
        i = int(i)
        if int(y[i]) == int(y[target]):
            continue  # A nonnegative residual moves towards this same class.
        cap = -sign * float(gap[i])
        reserve = min(cap / 2.0, EPSILON) if int(y[i]) == 1 else 0.0
        cap -= reserve
        if cap < 0 or not np.isfinite(cap):
            raise ValueError("protected opposite-class bound is invalid")
        add_row([*phi[i], 0.0], cap,
                {"kind": "protect_opposite", "train_index": i,
                 "class": int(y[i]), "cap_hex": cap.hex(), "reserve_hex": reserve.hex()})

    for j in range(19):
        for side in (1.0, -1.0):
            row = [0.0] * 20
            row[j], row[19] = side, -1.0
            add_row(row, 0.0, {"kind": "linfinity", "coordinate": j, "side": int(side)})

    A = np.asarray(rows, dtype=np.float64)
    b = np.asarray(bounds, dtype=np.float64)
    if A.shape[1] != 20 or len(A) > 70 or not np.isfinite(A).all() or not np.isfinite(b).all():
        raise ValueError("finite LP domain violated")
    objective = np.zeros(20, dtype=np.float64)
    objective[19] = 1.0
    options = {"presolve": True, "time_limit": 2.0, "maxiter": 500,
               "primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9,
               "threads": 1, "random_seed": 0}
    record.update(target=target, target_label=int(y[target]), sign=sign,
                  target_base_gap_hex=float(gap[target]).hex(), rows=descriptions,
                  A_ub=A.tolist(), b_ub=b.tolist(), objective=objective.tolist(),
                  variable_bounds=[[-4.0, 4.0]] * 19 + [[0.0, 4.0]],
                  method="highs-ds", options=options, max_rows=70)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        record["solver_calls"] = 1
        result = linprog(objective, A_ub=A, b_ub=b,
                         bounds=[(-4.0, 4.0)] * 19 + [(0.0, 4.0)],
                         method="highs-ds", options=options)
    record["solver_wall_seconds"] = time.monotonic() - start_wall
    record["solver_cpu_seconds"] = time.process_time() - start_cpu
    record["warnings"] = [str(q.message) for q in caught]
    record["solver"] = {"status": int(result.status), "success": bool(result.success),
                        "message": str(result.message), "nit": None if result.nit is None else int(result.nit),
                        "fun": None if result.fun is None else float(result.fun),
                        "x": None if result.x is None else np.asarray(result.x).tolist()}
    for group in ("ineqlin", "lower", "upper"):
        values = getattr(result, group, None)
        record["solver"][group] = None if values is None else {
            key: None if getattr(values, key, None) is None else np.asarray(getattr(values, key)).tolist()
            for key in ("residual", "marginals")}
    if not result.success or result.x is None:
        record.update(status="SOLVER_REJECTED_NO_CANDIDATE", proposed=False)
        return None, record
    x = np.asarray(result.x, dtype=np.float64)
    if x.shape != (20,) or not np.isfinite(x).all():
        record.update(status="NONFINITE_ENDPOINT_REJECTED", proposed=False)
        return None, record

    # The only storage conversion. There is no clipping or nextafter repair.
    incoming32 = x[:19].astype(np.float32)
    incoming = incoming32.astype(np.float64)
    outgoing = np.asarray([-sign / 2.0, sign / 2.0], dtype=np.float64)
    radius = float(np.max(np.abs(incoming)))
    exact_vector = [*incoming, radius]
    residuals = [_rational_residual(row, bound, exact_vector) for row, bound in zip(rows, bounds)]
    record["stored"] = {"incoming_f32_words": [f"{int(v):08x}" for v in incoming32.view(np.uint32)],
                        "incoming_f64_hex": [float(v).hex() for v in incoming],
                        "outgoing_f64_hex": [float(v).hex() for v in outgoing],
                        "radius_hex": radius.hex(),
                        "exact_constraint_residuals": [{"numerator": str(v.numerator),
                                                         "denominator": str(v.denominator)} for v in residuals],
                        "negative_constraints": [j for j, v in enumerate(residuals) if v < 0],
                        "all_lp_constraints_after_rounding": all(v >= 0 for v in residuals)}
    if not np.isfinite(incoming).all() or radius > RADIUS_CAP:
        record.update(status="STORAGE_DOMAIN_REJECTED", proposed=False)
        return None, record
    record.update(status="ONE_CANDIDATE_AWAITS_ACTUAL_GATE", proposed=True)
    return {"incoming": incoming, "outgoing": outgoing}, record


def patch_arrays(original_W, original_b, proposal):
    """Copy the baseline; modify only W1[7,:], b1[7], W2[:,7]."""
    import numpy as np
    shapes = [(18, 10), (8, 18), (2, 8)]
    if len(original_W) != 3 or len(original_b) != 3:
        raise ValueError("frozen depth differs")
    for w, b, shape in zip(original_W, original_b, shapes):
        if w.shape != shape or b.shape != (shape[0],) or w.dtype != np.float64 or b.dtype != np.float64:
            raise ValueError("frozen architecture/dtype differs")
        if not np.isfinite(w).all() or not np.isfinite(b).all():
            raise ValueError("nonfinite baseline")
    zero_words = np.concatenate([original_W[1][7], original_b[1][7:8], original_W[2][:, 7]])
    if not (zero_words.view(np.uint64) == 0).all():
        raise ValueError("the preregistered unit is not exactly positive zero")
    incoming, outgoing = proposal["incoming"], proposal["outgoing"]
    if incoming.shape != (19,) or outgoing.shape != (2,):
        raise ValueError("proposal shape differs")
    W = [w.copy() for w in original_W]
    b = [z.copy() for z in original_b]
    W[1][7, :] = incoming[:18]
    b[1][7] = incoming[18]
    W[2][:, 7] = outgoing
    return W, b


def gate_actual(original_W, original_b, edited_W, edited_b, old_logits, new_logits, labels, target):
    """The sole acceptance gate, after one ordinary F64 training forward."""
    import numpy as np
    if old_logits.shape != (32, 2) or new_logits.shape != (32, 2) or labels.shape != (32,):
        raise ValueError("actual training gate shapes differ")
    error_indices = np.flatnonzero(old_logits.argmax(axis=1) != labels)
    if len(error_indices) == 0 or int(target) != int(error_indices[0]):
        raise ValueError("actual target is not the frozen first original error")
    finite = all(np.isfinite(z).all() for z in edited_W + edited_b + [new_logits])
    masks_W = [np.zeros_like(w, dtype=bool) for w in original_W]
    masks_b = [np.zeros_like(b, dtype=bool) for b in original_b]
    masks_W[1][7, :] = True
    masks_b[1][7] = True
    masks_W[2][:, 7] = True
    changed, outside_changed = 0, 0
    for old, new, allowed in zip(original_W + original_b, edited_W + edited_b, masks_W + masks_b):
        different = old.view(np.uint64) != new.view(np.uint64)
        changed += int(different.sum())
        outside_changed += int((different & ~allowed).sum())
    incoming = np.concatenate([edited_W[1][7], edited_b[1][7:8]])
    storage = np.array_equal(incoming, incoming.astype(np.float32).astype(np.float64))
    domain = bool(np.isfinite(incoming).all() and (np.abs(incoming) <= RADIUS_CAP).all())
    sign = 1 if int(labels[target]) == 1 else -1
    outgoing = np.array_equal(edited_W[2][:, 7], [-sign / 2.0, sign / 2.0])
    old_pred, new_pred = old_logits.argmax(axis=1), new_logits.argmax(axis=1)
    old_correct, new_correct = old_pred == labels, new_pred == labels
    regressions = np.flatnonzero(old_correct & ~new_correct).tolist()
    gains = np.flatnonzero(~old_correct & new_correct).tolist()
    target_correct = bool(new_correct[target])
    margin = sign * float(new_logits[target, 1] - new_logits[target, 0])
    accepted = bool(finite and outside_changed == 0 and changed <= 21 and storage and domain and
                    outgoing and target_correct and not regressions)
    return {"accepted": accepted, "finite": bool(finite), "changed_values": changed,
            "outside_support_changed": outside_changed, "f32_lifted_incoming": bool(storage),
            "domain": domain, "outgoing_exact": bool(outgoing), "target_correct": target_correct,
            "target_signed_margin_hex": margin.hex(), "train_regressions": regressions,
            "train_gains": gains, "train_correct_before": int(old_correct.sum()),
            "train_correct_after": int(new_correct.sum()), "new_predictions": new_pred.tolist()}
