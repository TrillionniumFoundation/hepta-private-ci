"""One finite LP for the preregistered zero-unit intervention.

This module has no import-time numerical work. It receives training features
and logits only; there is no test-data argument, search loop, or retry path.
The caller owns input digests, model inference, storage and the actual gate.
"""

from __future__ import annotations

import copy
import hashlib
import time
import warnings
from fractions import Fraction


DESIGN_SHA256 = "25c9a7ec614f91dd86c92ad07ff88ca6c9f864e88978ae93e8c16a2389453161"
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


def _f32_lift_bits(word):
    """Finite IEEE binary32 word -> exact binary64 word, by integers only."""
    if type(word) is not int or not 0 <= word < (1 << 32):
        raise ValueError("F32 word is not an unsigned 32-bit integer")
    sign = (word & 0x80000000) << 32
    exponent, fraction = (word >> 23) & 255, word & 0x7fffff
    if exponent == 255:
        raise ValueError("nonfinite F32 word cannot be lifted")
    if exponent:
        return sign | ((exponent + 896) << 52) | (fraction << 29)
    if fraction == 0:
        return sign
    leading = fraction.bit_length() - 1
    return (sign | ((leading + 874) << 52) |
            ((fraction - (1 << leading)) << (52 - leading)))


def _stored_lift_bits(words):
    """Validate exactly 19 canonical hex words and preserve both zero signs."""
    if not isinstance(words, (list, tuple)) or len(words) != 19:
        raise ValueError("exactly 19 saved F32 words required")
    result = []
    for word in words:
        if (type(word) is not str or len(word) != 8 or
                any(c not in "0123456789abcdef" for c in word)):
            raise ValueError("saved F32 words must be canonical eight-digit hex")
        result.append(_f32_lift_bits(int(word, 16)))
    return tuple(result)


def _le_word_bytes(words):
    return b"".join(int(word).to_bytes(8, "little") for word in words)


def _layer_structure(W, b, label):
    """Check all six arrays before any masks or elementwise comparison."""
    import numpy as np
    shapes = ((18, 10), (8, 18), (2, 8))
    if (not isinstance(W, (list, tuple)) or not isinstance(b, (list, tuple)) or
            len(W) != 3 or len(b) != 3):
        raise ValueError(label + ": exactly three W/b layers required")
    for i in range(3):
        if (not isinstance(W[i], np.ndarray) or not isinstance(b[i], np.ndarray) or
                W[i].shape != shapes[i] or b[i].shape != (shapes[i][0],) or
                W[i].dtype != np.dtype(np.float64) or b[i].dtype != np.dtype(np.float64)):
            raise ValueError(label + ": frozen architecture/native F64 dtype differs")
    return list(W), list(b)


