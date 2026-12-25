"""Fixed canonical-law and true training-target admission; no model construction."""
import json
import struct
import time
import numpy as np
from rescore_arrays import decode, data_gate, pin as array_pin
from canonical_reward_math import need, EXP_COUNTS

ORDER = ("initial_baseline", "mean600", "full_root600")
CONTEXTS = ((0, 1059), (1, 205))
LAW_NAMES = tuple("LAW_" + name + "_P" + str(i) + ".json" for name in ORDER for i in (0, 1))


def closed_H(h):
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code",
         "complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"}
         and type(h["job_id"]) is str and bool(h["job_id"])
         and type(h["request_digest"]) is str and len(h["request_digest"]) == 64
         and all(c in "0123456789abcdef" for c in h["request_digest"])
         and type(h["exit_code"]) is int and h["exit_code"] == 0
         and all(h[k] is True for k in ("complete", "durable", "terminal_confirmed",
                                       "stdout_eof", "stderr_eof")), "closed_successful_H")


def closed_result(r):
    need(r["passed"] is True and r["first_error"] is None and r["final_errors"] == []
         and r["runtime_preflight_status"] == "complete_in_this_H"
         and all(r["current_epoch"]["snapshots"][p]["complete"] is True for p in ("before", "after"))
         and r["current_epoch"]["cleanup_errors"] == []
         and all(r[n]["cleanup_errors"] == [] for n in
                 ("named_IO_before_RESULT", "readback_IO_before_RESULT", "output_IO_before_RESULT")),
         "complete_source_epoch_and_output_result")


def case_gate(record, expected):
    need(record["schema"] == "hepta.canonical-reward.fixed-cases.v1"
         and record["passed"] is True and record["completed"] is True
         and record["first_error"] is None and record["synthetic_scope"] is True
         and record["actual_model_calls"] == 0
         and record["actual_law_or_data_identity_certified"] is False, "new_twelve_cases_complete")
    rows = record["cases"]
    need(len(rows) == 12 and len(expected["case_table"]) == 12, "twelve_case_count")
    for row, prior in zip(rows, expected["case_table"]):
        need(row["name"] == prior["name"] and row["status"] == prior["outcome"]
             and row.get("code") == prior["error"], "exact_case_name_and_outcome")
    work, comparisons = record["score_work"], record["comparison_work"]
    need(len(work) == 9 and sum(w["completed"] for w in work) == 5
         and sum(w["first_error"] is not None for w in work) == 4
         and len(comparisons) == 2 and all(w["completed"] and w["first_error"] is None for w in comparisons),
         "all_success_and_failure_work_instances")
    fields = (("integer_expression_units_reserved", "score_expression_reservations"),
              ("word_decodes", "word_decodes_reserved"), ("pixel_terms", "pixel_terms_reserved"),
              ("input_hash_bytes", "input_hash_bytes_reserved"))
    need(all(sum(w["attempted"][key] for w in work) == expected[name] for key, name in fields)
         and sum(w["integer_expression_units_reserved"] for w in comparisons)
             == expected["comparison_expression_reservations"]
         and record["interval_delta"] == {k: 6*v for k, v in EXP_COUNTS.items()}
         and sum(w["reward_moment_exp_started"] for w in work)
             == sum(w["reward_moment_exp_returned"] for w in work) == 6,
         "qualification_exact_cost_including_rejections")
    cap = record["budget_refusal_work"]
    need(all(v == 0 for v in cap["attempted"].values())
         and cap["reward_moment_exp_started"] == 0, "preoperation_budget_refusal")
    return dict(cases=12, returns=7, expected_rejections=5, score_calls=9,
                reward_moment_exp=6, interval_delta=record["interval_delta"],
                synthetic_only=True, old_qualifications_replayed=0)


def admit_qualification(raw, manifest_raw, auth, plan, sources):
    q = auth["qualification"]
    need(type(q) is dict and set(q) == {"actual_H", "result", "manifest"},
         "one_actual_new_qualification")
    closed_H(q["actual_H"])
    need(json.loads(manifest_raw) == {"RESULT.json": q["result"]}, "qualification_full_manifest")
    r = json.loads(raw)
    closed_result(r)
    need(r["schema"] == "hepta.canonical-reward.owner-result.v1" and r["source_revision"] == 1
         and r["stage"] == "qualification" and r["output"] == plan["outputs"]["qualification"]
         and r["profile"] == plan and r["source_before"] == r["source_after"] == sources
         and r["source_freeze"] == auth["source_freeze"]
         and r["source_manifest"] == auth["source_manifest"]
         and r["input_before"] == r["input_after"] == {} and r["outputs"] == {}
         and r["study"] is None and r["qualification_admission"] is None,
         "same_frozen_source_new_qualification")
    report = case_gate(r["checks"], plan["qualification"])
    return dict(actual_H=q["actual_H"], result=q["result"], manifest=q["manifest"], **report)


