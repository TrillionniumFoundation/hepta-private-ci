"""Read already completed preflight evidence; do not import or execute model code."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import zipfile


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    def reject(value):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def unwrap(record):
    if "response" in record:
        record = record["response"]
    if record.get("isError"):
        raise ValueError("tool reported error")
    if record.get("structuredContent") is not None:
        return record["structuredContent"]
    return parse(next(x["text"] for x in record["content"] if x["type"] == "text"))


def main(journal, prepared_root, output):
    wall = time.monotonic()
    cpu = time.process_time()
    journal, prepared_root, output = map(Path, (journal, prepared_root, output))
    output.mkdir(exist_ok=False)
    frozen = prepared_root / "prepared_v3"
    received = journal / "received_v3"
    relative = "pft971240_pythia_colab_metadata_preflight_v3"
    result = received / relative / "result"
    records, checks, snapshots = {}, [], {}
    io = {"reads_attempted": 0, "reads_completed": 0, "bytes_read": 0,
          "zip_members_decoded": 0, "zip_member_bytes": 0,
          "post_reads_attempted": 0, "post_reads_completed": 0, "post_bytes_read": 0}
    report = {"schema": "hepta.greedy-colab-preflight.postrun-audit.v3",
              "status": "running", "checks": checks, "inputs": records, "io": io,
              "scope": {"new_model_or_tokenizer_calls": 0, "new_cloud_calls": 0,
                        "new_scientific_runs": 0, "old_suite_replays": 0,
                        "original_metadata_payload_json_decodes": 0}}

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})
        if not value:
            raise ValueError("postrun check failed: " + name)

    def read(label, path, expected=None):
        io["reads_attempted"] += 1
        with path.open("rb") as handle:
            raw = handle.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError("audit input cap")
        io["bytes_read"] += len(raw)
        io["reads_completed"] += 1
        records[label] = identity(raw)
        snapshots[label] = (path, records[label])
        if expected is not None:
            check(label + ".fixed_identity", records[label] == expected)
        return raw

    def load(label, path, expected=None):
        return parse(read(label, path, expected))

    try:
        own = read("postrun_audit_source", Path(__file__))
        freeze = load("source_freeze", frozen / "SOURCE_FREEZE.json", {
            "bytes": 5139, "sha256": "b2b5092c0b96bf35cd6f8300ca7baba4d7003dfd6bdf7a4ab249666aaba55cb8"})
        protocol = load("frozen_protocol", frozen / "PROTOCOL_V1.json", {
            "bytes": 6026, "sha256": "28b14f7feeeff1209f66e96dcfbd0e5d621b1d7cdc390e618e558f602c0b4b32"})
        source = read("cloud_source", frozen / "GREEDY_COLAB_PREFLIGHT_V3.py", {
            "bytes": 103745, "sha256": "3a8e64f9272f35d8ed0aa6654500ca5e2b8da1e117bf35fde4b40ca9dce88518"})
        manifest_raw = read("input_manifest", frozen / "PRIVATE_INPUT_MANIFEST_V3.private.json", {
            "bytes": 999, "sha256": "6a8d589a70c1b54382cad213576304bc74a54dbf6fdb0df5b4527e1dfdc89f0c"})
        code_zip = read("code_archive", frozen / "SOURCE_CODE_PAYLOAD_V3.zip", {
            "bytes": 64641, "sha256": "83d5184b0d8444156b8039879e1402fbeb941d6295326ca184546d160d814a00"})
        import io as byte_io
        with zipfile.ZipFile(byte_io.BytesIO(code_zip)) as archive:
            names = archive.namelist()
            check("source_archive_exact_roster", set(names) == (set(freeze["files"]) - set(freeze["external_inputs"])) | {"SOURCE_FREEZE.json"})
            check("source_archive_unique_28_members", len(names) == len(set(names)) == 28)
            for name in names:
                data = archive.read(name)
                io["zip_members_decoded"] += 1
                io["zip_member_bytes"] += len(data)
                expected = records["source_freeze"] if name == "SOURCE_FREEZE.json" else freeze["files"][name]
                check("archive_member." + name, identity(data) == expected)
        for name, item in freeze["external_inputs"].items():
            read("external_original." + item["name"], frozen / "inputs" / item["name"],
                 {key: item[key] for key in ("bytes", "sha256")})
        check("code_source_below_normal_cap", len(source) <= protocol["source_limit_bytes"] == 262144)
        plan_bundle = load("plan_checkpoint", journal / "PLAN_COMPLETED_EXECUTE_NOT_SUBMITTED.private.json")
        plan = plan_bundle["PLANNED_OBJECT"]
        execute = load("execute_parsed", journal / "execution_v3/EXECUTE_RESULT.private.json")
        collect = load("collect_parsed", journal / "execution_v3/COLLECT_RESULT.private.json")
        check("execute_collect_ok", execute["ok"] is True and collect["ok"] is True)
        execute, collect = execute["result"], collect["result"]
        plan_read = unwrap(plan_bundle["PLAN_READ"])
        plan_stdout = bytes.fromhex(plan_read["stdout"]["bytes_hex"])
        check("plan_original_stdout_consistency", parse(plan_stdout) == {"ok": True, "result": plan})
        check("plan_original_stdout_complete", plan_read["stdout"]["offset"] == 0 and plan_read["stdout"]["eof"] is True and len(plan_stdout) == 6042)
        records["plan_stdout_exact"] = identity(plan_stdout)
        for phase, parsed, count, sha in [
            ("execute", execute, 19623, "7ee7d1936f1f669aa824b19e74a9f24c2a73b5147a79c23ceda242f9f2d189ce"),
            ("collect", collect, 26524, "7aad5f606e6f0b8e4e8429c04258dc7783bc86b33534714cb27fc0427a78236c")]:
            raw = read(phase + "_stdout_exact", journal / ("execution_v3/" + phase.upper() + "_STDOUT_EXACT.private.json"), {"bytes": count, "sha256": sha})
            check(phase + "_stdout_parsed_consistency", parse(raw) == {"ok": True, "result": parsed})
        terminals = {"plan": unwrap(plan_bundle["PLAN_STATUS_TERMINAL"])}
        for phase, name in [("execute", "EXECUTE_TERMINAL_STATUS.private.json"), ("collect", "COLLECT_STATUS_TERMINAL.private.json")]:
            terminals[phase] = unwrap(load(phase + "_terminal_raw", journal / "execution_v3" / name))
        for phase, status in terminals.items():
            check(phase + ".authoritative_terminal", status["state"] == "succeeded" and status["exit_code"] == 0 and status["terminal_publication_confirmed"] is True and status["audit_recorded"] is True)
            check(phase + ".no_retry_or_cancel", all(status[key] is False for key in ("automatic_retry", "cancelled", "timed_out")))
            check(phase + ".complete_durable_logs", status["output_complete"] is True and status["output_durable"] is True and all(status["log_synced"].values()) and not any(status["log_truncated"].values()) and not any(status["log_errors"].values()))
            check(phase + ".exact_stdout_count", status["log_bytes"]["stdout"] == {"seen": records[phase + "_stdout_exact"]["bytes"], "stored": records[phase + "_stdout_exact"]["bytes"]})
            check(phase + ".empty_stderr", status["log_bytes"]["stderr"] == {"seen": 0, "stored": 0})
        check("normal_state_sequence", (plan["state"], execute["state"], collect["state"]) == ("PLANNED", "REMOTE_TERMINAL", "COLLECTED"))
        for phase, obj in [("execute", execute), ("collect", collect)]:
            for key in ("request_id", "provider", "digest", "account_identity_sha256", "provision_key", "intent", "router_version"):
                check(phase + ".same_" + key, obj[key] == plan[key])
        intent = plan["intent"]
        contract = protocol["external_input_contract"]
        check("normal_source_and_request", intent["source_sha256"] == records["cloud_source"]["sha256"] and plan["request_id"] == protocol["request_id"] and plan["provider"] == "colab")
        check("normal_input_manifest", intent["private_input_manifest_sha256"] == records["input_manifest"]["sha256"] == contract["manifest_sha256"])
        check("normal_public_metadata_inventory", intent["private_input_files"] == contract["files"] and intent["private_input_total_bytes"] == contract["total_bytes"] == 2119574)
        check("normal_cpu600_protocol", intent["timeout"] == 600 and intent["colab_private_input_protocol"]["schema"] == contract["schema"] and intent["colab_private_input_protocol"]["protocol_sha256"] == contract["protocol_source"]["sha256"])
        check("normal_resource_contract", intent["colab_resource_profile"] == contract["resource_profile"] and intent["colab_resource_contract"]["sha256"] == "5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625")
        check("normal_default_selection_no_rotation", intent["requested_account"] is None and plan["evaluation"]["automatic_account_rotation"] is False)
        check("normal_selected_ready_without_runtime", any(x["account_identity_sha256"] == plan["account_identity_sha256"] and x["ready"] and x["authenticated"] and x["profile_binding_ready"] and x["active_runtime_count"] == 0 for x in plan["evaluation"]["candidates"]))
        inventory = load("receive_inventory", journal / "FULL_ARTIFACT_RECEIVE.private.json")
        actual = {}
        for item in inventory["files"]:
            expected = {k: item[k] for k in ("bytes", "sha256")}
            actual[item["name"]] = expected
            read("received." + item["name"], received / item["name"], expected)
            remote_key = item["name"].removeprefix("logs/").removesuffix(".log") if item["name"].startswith("logs/") else item["name"]
            check("provider_artifact." + item["name"], collect["artifact_manifest"][remote_key] == {"size": expected["bytes"], "sha256": expected["sha256"]})
        check("all_14_artifacts_and_bytes", len(actual) == inventory["files_received"] == 14 and sum(x["bytes"] for x in actual.values()) == inventory["total_bytes"] == 115578)
        check("provider_manifest_exact_and_no_missing", len(collect["artifact_manifest"]) == 14 and collect["artifact_manifest"] == execute["artifact_manifest"] and collect["outputs"]["missing_expected_artifacts"] == [])
        check("normal_outputs_match_received", all(actual[x["name"]] == {k: x[k] for k in ("bytes", "sha256")} for x in collect["outputs"]["files"]) and len(collect["outputs"]["files"]) == 12)
        check("normal_logs_complete", all(x["complete"] is True and actual["logs/" + name + ".log"] == {k: x[k] for k in ("bytes", "sha256")} for name, x in collect["outputs"]["logs"].items()))
        att = load("final_input_attestation", received / "hepta-input-attestation.json")
        res = load("outer_resource_receipt", received / "hepta-process-resources.json")
        cloud = collect["private_input_execution"]
        check("execution_identity_stable", cloud == execute["private_input_execution"])
        for key in ("endpoint", "job_id", "kernel_id", "payload_sha256", "session_id"):
            check("identity." + key, att[key] == res["identity"][key] == cloud[key] == collect["receipts"]["run"][key] == collect["receipts"]["observation"][key])
        check("input_attestation_complete", att["schema"] == "hepta-colab-private-input-attestation-cpu600-v1" and att["all_file_bytes_verified_before_child"] is True and att["all_file_bytes_unchanged_after_child"] is True)
        check("attestation_same_source_inventory", att["files"] == contract["files"] and att["total_bytes"] == contract["total_bytes"] and att["manifest_sha256"] == contract["manifest_sha256"])
        check("attestation_same_router_binding", att["router_binding"] == cloud["private_inputs"]["router_binding"] == {"task_id": protocol["request_id"], "intent_sha256": plan["digest"], "account_identity_sha256": plan["account_identity_sha256"]})
        check("collect_attestation_hashes", collect["input_verification"]["sha256"] == records["final_input_attestation"]["sha256"] and collect["input_verification"]["resource_receipt_sha256"] == records["outer_resource_receipt"]["sha256"] and collect["input_verification"]["state"] == "all_private_bytes_verified_before_and_after_child")
        check("outer_resource_profile_bound", res["profile"] == intent["colab_private_input_protocol"]["process_profile"] and res["code_sha256"] == records["cloud_source"]["sha256"] and res["source_imports_before_limits"] is False)
        check("outer_rlimits_observed", res["actual_rlimits"] == {"AS": [17179869184, 17179869184], "CORE": [0, 0], "CPU": [550, 560], "FSIZE": [4194304, 4194304], "NOFILE": [64, 64]} and len(res["affinity"]) == 1 and res["nice"] == 15 and res["cgroup_enforced"] is False)
        for name in ("run", "observation"):
            obs = collect["receipts"][name]
            check(name + ".terminal_stopped_once", obs["state"] == "succeeded" and obs["cloud_execution_stopped"] is True and obs["submit_attempts"] == 1 and obs["error_code"] is None and obs["local_only_cancel"] is False)
        release = collect["receipts"]["release"]
        check("owned_kernel_runtime_released_once", release["phase"] == "released" and release["owned_kernel"] is True and release["owned_runtime"] is True and all(release[k] == 1 for k in ("kernel_submit_attempts", "runtime_submit_attempts", "release_submit_attempts")))
        check("release_same_owned_identity_and_contract", release["endpoint"] == cloud["endpoint"] and release["kernel_id"] == cloud["kernel_id"] and release["key"] == plan["provision_key"] and release["bound_resource_contract_sha256"] == intent["colab_resource_contract"]["sha256"] and release["actual_spec"]["accelerator"] == "NONE")
        pre = load("preflight_report", result / "PREFLIGHT_REPORT.json")
        bundle = load("bundle_cost", result / "BUNDLE_EXECUTION.private.json")
        prep = load("preparation_status", result / "PREPARATION_STATUS.json")
        lock = load("software_lock", result / "prepared/SOFTWARE_LOCK.json")
        future = load("prepared_future_protocol", result / "prepared/PROTOCOL.json")
        tokens = load("prepared_tokens", result / "prepared/INPUTS.json", protocol["historical_inputs"])
        check("preflight_passed_and_no_errors", pre["status"] == "passed_public_metadata_and_environment_preflight" and pre["errors"] == [])
        check("preflight_one_import_and_prepare", all(pre[k] == 1 for k in ("official_import_attempted", "official_import_completed", "prepare_attempted", "prepare_completed")) and pre["old_control_runs"] == 0)
        check("preflight_frozen_bindings", pre["freeze_sha256"] == records["source_freeze"]["sha256"] and pre["protocol_sha256"] == records["frozen_protocol"]["sha256"])
        check("all_30_source_before_after_exact", pre["source_before"] == pre["source_after"] == freeze["files"] and pre["source_unchanged"] is True)
        check("bundle_31_source_before_after_exact", bundle["source_before"] == bundle["source_after"] == dict(freeze["files"], **{"SOURCE_FREEZE.json": records["source_freeze"]}) and bundle["source_unchanged"] is True)
        check("official_source_before_after_equal", pre["official_before"] == pre["official_after"])
        check("official_source_lock", lock["official_class_source_sha256"] == {v["resolved_class"]: v["sha256"] for v in pre["official_before"].values()})
        check("actual_runtime_lock", all(lock[k] == pre["runtime"][k] for k in ("python", "packages", "machine")))
        check("threads_and_affinity_one", pre["runtime"]["cpu_affinity_count"] == 1 and pre["torch_threads"] == {"interop": 1, "intraop": 1})
        counts = {"config_init_entries": 0, "direct_decode_entries": 8, "direct_encode_entries": 40, "model_forward_attempts": 0, "model_init_attempts": 0, "network_attempts": 0, "pretrained_load_attempts": 0, "profile_change_attempts": 0, "subprocess_attempts": 0, "tokenizer_init_entries": 1, "weight_open_attempts": 0}
        check("exact_guard_counts_1_40_8_zero_model", pre["observed_guard_counts"] == counts)
        check("no_api_methods_called", pre["api"]["method_calls_performed"] == 0)
        check("original_future_protocol_not_executed", future["status"] == "prepared_not_executed" and future["max_complete_model_forward_attempts"] == 112 and future["max_processed_token_positions"] == 900)
        check("prepared_protocol_lock_and_tokens", future["software_lock_sha256"] == records["software_lock"]["sha256"] and future["inputs_sha256"] == records["prepared_tokens"]["sha256"] and prep["protocol_sha256"] == records["prepared_future_protocol"]["sha256"])
        check("same_token_generation", pre["new_inputs_match_historical_bytes"] is True and tokens["N"] == prep["N"] == 12 and tokens["edited_token_ids"] == prep["edited_token_ids"] == [0, 2502, 4797] and tokens["eos_id"] == 0 and prep["target_lengths_including_eos"] == [3, 3, 3, 3])
        check("original_source_assets_and_fast_tokenizer", prep["source_and_assets_unchanged"] is True and prep["source_sha256"] == protocol["source_manifest_sha256"] and prep["assets_sha256"] == protocol["assets_manifest_sha256"] and prep["tokenizer_fast_instance_verified"] is True and prep["checkpoint_weights_opened"] is False and prep["model_forwards"] == 0)
        check("inner_preflight_not_science", bundle["status"] == "completed_public_metadata_preflight" and bundle["preflight_completed"] is True and bundle["science_completed"] is False and bundle["errors"] == [] and bundle["scientific_retry_performed"] is False)
        check("one_known_child_terminal", bundle["process_start_attempted"] == bundle["process_started"] == 1 and bundle["child_exit_code"] == 0 and bundle["child_terminal_received"] is True and bundle["terminal_unknown"] is False and bundle["complete_child_cost_available"] is True)
        check("bundle_frozen_protocol_and_archive", bundle["source_freeze_sha256"] == records["source_freeze"]["sha256"] and bundle["protocol_sha256"] == records["frozen_protocol"]["sha256"] and bundle["source_archive"] == records["code_archive"])
        check("external_bytes_unchanged_inside_and_outside", bundle["external_inputs_unchanged"] is True and bundle["external_input_before"] == bundle["external_input_after"] and bundle["external_input_before"]["files"] == contract["files"])
        before_derived = dict(att, all_file_bytes_unchanged_after_child=None)
        derived_bytes = json.dumps(before_derived, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        check("attestation_documented_null_to_true_transition", identity(derived_bytes) == bundle["external_input_before"]["attestation"])
        check("old_fetch_still_unknown", bundle["old_fetch_status"] == pre["scope"]["old_fetch_status"] == protocol["old_fetch_status"] == "unknown_not_modified")
        usage = bundle["observed_wait4_usage"]
        check("wait4_cpu_and_rss_consistent", abs(bundle["whole_child_tree_cpu_seconds"] - usage["cpu_user_seconds"] - usage["cpu_system_seconds"]) < 1e-12 and bundle["waited_process_peak_rss_kib"] == usage["peak_rss_kib"])
        check("successful_provider_compute", execute["outcome"]["compute_succeeded"] is True and collect["outcome"]["provider_terminal_state"] == "succeeded")
        controls = load("transport_controls", prepared_root / "qualification_v3/CONTROLS.json", {"bytes": 3850, "sha256": "8cb6129d693f3c266d80e0761356091042b1a4d5abd3c34391e908b1b97d7e00"})
        qcost = load("transport_qualification_cost", prepared_root / "qualification_v3/OPERATOR_COST.json")
        check("transport_qualification_frozen_cost", records["transport_qualification_cost"]["sha256"] == "971abe5612285e3cf39259961cd72737329f44da19f026d565e0f4c050d1b408")
        check("transport_qualification_8_groups_46_checks", controls["status"] == "passed" and controls["groups_attempted"] == controls["groups_completed"] == 8 and controls["checks_attempted"] == controls["checks_completed"] == 46 and all(x["status"] == "passed" for x in controls["cases"]))
        check("transport_qualification_no_old_suite_or_model", all(controls[k] == 0 for k in ("old_suites_repeated", "new_forwards", "new_model_instances", "new_tokenizer_calls", "cloud_calls")))
        check("transport_qualification_terminal_and_source", qcost["child_exit_code"] == 0 and qcost["child_terminal_received"] is True and qcost["source_before"] == qcost["source_after"] and qcost["protocol_unchanged"] is True and qcost["errors"] == [])
        report["evidence_scope"] = {"source_files": 30, "bundle_source_files_including_freeze": 31, "artifacts": 14, "artifact_bytes": 115578, "atomic_read_snapshot": False, "snapshot_scope": "independent files with exact expected hashes", "attestation_before_identity_check": "derived canonical null-before-exit form compared with retained inner hash; not a recovered original before artifact", "vendor_cost": None, "vendor_cost_reason": "not returned by the normal receipts"}
        report["outcome"] = {"preflight": pre["status"], "model_science_completed": False, "provider": "colab", "collected": True, "cloud_execution_stopped": True, "released_owned_kernel_and_runtime": True, "old_fetch": "unknown_not_modified"}
        report["actual_runtime"] = pre["runtime"]
        report["actual_guard_counts"] = counts
        report["known_child_cost"] = {k: bundle[k] for k in ("whole_child_tree_wall_seconds", "whole_child_tree_cpu_seconds", "waited_process_peak_rss_kib", "observed_wait4_usage", "operator_self_cpu_seconds_before_output_write", "operator_wall_seconds_before_output_write", "cost_scope")}
        for label, (path, expected) in snapshots.items():
            io["post_reads_attempted"] += 1
            with path.open("rb") as handle:
                raw = handle.read(8 * 1024 * 1024 + 1)
            io["post_reads_completed"] += 1
            io["post_bytes_read"] += len(raw)
            check("local_prepost." + label, identity(raw) == expected)
        report["status"] = "passed_completed_preflight_binding_audit"
    except BaseException as error:
        report["status"] = "failed"
        report["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        report["checks_attempted"] = len(checks)
        report["checks_completed"] = sum(x["passed"] for x in checks)
        report["audit_self_cost_before_output"] = {"wall_seconds": time.monotonic() - wall, "cpu_seconds": time.process_time() - cpu, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "scope": "postrun metadata-only audit, excluding final output serialization"}
        raw = (json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
        (output / "POSTRUN_AUDIT.public.json").write_bytes(raw)
        print(json.dumps({"status": report["status"], "checks_attempted": len(checks), "checks_completed": report["checks_completed"], "result": identity(raw), "io": io, "audit_self_cost_before_output": report["audit_self_cost_before_output"]}, sort_keys=True))


if __name__ == "__main__":
    main(*sys.argv[1:])
