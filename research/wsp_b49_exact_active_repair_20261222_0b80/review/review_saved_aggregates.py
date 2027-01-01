"""Saved public metadata review only; never imports the scientific program."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public_delivery"
reads = {}
checks = []


def read(relative):
    p = ROOT / relative
    raw = p.read_bytes()
    assert len(raw) <= 128 * 1024, relative
    reads[relative] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    assert sum(x["bytes"] for x in reads.values()) <= 2 * 1024 * 1024
    return raw


def obj(relative):
    return json.loads(read(relative))


def check(name, condition):
    assert condition, name
    checks.append(name)


def pin(relative, expected):
    raw = read(relative)
    check("pin:" + relative, len(raw) == expected["bytes"] and
          hashlib.sha256(raw).hexdigest() == expected["sha256"])
    return raw


def unwrap(x):
    if x.get("structuredContent"):
        return x["structuredContent"]
    assert not x.get("isError")
    return json.loads(x["content"][0]["text"])


def terminal(directory, expected_id, stdout_size):
    raw = obj(directory + "/H_ORIGINAL_TERMINAL.json")
    check(directory + ":two-complete-observations", len(raw) == 2 and
          all(r["status"] == "fulfilled" for r in raw))
    status, logs = [unwrap(r["value"]) for r in raw]
    check(directory + ":durable-success", status["job_id"] == logs["job_id"] == expected_id and
          status["state"] == "succeeded" and status["exit_code"] == 0 and
          all(status[k] is True for k in ("output_complete", "output_durable",
                                         "terminal_publication_confirmed")) and
          not status["timed_out"] and not status["cancelled"])
    output = {}
    for stream, size in (("stdout", stdout_size), ("stderr", 0)):
        info = logs[stream]
        data = bytes.fromhex(info["bytes_hex"])
        check(directory + ":" + stream + "-whole-log", info["offset"] == 0 and
              info["eof"] is True and info["size"] == info["next_offset"] == len(data) == size and
              status["log_bytes"][stream] == {"seen": size, "stored": size} and
              status["log_synced"][stream] is True and not status["log_truncated"][stream] and
              status["log_errors"][stream] is None)
        check(directory + ":" + stream + "-saved-copy", read(directory + "/" + stream + ".log") == data)
        output[stream] = data
    return json.loads(output["stdout"])


def write(name, value):
    (OUT / name).write_bytes((json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())


def main():
    p = obj("REAL_PROTOCOL_FROZEN.json")
    s = obj("SYNTHETIC_PROTOCOL_FROZEN.json")
    check("frozen-protocol-and-source-family", p["status"] == s["status"] == "FROZEN_REVIEWED_ONCE" and
          p["source_files"] == s["source_files"] and len(p["source_files"]) == 20)
    for name, expected in p["source_files"].items():
        pin("full_source_review_v2/" + name, expected)
    top = obj("real_execution_v1/downloaded_output/RESULT.json")
    repair = obj("real_execution_v1/downloaded_output/repair/RESULT.json")
    actual = obj("real_execution_v1/downloaded_output/actual/RESULT.json")
    tiny = obj("synthetic_execution_v1/downloaded_output/RESULT.json")
    r, a, q = repair["analysis"], actual["analysis"], tiny["analysis"]
    check("complete-public-aggregates", all(x["complete"] is True for x in (top, repair, actual, tiny)) and
          top["failure"] is None and top["actual_teacher_realized"] is True)
    check("phase-dictionaries-identical", top["phases"] == {"repair": r, "actual": a})
    check("original-axis-and-teacher", top["teacher"] == p["teacher"] == "filtered_direct_belief49" and
          top["worlds"] == r["worlds"] == a["worlds"] == 177 and
          top["support_states"] == r["support_rows"] == a["support_rows"] == 1236)
    check("fixed-active-and-original-row-contract", r["original_active_rows"] == 23 and
          r["original_inequalities"] == 1977 and r["original_strict_margin"] == "1/1099511627776" and
          not r["teacher_changed"] and not r["original_bounds_changed"] and r["QP_calls"] == 0)
    check("one-repair-one-serialization", r["exact_projection_calls"] == r["serialization_calls"] == 1 and
          all(repair["ledger"][k] == 1 for k in ("exact_projection_calls_started", "exact_projection_calls_returned",
                                               "serialization_calls_started", "serialization_calls_returned")) and
          all(repair["ledger"][k] == 49 for k in ("RN_coordinates_intended", "RN_coordinates_returned", "RN_word_checks_completed")))
    check("all-exact-and-storage-gates-pass", all(r[k] is True for k in
          ("exact_guarded_rows_pass", "exact_original_sphere_pass", "serialized_original_rows_pass",
           "serialized_original_sphere_pass", "protected147_exact", "producer_eligible")))
    check("actual-parent-and-candidate-complete", a["parent_head_calls"] == a["candidate_head_calls"] == 1236 and
          all(actual["ledger"][k] == 1236 for k in ("baseline_head_calls_started", "baseline_head_calls_completed",
                                                  "candidate_head_calls_started", "candidate_head_calls_completed")))
    check("actual-original-producer-pass", a["accepted"] is True and a["parent_all_Q_bytes_match"] is True and
          a["teacher_action_mismatches"] == a["fixed_Q0_to_Q3_mismatches"] == 0 and
          a["changed_supported_actions_vs_parent"] == 24 and a["protected147_exact"] is True and
          a["exact_original_sphere_pass"] is True and a["producer"]["full_Q_and_sigmoid_AST_preserved"] is True)
    check("inherited-quality-only", a["teacher_PMF_reused"] is True and
          all(a[k] == 0 for k in ("new_DP", "new_PMF", "new_encoder_calls", "new_worlds")) and
          not a["independent_law_claimed"] and not a["production_NDU"] and not a["calibration_claimed"])
    check("old-failure-retained", r["original_candidate_failure_retained"] is True and
          a["original_failed_candidate_retained"] is True and
          r["binding"]["old_candidate_accepted"] is False and not top["ideal_family_excluded"] and
          not top["actual_F64_family_excluded"] and top["post_hoc_exposed_development_only"] is True)
    check("synthetic-127-and-no-actual-work", q["passed"] is True and q["counts"]["assertions"] == 127 and
          q["counts"]["repair_intended"] == 8 and q["counts"]["repair_returned"] == 5 and
          q["counts"]["rejection_observed"] == 3 and
          all(q[k] == 0 for k in ("actual_payload_reads", "real_payload_reads", "head_calls", "model_calls", "QP_calls", "BFS_calls", "DP_calls", "PMF_calls")) and
          q["self_authored_qualification_not_independent_peer_review"] is True)
    check("protocol-identities", top["protocol_sha256"] == repair["protocol_sha256"] == actual["protocol_sha256"] ==
          reads["REAL_PROTOCOL_FROZEN.json"]["sha256"] and
          tiny["protocol_sha256"] == reads["SYNTHETIC_PROTOCOL_FROZEN.json"]["sha256"])
    for phase, result in (("repair", repair), ("actual", actual)):
        prefix = "real_execution_v1/downloaded_output/" + phase + "/"
        seal = json.loads(pin(prefix + "PHASE_SEAL.json", top["phase_seals"][phase]))
        pin(prefix + "RESULT.json", seal["result"])
        pin(prefix + "OUTPUT_MANIFEST.json", seal["manifest"])
        child = top["children"][phase]
        check(phase + ":child-returned-complete", child["returncode"] == child["observed_final_returncode"] == 0 and
              child["logs_complete"] is True and not child["log_truncated"] and seal["complete"] is True)
        for stream in ("stdout", "stderr"):
            pin("real_execution_v1/downloaded_output/" + phase + "_" + stream + ".log", child["logs"][stream])
    profiles = obj("real_execution_v1/downloaded_output/actual/NUMERIC_PROFILES.json")
    check("pre-post-profile-identical", len(profiles) == 2 and profiles[0] == profiles[1] and
          profiles[0]["numpy"] == "2.3.5" and profiles[0]["FE_TONEAREST"] is True and
          profiles[0]["openblas"][0]["num_threads"] == 1)
    real_end = terminal("real_execution_v1", "1a29ebdb782-d253-bbe7", 435)
    tiny_end = terminal("synthetic_execution_v1", "1a29eb70ace-d253-bb4d", 546)
    pin("real_execution_v1/downloaded_output/RESULT.json", real_end["result"])
    pin("synthetic_execution_v1/downloaded_output/RESULT.json", tiny_end["result"])
    full = obj("real_execution_v1/FULL_READBACK.json")
    root = obj("real_execution_v1/ROOT_FULL_OUTPUT_READBACK.json")
    check("saved-full-byte-receipts-agree", full["complete"] is True and full["total_files"] == root["full_output_files"] == 40 and
          full["total_bytes"] == root["full_output_bytes"] == 848210 and len(full["files"]) == 40 and
          sum(v["bytes"] for v in full["files"].values()) == 848210 and
          full["post_artifact_fsync"] == real_end["after_artifact_fsync"] == root["post_artifact_fsync"])
    summary = {
        "schema": "hepta.b49-exact-active.public-summary.v1", "complete": True,
        "scope": "fixed177 exposed own-law teacher realization; same saved hidden features and original cached AST",
        "teacher": top["teacher"], "worlds": 177, "support_states": 1236,
        "original_inequalities": 1977, "fixed_old_active_rows": 23,
        "exact_repair_calls": 1, "serialization_calls": 1, "RN_conversions": 49,
        "protected_words": 147, "original_radius_and_acceptance_bounds_unchanged": True,
        "exact_guarded_rows_pass": True, "serialized_original_rows_pass": True,
        "original_ball_pass": True, "protected147_pass": True,
        "actual_parent_heads": 1236, "actual_candidate_heads": 1236,
        "parent_Q_bitmatch": True, "teacher_action_mismatches": 0,
        "fixed_Q0_Q3_mismatches": 0, "changed_support_actions_vs_parent": 24,
        "candidate": r["files"]["candidate"], "teacher_PMF_inherited": True,
        "new_QP_or_optimizer_search": False, "new_DP_or_PMF": False,
        "new_encoder_or_worlds": False, "production_NDU": False,
        "original_failed_candidate_retained": True,
        "inherited_fixed177_uniform_own_mixture_approximation": {
            "delta_mean_reward": "+0.010916200", "delta_CVaR95_loss": "-0.001937969",
            "all177_worlds_all_threshold_stoploss_nonincrease": True,
            "new_quality_estimation_in_this_event": False,
            "mixture_source_commit": "2ffcf44091713cbf6e426c88d7a48e8f487b9fb6",
            "stoploss_source_commit": "97c48b96c4c7e7f1475b106fcae248497fce3c96"},
        "synthetic": {"assertions": 127, "head_calls": 0,
                      "self_authored_qualification_root_independently_reviewed": True,
                      "after_artifact_fsync": tiny_end["after_all_artifact_fsync"]},
        "real_after_artifact_fsync_before_final_stdout": real_end["after_artifact_fsync"],
        "prior_QP_event_cost_not_in_new_cost": {"combined_reaped_cpu": "1.747821756", "wall": "1.8235190238337964"},
        "full_output": {"files": 40, "bytes": 848210},
        "original_H": {"id": "1a29ebdb782-d253-bbe7", "durable_exit": 0, "stdout_bytes": 435, "stderr_bytes": 0},
        "scientific_aggregate_pin": reads["real_execution_v1/downloaded_output/RESULT.json"]}
    write("PUBLIC_SUMMARY.json", summary)
    write("SAVED_AGGREGATE_REVIEW.json", {
        "schema": "hepta.exact-repair.saved-public-aggregate-review.v1", "complete": True,
        "checks": checks, "check_count": len(checks), "input_files": reads,
        "target_imports": 0, "private_array_or_parameter_payload_reads": 0,
        "new_scientific_execution": False,
        "scope": "saved aggregate flags/counts/source pins/H logs only; root and producer full-byte receipts retained separately",
        "not_independent_recomputation_of_repair_rows_or_heads": True})
    print(json.dumps({"complete": True, "checks": len(checks), "metadata_source_files": len(reads),
                      "metadata_source_bytes": sum(x["bytes"] for x in reads.values()), "new_scientific_execution": False}))


if __name__ == "__main__":
    main()
