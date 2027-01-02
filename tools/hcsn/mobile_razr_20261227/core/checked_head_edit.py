"""Checked proposals for the native 16,432-byte renewal model.

This wraps provider.protected_head_edit without changing its solver or the
28x71 phone-effect editor. Inputs are frozen advisory-score supervision, not
proof of real phone outcomes. No file, session, deployment or device is changed.
"""
import math

import numpy as np
import provider as p

ACTION_HEADS = (21, 22, 23)
RANKING_HEADS = (20, 21, 22, 23)
ABSTAIN_HEAD = 27


class EditRefused(ValueError):
    pass


def need(value, reason):
    if not value:
        raise EditRefused(reason)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def episode(value):
    need(type(value) is str and 0 < len(value) <= 128
         and all(ord(c) >= 32 for c in value), "EPISODE_ID")
    return value


def key(value):
    need(type(value) in (list, tuple) and len(value) == 33
         and all(finite(x) for x in value), "LATENT32_PLUS_BIAS_REQUIRED")
    need(value[-1] == 1 and all(-2.25 <= x <= 3.75 for x in value[:-1]),
         "RENEWAL_LATENT_DOMAIN")
    stored = np.asarray(value, dtype=np.float32).astype(np.float64)
    need(all(float(x) == float(y) for x, y in zip(stored, value)),
         "KEY_MUST_CONTAIN_STORED_F32_LATENT")
    return stored


def score(weights, features, head):
    # The CPU ABI consumes stored latent32, accumulates bias first in order,
    # and stores the result as FP32. This is not a GPU numerical qualification.
    value = float(weights["head_bias"][head])
    for j in range(32):
        value += float(weights["head_weight"][head, j]) * float(features[j])
    return float(np.float32(value))


def head_bytes(weights, head):
    start = 64 + 4 * (3168 + head * 32)
    bias = 64 + 4 * (4064 + head)
    return weights.binary[start:start + 128] + weights.binary[bias:bias + 4]


