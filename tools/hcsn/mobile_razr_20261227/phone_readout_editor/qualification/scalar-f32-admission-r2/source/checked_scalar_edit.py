"""HOST acceptance under an explicit binary32 scalar arithmetic reference.

Reuse the original 28x71 solver and its frozen constraints. This extra check
does not establish Hexagon compiler flags, arbitrary-weight device equivalence,
hardware precision, independent episode provenance, or deployment authority.
"""
import hashlib
import math
import struct

import checked_edit as legacy
import masked_readout as m

PROFILE = "hepta.phone-readout.scalar-f32-separate-mul-add.reference.v1"
REQUEST_SCHEMA = "hepta.phone-stem.frozen-scalar-f32-edit-request.v1"


def rounded(value):
    m.need(m.finite(value), "SCALAR_F32_FINITE_INPUT")
    try:
        value = struct.unpack("<f", struct.pack("<f", value))[0]
    except (OverflowError, struct.error) as error:
        raise m.EditRefused("SCALAR_F32_RANGE") from error
    m.need(math.isfinite(value), "SCALAR_F32_RANGE")
    return value


def weights(raw):
    m.need(type(raw) is bytes and len(raw) == 4 * m.HEADS * m.FEATURES,
           "SCALAR_READOUT_BYTES")
    result = struct.unpack("<1988f", raw)
    m.need(all(math.isfinite(x) for x in result), "SCALAR_READOUT_FINITE")
    return result


def scalar_scores(raw, features):
    """F32 inputs, positive-zero bias, ordered separately rounded mul/add.

    This is the previously observed B1 arithmetic reference, not a claim that
    all DSP builds use separate multiply and add or preserve subnormal values.
    """
    coefficients = weights(raw)
    m.matrix(features, m.FEATURES, "SCALAR_FEATURES71")
    m.need(len(features) <= 512, "SCALAR_BOUNDED_ROWS")
    converted = [[rounded(x) for x in row] for row in features]
    result = []
    for row in converted:
        scores = []
        for head in range(m.HEADS):
            value = 0.0
            start = head * m.FEATURES
            for column, feature in enumerate(row):
                product = rounded(coefficients[start + column] * feature)
                value = rounded(value + product)
            scores.append(value)
        result.append(scores)
    return result


def propose_edit(original, features, targets, mask, protection, *,
                 training_episode_ids, validation, max_stored_update_norm,
                 ridge=m.RIDGE):
    """Select candidate bytes only when both original and scalar checks pass.

    Target/protection masks, margins, thresholds and episode partition are the
    exact supplied values. No extra labels or protection coordinates are made.
    A scalar rejection returns the input model byte-for-byte, without writes.
    """
    weights(original)
    original_sha = hashlib.sha256(original).hexdigest()
    report = {
        "schema": "hepta.phone-stem.checked-scalar-f32-host-edit.v1",
        "arithmetic_profile": PROFILE,
        "phone_head_abi": m.PHONE_HEAD_ABI,
        "accepted": False,
        "original_sha256": original_sha,
        "selected_sha256": original_sha,
        "candidate_sha256": None,
        "changed": False,
        "business_adoption_allowed": False,
        "device_validated": False,
        "edited_device_differential_qualified": False,
        "hexagon_compiler_arithmetic_contract_verified": False,
        "hardware_precision_observed": False,
        "real_episode_provenance_verified": False,
        "phone_calls": 0,
        "writes_applied": 0,
        "heldout_rows_used_for_fit": 0,
        "new_labels_created": 0,
        "generalization_claimed": False,
    }
    try:
        selected, prior = legacy.propose_edit(
            original, features, targets, mask, protection,
            training_episode_ids=training_episode_ids, validation=validation,
            max_stored_update_norm=max_stored_update_norm, ridge=ridge)
        report["stored_weight_f64_proposal"] = prior
        report["candidate_sha256"] = prior["candidate_sha256"]
        m.need(prior["accepted"], prior["rejection_code"])
        m.need(hashlib.sha256(selected).hexdigest() == prior["selected_sha256"],
               "SCALAR_PROPOSAL_BYTES")
        before = scalar_scores(original, features)
        after = scalar_scores(selected, features)
        errors = [abs(after[i][h] - targets[i][h])
                  for i in range(len(features)) for h in range(m.HEADS) if mask[i][h]]
        retained = [abs(after[i][h] - before[i][h])
                    for i in range(len(features)) for h in range(m.HEADS) if protection[i][h]]
        report["scalar_fit"] = {
            "before_scores": before,
            "after_scores": after,
            "target_count": len(errors),
            "protected_coordinates": len(retained),
            "unknown_unconstrained_coordinates": len(features) * m.HEADS - len(errors) - len(retained),
            "max_target_residual": max(errors, default=0.0),
            "max_protected_output_delta": max(retained, default=0.0),
            "fit_atol": m.F32_FIT_ATOL,
            "protection_atol": m.PROTECTION_ATOL,
        }
        m.need(max(errors, default=0.0) <= m.F32_FIT_ATOL, "SCALAR_F32_FIT_FAILED")
        m.need(max(retained, default=0.0) <= m.PROTECTION_ATOL, "SCALAR_F32_PROTECTION_FAILED")
        held_features = [row["features"] for row in validation]
        held_before = scalar_scores(original, held_features)
        held_after = scalar_scores(selected, held_features)
        rows = []
        for row, old, new in zip(validation, held_before, held_after):
            expected = row["expected_head"]
            margin = new[expected] - max(new[h] for h in row["candidate_heads"] if h != expected)
            retained = max((abs(new[h] - old[h]) for h in row["protected_heads"]), default=0.0)
            rows.append({
                "episode_id": row["episode_id"],
                "expected_head": expected,
                "before_scores": old,
                "after_scores": new,
                "minimum_score": row["minimum_score"],
                "minimum_margin": row["minimum_margin"],
                "actual_margin": margin,
                "max_protected_score_delta": retained,
                "action_pass": new[expected] >= row["minimum_score"] and margin >= row["minimum_margin"],
                "protection_pass": retained <= m.PROTECTION_ATOL,
            })
        report["scalar_heldout"] = rows
        m.need(all(row["protection_pass"] for row in rows), "SCALAR_F32_HELDOUT_PROTECTION_FAILED")
        m.need(all(row["action_pass"] for row in rows), "SCALAR_F32_HELDOUT_ACTION_FAILED")
        report.update(accepted=True, selected_sha256=hashlib.sha256(selected).hexdigest(),
                      changed=selected != original, rejection_code=None,
                      original_preserved_on_rejection=None)
        return selected, report
    except m.EditRefused as error:
        report["rejection_code"] = str(error)
    except (ValueError, TypeError, OverflowError, FloatingPointError, struct.error) as error:
        report.update(rejection_code="SCALAR_INPUT_OR_NUMERIC_ERROR", error_type=type(error).__name__)
    report["original_preserved_on_rejection"] = True
    return original, report