def admit_canonical(raw, manifest_raw, source_raw, plan, inputs):
    prior = plan["canonical"]
    closed_H(prior["actual_H"])
    freeze = json.loads(source_raw["CANONICAL_SOURCE_FREEZE.json"])
    old_plan = json.loads(source_raw["CANONICAL_EXECUTION_PLAN.json"])
    need(freeze["schema"] == "hepta.canonical-single-path-law.freeze.v1"
         and freeze["source_root"] == prior["source_root"] and len(freeze["files"]) == 45,
         "original_canonical_source_freeze")
    review = json.loads(source_raw["CANONICAL_ROOT_REVIEW.json"])
    need(review["actual_H"] == prior["actual_H"]["job_id"]
         and review["request_digest"] == prior["actual_H"]["request_digest"]
         and review["all6_complete"] is True and review["all_originals_fully_read"] is True
         and review["full_source_and_input_first_last_equal"] is True
         and review["model_and_public_first_last_equal"] is True
         and review["original_manifest_exact"] is True
         and review["old_selected_projection"] == 30 and review["old_batch_projection"] == 8,
         "Root_complete_canonical_original_review")
    r = json.loads(raw)
    closed_result(r)
    expected_inputs = {n: {k: v[k] for k in ("bytes", "sha256")} for n, v in inputs["weight_inputs"].items()}
    for role in ("qualification", "capture", "original_comparison"):
        p = old_plan["prerequisites"][role]
        for kind in (("result", "manifest", "comparisons") if role == "original_comparison"
                     else ("result", "manifest")):
            expected_inputs[role + "_" + kind] = p[kind]
    need(r["schema"] == "hepta.canonical-single-path-law.owner-result.v1"
         and r["source_revision"] == 1 and r["stage"] == "canonical_law"
         and r["output"] == prior["output"] and r["profile"] == old_plan
         and r["source_freeze"] == prior["source_freeze"]
         and r["source_manifest"] == prior["source_manifest"]
         and r["source_before"] == r["source_after"] == freeze["files"]
         and len(expected_inputs) == 15 and r["input_before"] == r["input_after"] == expected_inputs,
         "actual_canonical_source_and_all_original_inputs")
    need(r["outputs"] == prior["artifacts"]
         and json.loads(manifest_raw) == prior["artifacts"] | {"RESULT.json": prior["result"]},
         "whole_canonical_output_manifest")
    study = r["study"]
    need(study["passed"] is True and study["completed"] is True
         and study["first_error"] is None and study["final_errors"] == []
         and study["public_before"] == study["public_after"] == plan["contexts"]
         and study["original_strict_comparison"] == {"passed": 8, "cases": 30, "modified": False}
         and study["network_totals"]["calls_started"] == study["network_totals"]["calls_returned"] == 1920
         and study["network_totals"]["network_returned"]["linear_mac"] == 24178560,
         "closed_original_six_laws_and_unchanged_negative_reference")
    expected = [(name, i, identity, "LAW_" + name + "_P" + str(i) + ".json")
                for name in ORDER for i, identity in CONTEXTS]
    need(len(study["groups"]) == 6, "six_original_groups")
    for group, (name, i, identity, artifact) in zip(study["groups"], expected):
        need((group["policy"], group["index"], group["identity"], group["artifact"])
             == (name, i, identity, artifact) and group["status"] == "law_complete"
             and group["error"] is None and group["positive_leaves"] == group["calls_started"] == 320,
             "same_original_positive_group")
    return dict(actual_H=prior["actual_H"], result=prior["result"], manifest=prior["manifest"],
        source_freeze=prior["source_freeze"], inherited_model_calls=1920,
        inherited_linear_MAC=24178560, original_strict_reference_passed=8,
        original_reference_cases=30, original_reference_changed=False,
        new_model_calls=0, full_P1078_C512_gate_transfer=None)


def prepare_targets(raw, inputs, plan, record, pin, deadline):
    need(time.monotonic() < deadline, "target_preparation_deadline")
    data = decode(raw["train"], "train", record["decode"])
    cohort = decode(raw["cohort"], "cohort", record["decode"])
    need({n: plan["data_files"][n] for n in ("train", "cohort")}
         == {n: inputs["weight_inputs"][n] for n in ("train", "cohort")},
         "same_original_data_source_rows")
    common = inputs["original_data_gate_common"]
    data_gate(data, cohort, {"common": common})
    need(data["id"].tolist() == inputs["train_ids"]
         and cohort["id"].tolist() == inputs["constraint_ids"], "complete_original_ID_arrays")
    record["archive_binding_hash_bytes"] = sum(len(raw[n]) for n in ("train", "cohort"))
    record["data_join"] = dict(P=1078, C=512, complete_four_fields_equal=True,
        C_is_exact_P_prefix=True, decoder="unchanged rescore_arrays.py",
        header_binding="Pinned whole NPZ bytes, full member CRC, original exact NPY header/shape/dtype gate",
        archive_pins={n: pin(raw[n]) for n in ("train", "cohort")})
    record["target_copy_bytes_reserved"] += 3072
    record["target_hash_bytes_reserved"] += 3616
    record["target_float_hex_exports_reserved"] += 128
    records = []
    for position, (index, identity) in enumerate(CONTEXTS):
        need(time.monotonic() < deadline, "target_preparation_deadline")
        public = np.array(data["x"][index:index+1], dtype="<f8", order="C", copy=True)
        target = np.array(data["target"][index], dtype="<f8", order="C", copy=True)
        label = int(data["label"][index])
        public_pin, target_pin = array_pin(public), array_pin(target)
        label_raw = struct.pack("<q", label)
        row = dict(index=index, identity=identity, pin=public_pin)
        need(row == plan["contexts"][position] and int(data["id"][index]) == identity,
             "original_public_words_match_canonical_law")
        records.append(dict(index=index, identity=identity, public=public_pin,
            target_f32=array_pin(data["target"][index]), target_f64=target_pin,
            label=label, label_pin=pin(label_raw), id_pin=array_pin(data["id"][index:index+1]),
            target_hex=[float(v).hex() for v in target],
            source_members=dict(public="x.npy", target="target.npy", label="label.npy", identity="id.npy"),
            source_row=index, target_cast="exact finite F32 to F64, same original tensor_data conversion"))
    record["targets"] = records
    record["target_copy_bytes_returned"] = 3072
    record["target_hash_bytes_returned"] = 3616
    record["target_float_hex_exports_returned"] = 128
    return records
