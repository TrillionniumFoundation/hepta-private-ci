"""Exercise chronology, frozen identity and PRICE-to-ACT dependencies."""
import copy
import json
from pathlib import Path
import tempfile
import time

import prospective as p


def fixture():
    model = {key: p.digest(key) for key in p.MODEL_PINS}
    model["all_fits_completed_ms"] = 900
    candidate = dict(model, adapter_sha256=p.digest("candidate"))
    plan = {"schema": p.SCHEMA, "purpose": "prospective_price_only",
            "freeze_ms": 1000, "embargo_ms": 100, "horizon_ms": 300,
            "maximum_feed_age_ms": 20, "parent": model, "candidate": candidate,
            "objective_sha256": p.digest("seven-class proper scores"),
            "source_stream_sha256": p.digest("synthetic stream"), "allowed_prior_roles": []}
    row = {"namespace": "PRICE", "input_sha256": p.digest("synthetic input"),
           "plan_sha256": p.digest(plan), "source_stream_sha256": plan["source_stream_sha256"],
           "prior_roles": [], "parent_model": model, "candidate_model": candidate,
           "parent_prediction_sha256": p.digest("parent prediction"),
           "candidate_prediction_sha256": p.digest("candidate prediction"),
           "oldest_input_event_ms": 1101, "newest_input_event_ms": 1150,
           "input_available_ms": 1151, "decision_ms": 1155, "outcome_end_ms": 1455,
           "parent_forward_started_ms": 1151, "parent_forward_completed_ms": 1152,
           "parent_prediction_committed_ms": 1153, "candidate_forward_started_ms": 1151,
           "candidate_forward_completed_ms": 1153, "candidate_prediction_committed_ms": 1154,
           "label_available_ms": 1460, "evaluated_ms": 1470}
    return plan, row


