"""Consume the one closed capture and its exact prior18 receipt; never rerun them."""
import json
from saved_internal_law import need
from saved_law_catalog import ORDER
import law_run_checks as qualification

OUTPUT_NAMES = tuple(name + suffix for name in ORDER for suffix in
    (".P1078.npz", ".C512.npz", ".law_snapshot.npz", ".old_field_words.npz"))
COST_FIELDS = ("linear_attempted_mac", "linear_returned_mac",
    "moment_exp_attempted_elements", "moment_exp_returned_elements",
    "metric_scalar_attempted", "metric_scalar_returned")
TOTALS = dict(zip(COST_FIELDS, (2090561088, 2090561088, 1034880, 1034880,
                              112585392, 112585392)))


def closed_H(h):
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code", "complete",
        "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"}
        and type(h["job_id"]) is str and bool(h["job_id"])
        and type(h["request_digest"]) is str and len(h["request_digest"]) == 64
        and all(c in "0123456789abcdef" for c in h["request_digest"])
        and type(h["exit_code"]) is int and h["exit_code"] == 0
        and all(h[k] is True for k in ("complete", "durable", "terminal_confirmed",
                                     "stdout_eof", "stderr_eof")), "actual_closed_capture_H")


def original_sources(freeze_raw, manifest_raw, pin, plan):
    freeze, manifest = json.loads(freeze_raw), json.loads(manifest_raw)
    need(pin(freeze_raw) == plan["capture_source_freeze"]
         and pin(manifest_raw) == plan["capture_source_manifest"]
         and freeze["schema"] == "hepta.internal-soft-law.execution-freeze.v1"
         and manifest["schema"] == "hepta.internal-soft-law.execution-manifest.v1"
         and freeze["source_root"] == manifest["source_root"] == plan["capture_source_root"],
         "exact_original_capture_source")
    sources, members = freeze["files"], manifest["files"]
    need(type(sources) is dict and type(members) is dict
         and len(sources) == 30 and len(members) == 31
         and "SOURCE_FREEZE.json" not in sources
         and set(members) == (set(sources) | {"SOURCE_FREEZE.json"})
         and {k: members["SOURCE_FREEZE.json"][k] for k in ("bytes", "sha256")}
             == plan["capture_source_freeze"]
         and all(p == {k: members[n][k] for k in ("bytes", "sha256")}
                 for n, p in sources.items()), "whole_original_thirty_payload_map")
    return sources


def producer_inputs(inputs):
    values = dict(inputs["weight_inputs"])
    for column in inputs["expected_columns"]:
        name = column["name"]
        values[name + ".P1078"] = column["current_comparison"]
        values[name + ".C512"] = column["current_C_table"]
    need(len(values) == 14, "original_fourteen_capture_inputs")
    return {name: {k: row[k] for k in ("bytes", "sha256")} for name, row in values.items()}