def propose(hidden1, base_logits, labels, *, record_sink):
    """Return one rounded proposal and a complete training-only LP record.

    hidden1 is the original first hidden layer, shape (32,18), in F64.
    base_logits is the original classifier output, shape (32,2), in F64.
    labels is the original training split in its frozen order, in {0,1}.
    A proposal has 19 F32-lifted incoming/bias values and two exact outgoing
    weights. It does not constitute an accepted model: gate_actual must pass.
    record_sink(phase, record) must durably retain each independent snapshot.
    It is mandatory: a failed pre-call write prevents the solver call.
    Solver/rounding exceptions are recorded and re-raised, never retried.
    """
    import numpy as np
    from scipy.optimize import linprog

    if not callable(record_sink):
        raise TypeError("a durable record_sink callback is required")

    def checkpoint(phase):
        record_sink(phase, copy.deepcopy(record))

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
    record = {"schema": "wsp_unused_unit_single_lp_v2", "design_sha256": DESIGN_SHA256,
              "input": {"hidden1": _array_record(h), "base_logits": _array_record(logits),
                        "labels": _array_record(y)},
              "base_correct": int(correct.sum()), "base_predictions": predicted.tolist(),
              "protected_indices": np.flatnonzero(correct).tolist(),
              "solver_calls": 0, "solver_returns": 0, "rn32_calls": 0, "rn32_returns": 0,
              "target_epsilon_hex": EPSILON.hex(),
              "radius_cap_hex": RADIUS_CAP.hex(), "test_data_used": False}
    if len(errors) == 0:
        record.update(status="NO_TRAINING_ERROR_NO_EDIT", proposed=False)
        checkpoint("NO_TRAINING_ERROR")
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
    record.update(status="LP_ASSEMBLED_AWAITS_SINGLE_CALL", proposed=False,
                  solver_intended_calls=1)
    checkpoint("LP_ASSEMBLED")
    start_wall, start_cpu = time.monotonic(), time.process_time()
    caught, solver_failed = [], False
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            record["solver_calls"] = 1
            result = linprog(objective, A_ub=A, b_ub=b,
                             bounds=[(-4.0, 4.0)] * 19 + [(0.0, 4.0)],
                             method="highs-ds", options=options)
            record["solver_returns"] = 1
    except BaseException as exc:
        solver_failed = True
        record.update(status="SOLVER_EXCEPTION_NO_CANDIDATE", proposed=False,
                      exception={"type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        record["solver_wall_seconds"] = time.monotonic() - start_wall
        record["solver_cpu_seconds"] = time.process_time() - start_cpu
        record["warnings"] = [str(q.message) for q in caught]
        if solver_failed:
            checkpoint("SOLVER_EXCEPTION")
    record["solver"] = {"status": int(result.status), "success": bool(result.success),
                        "message": str(result.message), "nit": None if result.nit is None else int(result.nit),
                        "fun": None if result.fun is None else float(result.fun),
                        "x": None if result.x is None else np.asarray(result.x).tolist()}
    for group in ("ineqlin", "lower", "upper"):
        values = getattr(result, group, None)
        record["solver"][group] = None if values is None else {
            key: None if getattr(values, key, None) is None else np.asarray(getattr(values, key)).tolist()
            for key in ("residual", "marginals")}
    checkpoint("SOLVER_RETURNED")
    if not result.success or result.x is None:
        record.update(status="SOLVER_REJECTED_NO_CANDIDATE", proposed=False)
        checkpoint("SOLVER_REJECTED")
        return None, record
    x = np.asarray(result.x, dtype=np.float64)
    if x.shape != (20,) or not np.isfinite(x).all():
        record.update(status="NONFINITE_ENDPOINT_REJECTED", proposed=False)
        checkpoint("ENDPOINT_REJECTED")
        return None, record

    # The only F32 conversion. Retain its words before any Fraction residual.
    # The F64 lift is an integer bit mapping, not another floating conversion.
    round_caught, round_failed = [], False
    record["rn32_calls"] = 1
    try:
        with warnings.catch_warnings(record=True) as round_caught:
            warnings.simplefilter("always")
            incoming32 = x[:19].astype(np.float32)
            record["rn32_returns"] = 1
    except BaseException as exc:
        round_failed = True
        record.update(status="RN32_EXCEPTION_NO_CANDIDATE", proposed=False,
                      exception={"type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        record["rounding_warnings"] = [str(q.message) for q in round_caught]
        if round_failed:
            checkpoint("RN32_EXCEPTION")
    raw_words = tuple(int(word) for word in incoming32.view(np.uint32))
    words = tuple(f"{word:08x}" for word in raw_words)
    record["stored"] = {"incoming_f32_words": list(words), "rounding_values": 19,
                        "finite": all(((word >> 23) & 255) != 255 for word in raw_words),
                        "in_radius_domain": all((word & 0x7fffffff) <= 0x40800000
                                                for word in raw_words),
                        "fraction_residuals_evaluated": False}
    checkpoint("RN32_WORDS_RETURNED")
    if not record["stored"]["finite"] or not record["stored"]["in_radius_domain"]:
        record.update(status="STORAGE_DOMAIN_REJECTED", proposed=False)
        checkpoint("STORAGE_DOMAIN_REJECTED")
        return None, record
    incoming = np.asarray(_stored_lift_bits(words), dtype=np.uint64).view(np.float64).copy()
    outgoing = np.asarray([-sign / 2.0, sign / 2.0], dtype=np.float64)
    radius = float(np.max(np.abs(incoming)))
    exact_vector = [*incoming, radius]
    residuals = [_rational_residual(row, bound, exact_vector) for row, bound in zip(rows, bounds)]
    record["stored"].update(
        incoming_f64_hex=[float(v).hex() for v in incoming],
        incoming_f64_le_sha256=hashlib.sha256(_le_word_bytes(incoming.view(np.uint64))).hexdigest(),
        outgoing_f64_hex=[float(v).hex() for v in outgoing], radius_hex=radius.hex(),
        exact_constraint_residuals=[{"numerator": str(v.numerator), "denominator": str(v.denominator)}
                                    for v in residuals],
        negative_constraints=[j for j, v in enumerate(residuals) if v < 0],
        all_lp_constraints_after_rounding=all(v >= 0 for v in residuals),
        fraction_residuals_evaluated=True)
    record.update(status="ONE_CANDIDATE_AWAITS_ACTUAL_GATE", proposed=True)
    checkpoint("PROPOSAL_RECORDED")
    return {"incoming": incoming, "outgoing": outgoing, "incoming_f32_words": words}, record


def patch_arrays(original_W, original_b, proposal):
    """Copy the baseline; modify only W1[7,:], b1[7], W2[:,7]."""
    import numpy as np
    original_W, original_b = _layer_structure(original_W, original_b, "baseline")
    if not all(np.isfinite(z).all() for z in original_W + original_b):
        raise ValueError("nonfinite baseline")
    zero_words = np.concatenate([original_W[1][7], original_b[1][7:8], original_W[2][:, 7]])
    if not (zero_words.view(np.uint64) == 0).all():
        raise ValueError("the preregistered unit is not exactly positive zero")
    incoming, outgoing = proposal["incoming"], proposal["outgoing"]
    if (not isinstance(incoming, np.ndarray) or not isinstance(outgoing, np.ndarray) or
            incoming.shape != (19,) or outgoing.shape != (2,) or
            incoming.dtype != np.float64 or outgoing.dtype != np.float64 or
            not np.isfinite(incoming).all() or not np.isfinite(outgoing).all()):
        raise ValueError("proposal shape/dtype/finite domain differs")
    if (_le_word_bytes(incoming.view(np.uint64)) !=
            _le_word_bytes(_stored_lift_bits(proposal["incoming_f32_words"]))):
        raise ValueError("proposal differs from the retained F32 words")
    W = [w.copy() for w in original_W]
    b = [z.copy() for z in original_b]
    W[1][7, :] = incoming[:18]
    b[1][7] = incoming[18]
    W[2][:, 7] = outgoing
    return W, b


def gate_actual(original_W, original_b, edited_W, edited_b, old_logits, new_logits, labels, target,
                *, stored_incoming_f32_words):
    """Accept actual readback/forward only; no second F32 conversion is made.

    Caller binds stored_incoming_f32_words to the sole proposal record.
    This argument alone does not authenticate a checkpoint or its producer.
    """
    import numpy as np
    original_W, original_b = _layer_structure(original_W, original_b, "baseline")
    edited_W, edited_b = _layer_structure(edited_W, edited_b, "edited")
    for name, value in (("old logits", old_logits), ("new logits", new_logits)):
        if (not isinstance(value, np.ndarray) or value.shape != (32, 2) or
                value.dtype != np.float64 or not np.isfinite(value).all()):
            raise ValueError(name + ": finite F64 actual training logits required")
    if (not isinstance(labels, np.ndarray) or labels.shape != (32,) or
            labels.dtype.kind not in "iu" or not np.isin(labels, [0, 1]).all()):
        raise ValueError("32 binary integer training labels required")
    if (isinstance(target, (bool, np.bool_)) or not isinstance(target, (int, np.integer)) or
            not 0 <= int(target) < 32):
        raise ValueError("target must be one training-row integer")
    target = int(target)
    if not all(np.isfinite(z).all() for z in original_W + original_b):
        raise ValueError("nonfinite baseline parameters")
    expected_lift = _stored_lift_bits(stored_incoming_f32_words)
    error_indices = np.flatnonzero(old_logits.argmax(axis=1) != labels)
    if len(error_indices) == 0 or int(target) != int(error_indices[0]):
        raise ValueError("actual target is not the frozen first original error")
    finite = all(np.isfinite(z).all() for z in edited_W + edited_b + [new_logits])
    masks_W = [np.zeros_like(w, dtype=bool) for w in original_W]
    masks_b = [np.zeros_like(b, dtype=bool) for b in original_b]
    masks_W[1][7, :] = True
    masks_b[1][7] = True
    masks_W[2][:, 7] = True
    changed, outside_changed, compared = 0, 0, 0
    old_arrays, new_arrays = original_W + original_b, edited_W + edited_b
    allowed_arrays = masks_W + masks_b
    for index in range(6):
        old, new, allowed = old_arrays[index], new_arrays[index], allowed_arrays[index]
        different = old.view(np.uint64) != new.view(np.uint64)
        compared += int(old.size)
        changed += int(different.sum())
        outside_changed += int((different & ~allowed).sum())
    if compared != 368:
        raise ValueError("full model comparison did not cover 368 words")
    incoming = np.concatenate([edited_W[1][7], edited_b[1][7:8]])
    actual_lift_bytes = _le_word_bytes(incoming.view(np.uint64))
    expected_lift_bytes = _le_word_bytes(expected_lift)
    storage = actual_lift_bytes == expected_lift_bytes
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
            "compared_parameter_words": compared, "gate_f32_conversions": 0,
            "stored_incoming_f32_words": list(stored_incoming_f32_words),
            "expected_incoming_f64_le_sha256": hashlib.sha256(expected_lift_bytes).hexdigest(),
            "actual_incoming_f64_le_sha256": hashlib.sha256(actual_lift_bytes).hexdigest(),
            "outside_support_changed": outside_changed, "f32_lifted_incoming": bool(storage),
            "domain": domain, "outgoing_exact": bool(outgoing), "target_correct": target_correct,
            "target_signed_margin_hex": margin.hex(), "train_regressions": regressions,
            "train_gains": gains, "train_correct_before": int(old_correct.sum()),
            "train_correct_after": int(new_correct.sum()), "new_predictions": new_pred.tolist()}