def main():
    started, results = time.perf_counter(), []
    plan, row = fixture()

    def check(name, truth):
        results.append({"case": name, "passed": bool(truth)})
        if not truth:
            raise AssertionError(name)

    def reject_row(name, changes, code):
        changed = copy.deepcopy(row)
        changed.update(changes)
        answer = p.audit_rows(plan, [changed], 1500)
        check(name, answer["accepted_rows"] == 0 and code in answer["results"][0]["reasons"])

    valid = p.audit_rows(plan, [row], 1500)
    check("new_mature_frozen_paired_observation", valid["accepted_rows"] == 1)
    check("temporal_pass_never_implies_independence_or_pnl_or_promotion",
          not any(valid[key] for key in ("independent_samples_proved",
                                        "market_return_evaluation_permitted", "promotion_permitted")))
    reject_row("historical_training_is_not_holdout", {"prior_roles": ["training", "selection"]}, "PREVIOUS_EXPOSURE")
    reject_row("missing_exposure_is_not_empty_exposure", {"prior_roles": None}, "UNKNOWN_EXPOSURE")
    reject_row("freeze_boundary_is_excluded", {"oldest_input_event_ms": 1100}, "INPUT_PRECEDES_FROZEN_TRIAL")
    reject_row("later_anchor_does_not_hide_old_history", {"oldest_input_event_ms": 100}, "INPUT_PRECEDES_FROZEN_TRIAL")
    reject_row("old_feed_with_new_capture_is_rejected", {"newest_input_event_ms": 1120}, "STALE_FEED")
    reject_row("future_input_is_not_causal", {"input_available_ms": 1156}, "NONCAUSAL_TIME_ORDER")
    reject_row("immature_label_is_rejected", {"label_available_ms": 1480}, "NONCAUSAL_TIME_ORDER")
    reject_row("wrong_prediction_horizon", {"outcome_end_ms": 1454}, "LABEL_HORIZON_MISMATCH")
    reject_row("future_evaluation_receipt", {"evaluated_ms": 1501}, "NONCAUSAL_TIME_ORDER")
    reject_row("bool_is_not_timestamp", {"decision_ms": True}, "MISSING_OR_INVALID_TIME:decision_ms")
    reject_row("missing_prediction_is_not_zero_gain", {"candidate_prediction_sha256": None}, "MISSING_PAIRED_PREDICTION:candidate")
    reject_row("missing_forward_time_is_not_prospective", {"parent_forward_started_ms": None}, "MISSING_PREDICTION_TIME:parent")
    reject_row("label_visible_before_candidate_prediction", {"candidate_forward_started_ms": 1461,
               "candidate_forward_completed_ms": 1462, "candidate_prediction_committed_ms": 1463}, "NONCAUSAL_PREDICTION:candidate")
    reject_row("prediction_not_sealed_at_decision", {"parent_prediction_committed_ms": 1156}, "NONCAUSAL_PREDICTION:parent")
    changed_model = dict(row["candidate_model"], adapter_sha256=p.digest("retrained"))
    reject_row("candidate_retrained_after_freeze", {"candidate_model": changed_model}, "MODEL_BINDING:candidate")
    floating_completion = dict(row["parent_model"], all_fits_completed_ms=900.0)
    reject_row("float_model_timestamp_is_not_integer", {"parent_model": floating_completion}, "MODEL_BINDING:parent")
    reject_row("different_plan_cannot_reuse_evaluation", {"plan_sha256": p.digest("another")}, "BINDING:plan_sha256")
    duplicated = p.audit_rows(plan, [row, copy.deepcopy(row)], 1500)
    check("duplicate_inputs_not_independent_presentations", duplicated["accepted_rows"] == 1)
    bad_first = dict(row, prior_roles=["training"])
    repaired_duplicate = p.audit_rows(plan, [bad_first, row], 1500)
    check("rejected_record_does_not_consume_input", repaired_duplicate["accepted_rows"] == 1)
    overlapping = dict(row, input_sha256=p.digest("overlap"), oldest_input_event_ms=1200,
                      newest_input_event_ms=1250, input_available_ms=1251, decision_ms=1255,
                      parent_forward_started_ms=1251, parent_forward_completed_ms=1252,
                      parent_prediction_committed_ms=1253, candidate_forward_started_ms=1251,
                      candidate_forward_completed_ms=1253, candidate_prediction_committed_ms=1254,
                      outcome_end_ms=1555, label_available_ms=1560, evaluated_ms=1570)
    clusters = p.audit_rows(plan, [row, overlapping], 1600)
    check("overlapping_market_windows_share_a_cluster",
          clusters["accepted_rows"] == 2 and clusters["disjoint_interval_clusters"] == 1)
    missing_completion = copy.deepcopy(plan)
    del missing_completion["parent"]["all_fits_completed_ms"]
    try:
        p.validate_plan(missing_completion)
        check("fit_completion_required", False)
    except ValueError as error:
        check("fit_completion_required", str(error) == "MISSING_FIT_COMPLETION:parent")
    capture = {key: p.digest(key) for key in p.CAPTURE_PINS}
    capture["stage"] = "scorer.3_input"
    capture["feature_bytes_sha256"] = p.digest("captured feature bytes fixture")
    capture["prefix_tensors"] = {key: p.digest(key) for key in p.STAGE_DEPENDENCIES["act_head.2_input"]}
    request = copy.deepcopy(capture)
    request["prefix_tensors"]["model.scorer.3.A"] = p.digest("edited price readout")
    check("price_edit_can_reuse_unchanged_price_features",
          p.activation_reuse("scorer.3_input", capture, request)["compatible"])
    check("same_act_weights_do_not_reuse_act_after_price_edit",
          not p.activation_reuse("act_head.2_input", dict(capture, stage="act_head.2_input"),
                                dict(request, stage="act_head.2_input"))["compatible"])
    request["prefix_tensors"]["model.scorer.1.A"] = p.digest("edited feature producer")
    check("upstream_edit_invalidates_price_features",
          not p.activation_reuse("scorer.3_input", capture, request)["compatible"])
    request = dict(capture, numeric_sha256=p.digest("changed batch dtype or rng"))
    check("numeric_profile_is_part_of_cache_identity",
          not p.activation_reuse("scorer.3_input", capture, request)["compatible"])
    request = dict(capture, stage="act_head.2_input")
    check("wrong_layer_capture_cannot_be_relabeled",
          not p.activation_reuse("scorer.3_input", capture, request)["compatible"])
    request = dict(capture, feature_bytes_sha256=p.digest("different captured array"))
    check("requested_feature_bytes_are_bound",
          not p.activation_reuse("scorer.3_input", capture, request)["compatible"])
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "invalid.json"
        for name, raw in (("duplicate_json_key", '{"x":1,"x":2}'),
                          ("nonfinite_json", '{"x":NaN}'),
                          ("overflowed_json_number", '{"x":1e999}')):
            path.write_text(raw)
            try:
                p.load_json(path)
                check(name, False)
            except ValueError:
                check(name, True)
    output = {"schema": "hepta.wsp.prospective-qualification.v1", "synthetic_controls": True,
              "actual_market_rows": 0, "passed": all(r["passed"] for r in results),
              "cases": results, "wall_seconds": time.perf_counter() - started,
              "source_sha256": p.hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest()}
    Path(__file__).with_name("prospective_qualification.json").write_bytes(p.canonical(output) + b"\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
