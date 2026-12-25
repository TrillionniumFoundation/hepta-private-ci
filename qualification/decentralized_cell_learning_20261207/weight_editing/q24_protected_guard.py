"""Small exact deployment guard for a frozen Q24 action-head proposal.

No decision here authenticates features, authorizes adoption, proves utility, or
binds an artifact generation. Callers must supply those independent checks.
This guard evaluates supplied integer parameters and protects a declared panel.
Its strict action guarantee applies only to the supplied feature vectors.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

Q = 1 << 24
LIMIT = 8 * Q


@dataclass(frozen=True)
class Head:
    """Row order: action logits, then value, then nonnegative uncertainty."""

    weights: tuple[tuple[int, ...], ...]
    bias: tuple[int, ...]
    action_width: int
    abstain_threshold_q24: int


@dataclass(frozen=True)
class Observation:
    row_id: str
    features_q24: tuple[int, ...]


def _integer_vector(values: tuple[int, ...]) -> None:
    if any(type(v) is not int or abs(v) > LIMIT for v in values):
        raise ValueError("INTEGER_Q24_RANGE_REQUIRED")


def _validate_head(head: Head) -> int:
    if type(head.action_width) is not int or not 2 <= head.action_width <= 16:
        raise ValueError("ACTION_WIDTH")
    if len(head.weights) != head.action_width + 2 or len(head.bias) != len(head.weights):
        raise ValueError("HEAD_CHANNELS")
    width = len(head.weights[0])
    if not 1 <= width <= 4096 or any(len(row) != width for row in head.weights):
        raise ValueError("FEATURE_WIDTH")
    for row in head.weights:
        _integer_vector(row)
    _integer_vector(head.bias)
    if type(head.abstain_threshold_q24) is not int or not 0 <= head.abstain_threshold_q24 <= LIMIT:
        raise ValueError("ABSTAIN_THRESHOLD")
    return width


def accumulators(head: Head, features: tuple[int, ...]) -> tuple[int, ...]:
    """Return exact i128-compatible products under the bounded profile."""
    if len(features) != _validate_head(head):
        raise ValueError("FEATURE_WIDTH")
    _integer_vector(features)
    return tuple(b * Q + sum(w * x for w, x in zip(row, features, strict=True))
                 for row, b in zip(head.weights, head.bias, strict=True))


def score_interval(score: int) -> tuple[int, int]:
    """Closed integer accumulator interval giving exactly `score` after /Q."""
    if type(score) is not int:
        raise ValueError("INTEGER_SCORE_REQUIRED")
    if score > 0:
        return score * Q, (score + 1) * Q - 1
    if score < 0:
        return (score - 1) * Q + 1, score * Q
    return -Q + 1, Q - 1


def evaluate(head: Head, features: tuple[int, ...]) -> tuple[int, ...]:
    outputs = tuple((1 if a >= 0 else -1) * (abs(a) // Q)
                    for a in accumulators(head, features))
    if any(abs(v) > LIMIT for v in outputs) or outputs[-1] < 0:
        raise ValueError("OUTPUT_RANGE")
    return outputs


def strict_winner(logits: tuple[int, ...]) -> tuple[int, int]:
    if len(logits) < 2 or any(type(v) is not int for v in logits):
        raise ValueError("INTEGER_ACTION_LOGITS_REQUIRED")
    winner = max(range(len(logits)), key=logits.__getitem__)
    margin = min(logits[winner] - other for i, other in enumerate(logits) if i != winner)
    if margin <= 0:
        raise ValueError("PARENT_ACTION_IS_NOT_STRICT")
    return winner, margin


def preservation_guard(parent: Head, candidate: Head, panel: tuple[Observation, ...],
                       *, minimum_margin_q24: int = 1) -> dict:
    """Check every protected action against every competing action exactly.

    Value, uncertainty, and abstention policy are frozen by parameter identity.
    Action logits may change while the strict action and requested margin remain.
    A parent tie is explicitly unqualified; no hidden tie convention is assumed.
    """
    d_parent, d_candidate = _validate_head(parent), _validate_head(candidate)
    if d_parent != d_candidate or parent.action_width != candidate.action_width:
        raise ValueError("HEAD_SHAPE_MISMATCH")
    if (parent.weights[-2:], parent.bias[-2:], parent.abstain_threshold_q24) != (
        candidate.weights[-2:], candidate.bias[-2:], candidate.abstain_threshold_q24
    ):
        raise ValueError("NONACTION_CHANNEL_CHANGE")
    if type(minimum_margin_q24) is not int or minimum_margin_q24 < 1:
        raise ValueError("STRICT_POSITIVE_INTEGER_MARGIN_REQUIRED")
    if not panel or len({row.row_id for row in panel}) != len(panel):
        raise ValueError("NONEMPTY_UNIQUE_PANEL_REQUIRED")
    records = []
    k = parent.action_width
    for row in panel:
        before = evaluate(parent, row.features_q24)
        after = evaluate(candidate, row.features_q24)
        action, old_margin = strict_winner(before[:k])
        margins = tuple(after[action] - after[j] for j in range(k) if j != action)
        margin = min(margins)
        accepted = margin >= minimum_margin_q24
        records.append({"row_id": row.row_id, "protected_action": action,
                        "parent_margin_q24": old_margin,
                        "candidate_margin_q24": margin,
                        "all_competitor_margins_q24": margins,
                        "parent_scores_q24": before, "candidate_scores_q24": after,
                        "accepted": accepted})
    return {"schema": "q24-protected-action-guard-v1",
            "accepted": all(row["accepted"] for row in records),
            "minimum_margin_q24": minimum_margin_q24,
            "scope": "supplied fixed feature panel; no generalization or utility claim",
            "records": records}


def freeze_error_bound_q24(continuous_weights: tuple[Fraction, ...],
                          continuous_bias: Fraction, frozen_weights_q24: tuple[int, ...],
                          frozen_bias_q24: int, features_q24: tuple[int, ...]) -> int:
    """Bound output-integer drift from an exact protected real preactivation.

    The caller must separately establish that the continuous proposed output
    equals the parent's continuous output on the protected key. This function
    bounds only the following freeze error, so it cannot prove that premise.
    """
    if not (len(continuous_weights) == len(frozen_weights_q24) == len(features_q24)):
        raise ValueError("FEATURE_WIDTH")
    if any(not isinstance(v, Fraction) for v in (*continuous_weights, continuous_bias)):
        raise ValueError("EXACT_RATIONAL_CANDIDATE_REQUIRED")
    _integer_vector(frozen_weights_q24)
    _integer_vector(features_q24)
    _integer_vector((frozen_bias_q24,))
    error = abs(Fraction(frozen_bias_q24) - Q * continuous_bias)
    for w, frozen, x in zip(continuous_weights, frozen_weights_q24, features_q24, strict=True):
        error += abs(Fraction(x, Q)) * abs(Fraction(frozen) - Q * w)
    return (error.numerator + error.denominator - 1) // error.denominator


def sufficient_margin_guard(parent_logits: tuple[int, ...],
                            output_drift_bounds_q24: tuple[int, ...]) -> bool:
    """Certify strict action retention for all perturbations in declared bounds."""
    if len(parent_logits) < 2 or len(parent_logits) != len(output_drift_bounds_q24):
        raise ValueError("ACTION_WIDTH")
    if any(type(v) is not int or v < 0 for v in output_drift_bounds_q24):
        raise ValueError("NONNEGATIVE_INTEGER_BOUND_REQUIRED")
    action, _ = strict_winner(parent_logits)
    return all(parent_logits[action] - parent_logits[j] >
               output_drift_bounds_q24[action] + output_drift_bounds_q24[j]
               for j in range(len(parent_logits)) if j != action)
