"""Offline admission of recorded temporal and Laya activation dependencies.

The caller must obtain authoritative capture records. This checks consistency,
not authenticity of timestamps or source data. It never promotes or trades.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

SCHEMA = "hepta.wsp.prospective-comparison.v1"
MODEL_PINS = ("base_sha256", "adapter_sha256", "source_sha256", "numeric_sha256")
CAPTURE_PINS = ("base_sha256", "source_sha256", "numeric_sha256", "input_sha256",
                "inference_config_sha256")
STAGE_DEPENDENCIES = {
    "scorer.1_input": (),
    "scorer.3_input": ("model.scorer.1.A", "model.scorer.1.B"),
    "act_head.2_input": ("model.scorer.1.A", "model.scorer.1.B",
                         "model.scorer.3.A", "model.scorer.3.B"),
}
TIME_FIELDS = ("oldest_input_event_ms", "newest_input_event_ms", "input_available_ms",
               "decision_ms", "outcome_end_ms", "label_available_ms", "evaluated_ms")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def valid_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def timestamp(value):
    return type(value) is int and 0 <= value <= 2**63 - 1


def load_json(path):
    def unique(pairs):
        output = {}
        for key, value in pairs:
            if key in output:
                raise ValueError("DUPLICATE_JSON_KEY:" + key)
            output[key] = value
        return output

    def nonfinite(value):
        raise ValueError("NONFINITE_JSON:" + value)

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("NONFINITE_JSON_NUMBER")
        return number

    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique,
                      parse_constant=nonfinite, parse_float=finite_float)


def validate_plan(plan):
    if not isinstance(plan, dict) or plan.get("schema") != SCHEMA or plan.get("purpose") != "prospective_price_only":
        raise ValueError("UNSUPPORTED_PLAN")
    if not all(timestamp(plan.get(key)) for key in ("freeze_ms", "embargo_ms", "horizon_ms", "maximum_feed_age_ms")):
        raise ValueError("INVALID_TIME_POLICY")
    if plan["horizon_ms"] == 0 or plan["maximum_feed_age_ms"] == 0:
        raise ValueError("EMPTY_TIME_POLICY")
    if plan["freeze_ms"] + plan["embargo_ms"] > 2**63 - 1:
        raise ValueError("TIME_POLICY_OVERFLOW")
    for role in ("parent", "candidate"):
        model = plan.get(role, {})
        if not isinstance(model, dict) or not all(valid_digest(model.get(k)) for k in MODEL_PINS):
            raise ValueError("MISSING_MODEL_IDENTITY:" + role)
        if not timestamp(model.get("all_fits_completed_ms")):
            raise ValueError("MISSING_FIT_COMPLETION:" + role)
        if model["all_fits_completed_ms"] > plan["freeze_ms"]:
            raise ValueError("FIT_AFTER_FREEZE:" + role)
    if not valid_digest(plan.get("objective_sha256")) or not valid_digest(plan.get("source_stream_sha256")):
        raise ValueError("MISSING_EVALUATION_CONTRACT")
    if plan.get("allowed_prior_roles") != []:
        raise ValueError("PROSPECTIVE_ROWS_MUST_BE_UNEXPOSED")


def activation_reuse(stage, captured, requested):
    """PRICE values enter ACT despite detach; PRICE edits invalidate ACT inputs."""
    reasons = []
    if stage not in STAGE_DEPENDENCIES:
        return {"compatible": False, "reasons": ["UNKNOWN_STAGE"]}
    if not isinstance(captured, dict) or not isinstance(requested, dict):
        return {"compatible": False, "reasons": ["MISSING_CAPTURE_IDENTITY"]}
    if captured.get("stage") != stage or requested.get("stage") != stage:
        reasons.append("CAPTURE_STAGE_BINDING")
    for key in CAPTURE_PINS:
        if not valid_digest(captured.get(key)) or not valid_digest(requested.get(key)):
            reasons.append("MISSING_PIN:" + key)
        elif captured[key] != requested[key]:
            reasons.append("CHANGED_PIN:" + key)
    if not valid_digest(captured.get("feature_bytes_sha256")):
        reasons.append("MISSING_OBSERVED_FEATURE_BYTES")
    if "feature_bytes_sha256" in requested and (
            not valid_digest(requested["feature_bytes_sha256"])
            or requested["feature_bytes_sha256"] != captured.get("feature_bytes_sha256")):
        reasons.append("REQUESTED_FEATURE_BYTES_MISMATCH")
    left, right = captured.get("prefix_tensors", {}), requested.get("prefix_tensors", {})
    if not isinstance(left, dict) or not isinstance(right, dict):
        reasons.append("MISSING_PREFIX")
    else:
        for key in STAGE_DEPENDENCIES[stage]:
            if not valid_digest(left.get(key)) or not valid_digest(right.get(key)):
                reasons.append("MISSING_UPSTREAM:" + key)
            elif left[key] != right[key]:
                reasons.append("CHANGED_UPSTREAM:" + key)
    return {"compatible": not reasons, "reasons": reasons,
            "scope": "supplied_identity_consistency_only"}


def audit_rows(plan, rows, now_ms):
    validate_plan(plan)
    if not timestamp(now_ms) or now_ms < plan["freeze_ms"]:
        raise ValueError("INVALID_EVALUATION_TIME")
    if not isinstance(rows, list) or len(rows) > 100000:
        raise ValueError("INVALID_ROW_COLLECTION")
    plan_id, seen, results, intervals = digest(plan), set(), [], []
    for row in rows:
        reasons = []
        if not isinstance(row, dict):
            results.append({"accepted": False, "reasons": ["ROW_NOT_OBJECT"]})
            continue
        namespace, key = row.get("namespace"), row.get("input_sha256")
        if namespace != "PRICE" or not valid_digest(key):
            reasons.append("INVALID_INPUT_IDENTITY")
        elif key in seen:
            reasons.append("DUPLICATE_INPUT")
        for name, expected in (("plan_sha256", plan_id), ("source_stream_sha256", plan["source_stream_sha256"])):
            if row.get(name) != expected:
                reasons.append("BINDING:" + name)
        roles = row.get("prior_roles")
        if not isinstance(roles, list):
            reasons.append("UNKNOWN_EXPOSURE")
        elif roles:
            reasons.append("PREVIOUS_EXPOSURE")
        for role in ("parent", "candidate"):
            model = row.get(role + "_model")
            if (not isinstance(model, dict)
                    or not timestamp(model.get("all_fits_completed_ms"))
                    or canonical(model) != canonical(plan[role])):
                reasons.append("MODEL_BINDING:" + role)
            if not valid_digest(row.get(role + "_prediction_sha256")):
                reasons.append("MISSING_PAIRED_PREDICTION:" + role)
        missing = [name for name in TIME_FIELDS if not timestamp(row.get(name))]
        if missing:
            reasons.extend("MISSING_OR_INVALID_TIME:" + name for name in missing)
        else:
            oldest, newest, available, decision, end, mature, evaluated = (row[name] for name in TIME_FIELDS)
            if oldest <= plan["freeze_ms"] + plan["embargo_ms"]:
                reasons.append("INPUT_PRECEDES_FROZEN_TRIAL")
            if not oldest <= newest <= available <= decision <= end <= mature <= evaluated <= now_ms:
                reasons.append("NONCAUSAL_TIME_ORDER")
            if decision - newest > plan["maximum_feed_age_ms"]:
                reasons.append("STALE_FEED")
            if end - decision != plan["horizon_ms"]:
                reasons.append("LABEL_HORIZON_MISMATCH")
            for role in ("parent", "candidate"):
                names = [role + suffix for suffix in
                         ("_forward_started_ms", "_forward_completed_ms", "_prediction_committed_ms")]
                if not all(timestamp(row.get(name)) for name in names):
                    reasons.append("MISSING_PREDICTION_TIME:" + role)
                else:
                    begin, complete, committed = (row[name] for name in names)
                    if not available <= begin <= complete <= committed <= decision:
                        reasons.append("NONCAUSAL_PREDICTION:" + role)
        accepted = not reasons
        results.append({"input_sha256": key, "accepted": accepted, "reasons": reasons})
        if accepted:
            seen.add(key)
            intervals.append((row["oldest_input_event_ms"], row["outcome_end_ms"]))
    clusters, last_end = 0, -1
    for start, end in sorted(intervals):
        if start > last_end:
            clusters += 1
        last_end = max(last_end, end)
    return {"schema": "hepta.wsp.prospective-admission-result.v1", "plan_sha256": plan_id,
            "row_count": len(rows), "accepted_rows": len(intervals), "rejected_rows": len(rows) - len(intervals),
            "disjoint_interval_clusters": clusters, "independent_samples_proved": False,
            "market_return_evaluation_permitted": False, "promotion_permitted": False, "results": results,
            "assumptions": ["authoritative source timestamps and complete event coverage",
                            "all training and calibration completed before freeze",
                            "immutable models and untampered capture receipts",
                            "no undisclosed access to these inputs or outcomes"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--rows", required=True)
    parser.add_argument("--now-ms", type=int, required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = audit_rows(load_json(args.plan), load_json(args.rows), args.now_ms)
    Path(args.output).write_bytes(canonical(result) + b"\n")
    print(json.dumps({key: result[key] for key in ("row_count", "accepted_rows", "rejected_rows", "promotion_permitted")}))


if __name__ == "__main__":
    main()
