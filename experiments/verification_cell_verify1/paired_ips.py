"""Finite-panel paired IPS arithmetic; no owner or adoption authority.

Two actions have independent uniform behavior draws. The complete policy/context
panel, fixed looks, and metric family must precede outcomes. This module checks
the numeric contract, not those provenance or independence assumptions.
"""
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

Q = 1 << 32
SCHEMA = "hepta.paired-ips-fixed-panel-plan.v1"
ENTRY_KEYS = {"decision_id", "candidate_ids", "public_request_sha256",
              "predecision_evidence_sha256", "behavior_probabilities_q32",
              "baseline_probabilities_q32", "candidate_probabilities_q32"}
ROW_KEYS = {"decision_id", "chosen_index", "reward_q32",
            "behavior_probability_q32", "predecision_evidence_sha256",
            "outcome_evidence_sha256"}
PLAN_KEYS = {"schema", "estimand", "entries", "look_sizes", "family_alpha_ppm",
             "simultaneous_metrics", "assumptions_sha256",
             "policy_artifact_sha256", "implementation_sha256", "plan_sha256"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _keys(value, expected, label):
    if type(value) is not dict or set(value) != expected:
        raise ValueError(f"{label}: unexpected fields")


def _integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label}: integer outside contract")
    return value


def _sha(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("invalid sha256")
    return value


def _identifier(value):
    if (type(value) is not str or not value or len(value.encode("utf-8")) > 256
            or any(ord(c) < 32 for c in value)):
        raise ValueError("invalid identifier")
    return value


def _probabilities(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("two action probabilities required")
    for p in value:
        _integer(p, 0, Q, "probability")
    if sum(value) != Q:
        raise ValueError("probabilities do not sum exactly to Q32 one")


def _validate(plan):
    _keys(plan, PLAN_KEYS, "plan")
    if (plan["schema"] != SCHEMA or plan["estimand"]
            != "conditional_finite_panel_mean_success_difference"):
        raise ValueError("wrong estimand or schema")
    if _sha(plan["implementation_sha256"]) != hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest():
        raise ValueError("implementation changed")
    _sha(plan["assumptions_sha256"])
    _keys(plan["policy_artifact_sha256"], {"baseline", "candidate"}, "artifacts")
    for value in plan["policy_artifact_sha256"].values():
        _sha(value)
    entries = plan["entries"]
    if type(entries) is not list or not 1 <= len(entries) <= 4096:
        raise ValueError("invalid finite panel size")
    identities = set()
    for entry in entries:
        _keys(entry, ENTRY_KEYS, "entry")
        identity = _identifier(entry["decision_id"])
        if identity in identities:
            raise ValueError("duplicate decision")
        identities.add(identity)
        ids = entry["candidate_ids"]
        if type(ids) is not list or len(ids) != 2:
            raise ValueError("two ordered candidates required")
        if _identifier(ids[0]) == _identifier(ids[1]):
            raise ValueError("candidate identities must differ")
        _sha(entry["public_request_sha256"])
        _sha(entry["predecision_evidence_sha256"])
        for key in ("behavior_probabilities_q32", "baseline_probabilities_q32",
                    "candidate_probabilities_q32"):
            _probabilities(entry[key])
        if entry["behavior_probabilities_q32"] != [Q // 2, Q // 2]:
            raise ValueError("uniform behavior required")
    looks = plan["look_sizes"]
    if type(looks) is not list or not looks:
        raise ValueError("predeclared looks required")
    for look in looks:
        _integer(look, 1, len(entries), "look")
    if looks != sorted(set(looks)) or looks[-1] != len(entries):
        raise ValueError("invalid look schedule")
    _integer(plan["family_alpha_ppm"], 1, 100000, "family alpha")
    _integer(plan["simultaneous_metrics"], 1, 1024, "metric count")
    if _sha(plan["plan_sha256"]) != digest(
            {key: value for key, value in plan.items() if key != "plan_sha256"}):
        raise ValueError("plan digest mismatch")


def freeze_plan(entries, *, look_sizes, family_alpha_ppm, simultaneous_metrics,
                assumptions_sha256, policy_artifact_sha256):
    """Construct a numeric plan; an external owner must anchor its timing."""
    plan = {
        "schema": SCHEMA,
        "estimand": "conditional_finite_panel_mean_success_difference",
        "entries": json.loads(canonical(entries)),
        "look_sizes": list(look_sizes),
        "family_alpha_ppm": family_alpha_ppm,
        "simultaneous_metrics": simultaneous_metrics,
        "assumptions_sha256": assumptions_sha256,
        "policy_artifact_sha256": dict(policy_artifact_sha256),
        "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    plan["plan_sha256"] = digest(plan)
    _validate(plan)
    return plan


def estimate(plan, rows):
    """Evaluate one predeclared prefix using only the actually chosen rewards."""
    _validate(plan)
    if type(rows) is not list or len(rows) not in plan["look_sizes"]:
        raise ValueError("undeclared look")
    total = 0
    sum_squared_difference = 0
    missing = []
    for row, entry in zip(rows, plan["entries"]):
        _keys(row, ROW_KEYS, "row")
        if (row["decision_id"] != entry["decision_id"]
                or row["predecision_evidence_sha256"]
                != entry["predecision_evidence_sha256"]):
            raise ValueError("row order or predecision source mismatch")
        action = _integer(row["chosen_index"], 0, 1, "chosen index")
        probability = _integer(row["behavior_probability_q32"], 1, Q,
                               "chosen behavior probability")
        if probability != entry["behavior_probabilities_q32"][action]:
            raise ValueError("behavior probability mismatch")
        _sha(row["outcome_evidence_sha256"])
        difference = (entry["candidate_probabilities_q32"][0]
                      - entry["baseline_probabilities_q32"][0])
        sum_squared_difference += difference * difference
        reward = row["reward_q32"]
        if reward is None:
            missing.append(row["decision_id"])
        else:
            _integer(reward, 0, Q, "reward")
            total += 2 * difference * (1 if action == 0 else -1) * reward
    result = {
        "schema": "hepta.paired-ips-numeric-result.v1",
        "plan_sha256": plan["plan_sha256"], "rows_sha256": digest(rows),
        "observed_prefix": len(rows), "missing_decisions": missing,
        "status": "HOLD_PENDING_OUTCOME" if missing else "NUMERIC_ESTIMATE_ONLY",
        "point": None, "interval_q32": None, "strictly_positive": False,
        "precommitment_verified": False, "randomization_verified": False,
        "source_independence_verified": False, "native_qualification": False,
        "effect_authority": False, "adoption_status": "NO_ADOPTION",
    }
    if missing:
        return result
    n = len(rows)
    ratio_num = 2 * plan["simultaneous_metrics"] * len(plan["look_sizes"]) * 1000000
    ratio = -(-ratio_num // plan["family_alpha_ppm"])
    ell = (ratio - 1).bit_length()  # ceil(log2 ratio) >= ln(ratio).
    radius_squared_ceiling = -(-(8 * ell * sum_squared_difference) // (n * n))
    radius = math.isqrt(radius_squared_ceiling)
    radius += radius * radius < radius_squared_ceiling
    lower = total // (Q * n) - radius
    upper = -(-total // (Q * n)) + radius
    interval = [max(-Q, min(Q, bound)) for bound in (lower, upper)]
    point = Fraction(total, Q * Q * n)
    result.update(point={"numerator": point.numerator, "denominator": point.denominator},
                  interval_q32=interval, radius_q32=radius,
                  log_upper_bound_integer=ell, strictly_positive=interval[0] > 0)
    return result