def propose_edit(original, supervision, protection, validation, *,
                 max_stored_update_norm, tolerance=2e-6):
    """Return selected bytes and an explicit HOST-only acceptance report.

    Supervision rows: episode_id, key[33], head in {21,22,23}, target.
    Protection rows: episode_id, key[33]. Validation rows: episode_id, key,
    expected_head, candidate_heads, minimum_net_score, minimum_margin,
    protected_heads. Validation episodes cannot occur in either fitting set.

    Only explicitly supervised head/key coordinates enter each solve. Missing
    targets remain unknown. Rejected proposals select the exact original bytes.
    An invalid original weight envelope raises before any proposal is attempted.
    """
    parent = p.read_weights_bytes(original)
    report = dict(schema="hepta.razr.checked-native-head-edit.v1", accepted=False,
                  parent_sha256=parent.sha256, selected_sha256=parent.sha256,
                  candidate_sha256=None, business_adoption_allowed=False,
                  device_validated=False, real_episode_provenance_verified=False,
                  phone_calls=0, writes_applied=0, gradient_calls=0,
                  optimizer_steps=0, heldout_rows_used_for_fit=0,
                  unknown_coordinates_used_as_negative_labels=False,
                  update_budget_basis="actual-full-model-f32-byte-readback-delta-l2",
                  stored_update_norm=None, changed=False)
    try:
        need(finite(max_stored_update_norm) and max_stored_update_norm > 0,
             "POSITIVE_FINITE_STORED_UPDATE_BUDGET")
        need(finite(tolerance) and 0 < tolerance <= 2e-5, "BOUNDED_TOLERANCE")
        need(type(supervision) in (list, tuple) and 1 <= len(supervision) <= 64,
             "BOUNDED_EXPLICIT_SUPERVISION_REQUIRED")
        need(type(protection) in (list, tuple) and 1 <= len(protection) <= 64,
             "BOUNDED_EXPLICIT_PROTECTION_REQUIRED")
        need(type(validation) in (list, tuple) and 1 <= len(validation) <= 512,
             "BOUNDED_INDEPENDENT_VALIDATION_REQUIRED")
        fit, keep, held = [], [], []
        for row in supervision:
            need(type(row) is dict and set(row) == {"episode_id", "key", "head", "target"},
                 "EXACT_SUPERVISION_FIELDS")
            h, target = row["head"], row["target"]
            need(type(h) is int and h in ACTION_HEADS, "EXPLICIT_ACTION_HEAD_ONLY")
            need(finite(target) and -256 <= target <= 256, "FINITE_ADVISORY_TARGET")
            fit.append((episode(row["episode_id"]), key(row["key"]), h, float(target)))
        for row in protection:
            need(type(row) is dict and set(row) == {"episode_id", "key"},
                 "EXACT_PROTECTION_FIELDS")
            keep.append((episode(row["episode_id"]), key(row["key"])))
        fitting_ids = {x[0] for x in fit + keep}
        for row in validation:
            need(type(row) is dict and set(row) == {"episode_id", "key", "expected_head",
                 "candidate_heads", "minimum_net_score", "minimum_margin", "protected_heads"},
                 "EXACT_VALIDATION_FIELDS")
            eid = episode(row["episode_id"])
            need(eid not in fitting_ids, "VALIDATION_EPISODE_OVERLAPS_FITTING")
            heads, expected = row["candidate_heads"], row["expected_head"]
            need(type(heads) in (list, tuple) and 2 <= len(heads) <= 4
                 and all(type(h) is int and h in RANKING_HEADS for h in heads)
                 and len(set(heads)) == len(heads), "RANKING_HEADS")
            need(type(expected) is int and expected in heads, "EXPECTED_RANKING_HEAD")
            minimum, margin = row["minimum_net_score"], row["minimum_margin"]
            need(finite(minimum) and finite(margin) and margin > 0,
                 "FROZEN_NET_SCORE_AND_POSITIVE_MARGIN")
            protected = row["protected_heads"]
            need(type(protected) in (list, tuple) and len(protected) <= 28
                 and all(type(h) is int and 0 <= h < 28 for h in protected)
                 and len(set(protected)) == len(protected), "VALIDATION_PROTECTED_HEADS")
            held.append((eid, key(row["key"]), expected, tuple(heads),
                         float(minimum), float(margin), tuple(protected)))

        a = np.column_stack([x[1] for x in keep])
        w = np.column_stack((parent["head_weight"], parent["head_bias"])).astype(np.float64)
        tensors = {name: np.array(parent[name], copy=True) for name, _, _ in p.TENSORS}
        reports, edited_heads = [], sorted({x[2] for x in fit})
        for h in edited_heads:
            rows = [row for row in fit if row[2] == h]
            k = np.column_stack([row[1] for row in rows])
            targets = w @ k
            targets[h] = [row[3] for row in rows]
            proposed, details = p.protected_head_edit(parent, k, targets, a, tolerance=tolerance)
            # Other heads from this solve are discarded, including its implicit
            # equalities. Unknown action coordinates never become fitted labels.
            tensors["head_weight"][h] = proposed["head_weight"][h]
            tensors["head_bias"][h] = proposed["head_bias"][h]
            reports.append(dict(head=h, fit=details))
        candidate = p.read_weights_bytes(p.encode_weights(tensors))
        report.update(candidate_sha256=candidate.sha256, edited_heads=edited_heads,
                      head_solves=reports, max_stored_update_norm=float(max_stored_update_norm),
                      supervision_rows=len(fit), protection_rows=len(keep),
                      validation_rows=len(held), validation_episode_count=len({x[0] for x in held}))
        need(candidate.binary[:64 + 4 * 3168] == original[:64 + 4 * 3168],
             "HEADER_OR_RECURRENT_BODY_CHANGED")
        for h in range(28):
            if h not in edited_heads:
                need(head_bytes(candidate, h) == head_bytes(parent, h), "UNSUPERVISED_HEAD_BYTES_CHANGED")
        before = np.frombuffer(original, dtype="<f4", offset=64).astype(np.float64)
        after = np.frombuffer(candidate.binary, dtype="<f4", offset=64).astype(np.float64)
        norm = math.hypot(*(float(y - x) for x, y in zip(before, after)))
        report["stored_update_norm"] = norm
        need(math.isfinite(norm) and norm <= max_stored_update_norm, "STORED_UPDATE_NORM_EXCEEDED")
        fit_error = max(abs(score(candidate, x, h) - target) for _, x, h, target in fit)
        keep_error = max(abs(score(candidate, x, h) - score(parent, x, h))
                         for _, x in keep for h in range(28))
        report.update(stored_score_fit_error=fit_error, stored_score_protection_error=keep_error)
        need(fit_error <= tolerance, "STORED_SCORE_FIT_FAILED")
        need(keep_error <= tolerance, "STORED_SCORE_PROTECTION_FAILED")
        evaluated = []
        for eid, x, expected, heads, minimum, margin, protected in held:
            old_scores = [score(parent, x, h) for h in range(28)]
            new_scores = [score(candidate, x, h) for h in range(28)]
            net = new_scores[expected] - new_scores[ABSTAIN_HEAD]
            actual_margin = new_scores[expected] - max(new_scores[h] for h in heads if h != expected)
            retention = max((abs(new_scores[h] - old_scores[h]) for h in protected), default=0.)
            evaluated.append(dict(episode_id=eid, expected_head=expected,
                                  before_scores=old_scores, after_scores=new_scores,
                                  net_score=net, minimum_net_score=minimum,
                                  margin=actual_margin, minimum_margin=margin,
                                  protected_score_delta=retention,
                                  passed=net >= minimum and actual_margin >= margin and retention <= tolerance))
        report["heldout"] = evaluated
        need(all(row["passed"] for row in evaluated), "HELDOUT_SCORE_MARGIN_OR_RETENTION_FAILED")
        report.update(accepted=True, selected_sha256=candidate.sha256,
                      changed=candidate.binary != original, rejection_code=None,
                      original_preserved_on_rejection=None)
        return candidate.binary, report
    except (EditRefused, ValueError, OverflowError, FloatingPointError, np.linalg.LinAlgError) as error:
        report.update(rejection_code=str(error), original_preserved_on_rejection=True)
        return original, report