def admit(qualification_raw, qualification_manifest, capture_raw, capture_manifest,
          auth, sources, inputs, plan):
    q, c = auth["qualification"], auth["capture"]
    need(q == plan["qualification"], "one_fixed_actual_eighteen_qualification")
    qa = qualification.admission(qualification_raw, qualification_manifest, q, sources,
                                  plan["capture_source_freeze"], plan["capture_source_manifest"])
    need(c == plan["capture"], "one_fixed_actual_capture")
    closed_H(c["actual_H"])
    need(type(c) is dict and set(c) == {"actual_H", "result", "manifest", "artifacts"}
         and type(c["artifacts"]) is dict and set(c["artifacts"]) == set(OUTPUT_NAMES),
         "closed_capture_complete_twelve_artifact_binding")
    manifest = json.loads(capture_manifest)
    need(manifest == c["artifacts"] | {"RESULT.json": c["result"]},
         "complete_original_capture_manifest")
    r = json.loads(capture_raw)
    need(r["schema"] == "hepta.internal-soft-law.owner-result.v1" and r["source_revision"] == 1
         and r["stage"] == "capture" and r["output"] == plan["capture_output_root"]
         and r["passed"] is True and r["first_error"] is None and r["final_errors"] == []
         and r["source_before"] == r["source_after"] == sources
         and r["source_freeze"] == plan["capture_source_freeze"]
         and r["source_manifest"] == plan["capture_source_manifest"]
         and r["input_before"] == r["input_after"] == producer_inputs(inputs),
         "actual_capture_source_input_and_terminal_join")
    need(r["qualification_cases"] is None and r["qualification_admission"] == qa
         and r["qualification_after"] == {k: q[k] for k in ("result", "manifest")}
         and r["outputs"] == c["artifacts"], "same_qualification_and_all_outputs")
    epoch = r["current_epoch"]
    need(r["runtime_preflight_status"] == "complete_in_this_H"
         and epoch["snapshots"]["before"]["complete"] is True
         and epoch["snapshots"]["after"]["complete"] is True
         and all(r[n]["cleanup_errors"] == [] for n in
             ("named_IO_before_RESULT", "readback_IO_before_RESULT", "output_IO_before_RESULT")),
         "closed_capture_epoch_and_cleanup")
    study, work = r["study"], r["study"]["capture"]
    need(tuple(study["completed"]) == tuple(work["attempted"]) == tuple(work["completed"]) == ORDER
         and study["complete_cost"] == study["partial_cost"] == TOTALS
         and work["first_error"] is None and work["full_summary_contexts"] == 3234
         and work["copy_reserved"] == work["copy_returned"] == 113094192
         and work["identity_reserved"] == work["identity_returned"] == 719184
         and work["cost_check_elements"] == 16320
         and all(type(work[k]) is int and work[k] == 0 for k in
                 ("updates", "reverse_calls", "random_draws", "root_log_calls")),
         "complete_paid_three_policy_capture")
    expected_batches = [(name, offset, min(64, 1078-offset))
                        for name in ORDER for offset in range(0, 1078, 64)]
    need(len(work["full_score_calls"]) == 51, "all_fifty_one_original_paid_batches")
    for row, (name, offset, count) in zip(work["full_score_calls"], expected_batches):
        w = row["work"]
        need((row["phase"], row["offset"], row["contexts"]) == (name, offset, count)
             and row["returned"] is True and w["completed"] is True and w["first_error"] is None
             and w["planned_mac"] == w["linear_attempted_mac"] == w["linear_returned_mac"] == 646432*count
             and w["moment_exp_attempted_elements"] == w["moment_exp_returned_elements"] == 320*count
             and w["metric_scalar_attempted"] == w["metric_scalar_returned"] == 34808*count+320,
             "same_complete_batch_work")
    need({k: sum(row["work"][k] for row in work["full_score_calls"]) for k in COST_FIELDS} == TOTALS,
         "capture_batch_total_join")
    need(set(work["endpoints"]) == set(ORDER), "all_three_endpoint_identity_records")
    for column in inputs["expected_columns"]:
        e = work["endpoints"][column["name"]]
        need(e["complete"] is True and e["failure"] is None
             and e["parameter_before"] == e["parameter_after"] == column["parameter_identity"]
             and e["buffers_before"] == e["buffers_after"] == column["buffers"],
             "original_eighteen_parameters_and_three_buffers")
    need(tuple(row["name"] for row in study["serialization"]) == OUTPUT_NAMES
         and all(row["validated"] is True and row["error"] is None for row in study["serialization"])
         and study["snapshot_hash_bytes"] == 112403328
         and study["snapshot_decode"]["member_count"] == 42
         and study["snapshot_decode"]["first_error"] is None
         and all(row["complete"] is True for row in study["snapshot_decode"]["archives"]),
         "complete_original_snapshot_payload_validation")
    return dict(qualification=qa, capture_H=c["actual_H"], capture_result=c["result"],
        capture_manifest=c["manifest"], artifacts=c["artifacts"], prior_paid_work=TOTALS,
        original_source_freeze=plan["capture_source_freeze"],
        original_source_manifest=plan["capture_source_manifest"],
        capture_payloads_read_here="three law_snapshot and three P1078 files only",
        other_six_payloads="pins and completed producer validated; bytes not reread here",
        old_qualifications_replayed=0, models_replayed=0)
