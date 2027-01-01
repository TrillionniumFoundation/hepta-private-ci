"""Independent synthetic review; source is compiled from one immutable read."""
import argparse
import copy
import hashlib
import json
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROLES = ("parent", "candidate")
SUFFIXES = ("_forward_started_ms", "_forward_completed_ms", "_prediction_committed_ms")


def fixture(p):
    model = {key: p.digest(key) for key in p.MODEL_PINS}
    model["all_fits_completed_ms"] = 900
    candidate = dict(model, adapter_sha256=p.digest("candidate"))
    plan = {"schema": p.SCHEMA, "purpose": "prospective_price_only", "freeze_ms": 1000,
            "embargo_ms": 100, "horizon_ms": 300, "maximum_feed_age_ms": 20,
            "parent": model, "candidate": candidate, "objective_sha256": p.digest("objective"),
            "source_stream_sha256": p.digest("stream"), "allowed_prior_roles": []}
    row = {"namespace": "PRICE", "input_sha256": p.digest("input"), "plan_sha256": p.digest(plan),
           "source_stream_sha256": plan["source_stream_sha256"], "prior_roles": [],
           "parent_model": copy.deepcopy(model), "candidate_model": copy.deepcopy(candidate),
           "parent_prediction_sha256": p.digest("parent-output"),
           "candidate_prediction_sha256": p.digest("candidate-output"),
           "oldest_input_event_ms": 1101, "newest_input_event_ms": 1150,
           "input_available_ms": 1151, "decision_ms": 1155, "outcome_end_ms": 1455,
           "label_available_ms": 1460, "evaluated_ms": 1470}
    for role in ROLES:
        row.update({role + suffix: value for suffix, value in zip(SUFFIXES, (1151, 1152, 1153))})
    return plan, row


def run(p):
    cases = []

    def row_case(name, mutate=None, expected=0):
        plan, row = fixture(p)
        if mutate:
            mutate(plan, row)
        try:
            result = p.audit_rows(plan, [row], 1500)
            cases.append({"case": name, "expected": expected, "actual": result["accepted_rows"],
                          "reasons": result["results"][0]["reasons"]})
        except (ValueError, TypeError) as error:
            cases.append({"case": name, "expected": expected, "actual": 0, "error": str(error)})

    row_case("valid_metadata_baseline", expected=1)
    row_case("historical_input", lambda a, b: b.update(oldest_input_event_ms=999))
    row_case("previous_training", lambda a, b: b.update(prior_roles=["training"]))
    row_case("changed_candidate", lambda a, b: b["candidate_model"].update(adapter_sha256=p.digest("changed")))
    row_case("future_input", lambda a, b: b.update(input_available_ms=1156))
    for role in ROLES:
        def late(a, b, role=role):
            b.update({role + suffix: value for suffix, value in zip(SUFFIXES, (1461, 1462, 1463))})
            b[role + "_prediction_sha256"] = p.digest({"copied_known_label": "class4"})
        row_case(role + "_prediction_after_label", late)
        row_case(role + "_commit_after_decision", lambda a, b, r=role: b.update({r + "_prediction_committed_ms": 1156}))
        row_case(role + "_forward_before_input", lambda a, b, r=role: b.update({r + "_forward_started_ms": 1150}))
        row_case(role + "_forward_reversed", lambda a, b, r=role: b.update({r + "_forward_completed_ms": 1150}))
        for suffix in SUFFIXES:
            row_case(role + suffix + "_missing", lambda a, b, k=role + suffix: b.pop(k))
    for name in list(p.TIME_FIELDS) + [r + s for r in ROLES for s in SUFFIXES]:
        for kind, value in [("bool", True), ("float", 1155.0), ("string", "1155"), ("negative", -1), ("large", 2**63)]:
            row_case(name + "_" + kind, lambda a, b, n=name, v=value: b.update({n: v}))
    row_case("row_model_fit_time_float", lambda a, b: b["candidate_model"].update(all_fits_completed_ms=900.0))

    def bool_alias(plan, row):
        for role in ROLES:
            plan[role]["all_fits_completed_ms"] = 1
            row[role + "_model"]["all_fits_completed_ms"] = True
        row["plan_sha256"] = p.digest(plan)

    row_case("row_model_fit_time_bool", bool_alias)
    cap = {key: p.digest(key) for key in p.CAPTURE_PINS}
    cap["inference_config_sha256"] = p.digest("config")
    cap["feature_bytes_sha256"] = p.digest("features")
    cap["prefix_tensors"] = {key: p.digest(key) for key in p.STAGE_DEPENDENCIES["act_head.2_input"]}

    def cache_case(name, stage, left, right, expected):
        result = p.activation_reuse(stage, left, right)
        cases.append({"case": name, "expected": expected, "actual": result["compatible"], "reasons": result["reasons"]})

    for stage, expected in [("scorer.3_input", True), ("act_head.2_input", False)]:
        left, right = dict(cap, stage=stage), dict(copy.deepcopy(cap), stage=stage)
        right["prefix_tensors"]["model.scorer.3.A"] = p.digest("price-edit")
        cache_case("price_edit_" + stage, stage, left, right, expected)
    left = dict(cap, stage="scorer.1_input")
    cache_case("valid_cache", "scorer.1_input", left, copy.deepcopy(left), True)
    cache_case("stage_disagreement", "scorer.1_input", dict(left, stage="act_head.2_input"), left, False)
    cache_case("feature_digest_disagreement", "scorer.1_input", left, dict(left, feature_bytes_sha256=p.digest("different")), False)
    cache_case("inference_config_disagreement", "scorer.1_input", left, dict(left, inference_config_sha256=p.digest("different")), False)
    optional = copy.deepcopy(left)
    del optional["feature_bytes_sha256"]
    cache_case("optional_requested_feature_hash", "scorer.1_input", left, optional, True)
    plan, row = fixture(p)
    bad = copy.deepcopy(row)
    bad["candidate_prediction_sha256"] = None
    result = p.audit_rows(plan, [bad, row], 1500)
    cases.append({"case": "invalid_duplicate_preempts_valid", "expected": 1,
                  "actual": result["accepted_rows"], "reasons": result["results"]})
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "overflow.json"
        path.write_text('{"v":1e999}')
        try:
            value = p.load_json(path)["v"]
            cases.append({"case": "json_overflow", "expected": "rejected", "actual": str(value)})
        except ValueError:
            cases.append({"case": "json_overflow", "expected": "rejected", "actual": "rejected"})
    for record in cases:
        record["matched_expectation"] = type(record["expected"]) is type(record["actual"]) and record["expected"] == record["actual"]
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "prospective.py")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.read_bytes()
    module = types.ModuleType("reviewed_prospective")
    module.__file__ = str(args.source)
    exec(compile(source, str(args.source), "exec"), module.__dict__)
    cases = run(module)
    result = {"schema": "hepta.wsp.independent-prospective-review.v1",
              "reviewed_source_path": str(args.source), "reviewed_source_sha256": hashlib.sha256(source).hexdigest(),
              "qualification_source_sha256": hashlib.sha256((ROOT / "qualify_prospective.py").read_bytes()).hexdigest(),
              "probe_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "actual_market_rows": 0, "synthetic_adversarial_controls": True,
              "case_count": len(cases), "matched_expectations": sum(c["matched_expectation"] for c in cases), "cases": cases}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"source_sha256": result["reviewed_source_sha256"], "cases": len(cases),
                      "unexpected": [c for c in cases if not c["matched_expectation"]]}, indent=2))


if __name__ == "__main__":
    main()
