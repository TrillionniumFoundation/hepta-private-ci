#!/usr/bin/env python3
"""Saved-byte/record inventory only. Never imports the adapter, runner or fixtures."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, resource, signal, stat, time, zipfile

START = time.monotonic()
CPU_START = time.process_time()
BASE = Path("/dev/shm/bd719729_wsp/symmetry_readback_actual_saved_review_v1")
ARCHIVE = BASE / "Symmetry_Readback_Fixed16_Actual_Complete_v1.zip"
FREEZE_SHA = "d75e5ea744bbb13ec26df19456614b2d823e12c7106a2707cc845a0172f6e799"
CHECKS = 0
READ_BYTES = 0

def require(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise AssertionError(label)

def descriptor(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def exact(data, expected, label):
    require(descriptor(data) == {k: expected[k] for k in ("bytes", "sha256")}, label)

def create_json(name, value):
    data = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    fd = os.open(BASE / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(data):
            count = os.write(fd, data[offset:])
            require(count > 0, "output_write_progress")
            offset += count
        os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(BASE, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    require((BASE / name).read_bytes() == data, "output_readback_" + name)
    return descriptor(data)

def main():
    global READ_BYTES
    expected = json.loads((BASE / "SAVED_AUDIT_INPUTS.json").read_bytes())
    raw = ARCHIVE.read_bytes()
    READ_BYTES += len(raw)
    exact(raw, expected["original_archive"], "original_zip_identity")
    require(len(raw) <= 2 * 1024 * 1024, "zip_bound")
    with zipfile.ZipFile(ARCHIVE) as archive:
        infos = archive.infolist()
        require(len(infos) == 48 and len({x.filename for x in infos}) == 48, "zip_unique_48")
        require(sum(x.file_size for x in infos) == 346289, "zip_uncompressed_bytes")
        require(archive.testzip() is None, "zip_crc_all")
        data = {}
        for info in infos:
            p = PurePosixPath(info.filename)
            require(not p.is_absolute() and ".." not in p.parts and not info.is_dir(), "member_path")
            require(stat.S_ISREG(info.external_attr >> 16), "member_regular")
            require((info.external_attr >> 16) & 0o777 == 0o600, "member_mode")
            value = archive.read(info)
            READ_BYTES += len(value)
            require(len(value) == info.file_size, "member_size")
            data[info.filename] = value
    index = json.loads(data["ORIGINAL_MEMBER_INDEX.json"])
    members = index["members"]
    require(len(members) == 47, "original_index_47")
    require({m["path"] for m in members} == set(data) - {"ORIGINAL_MEMBER_INDEX.json"}, "index_exact_set")
    for item in members:
        exact(data[item["path"]], item, "index_" + item["path"])
    def s(path):
        return data["source_package/" + path]
    def sj(path):
        return json.loads(s(path))
    def cj(path):
        return json.loads(data["root_control/" + path])
    originals = expected["source_files"]
    require(len(originals) == 22, "original_source_22")
    for item in originals:
        exact(s(item["path"]), item, "pre_execution_source_" + item["path"])
    source_names = [n for n in data if n.startswith("source_package/") and not n.startswith("source_package/actual_once/")]
    require(len(source_names) == 22 and sum(len(data[n]) for n in source_names) == 257000, "source_inventory")
    freeze = sj("SOURCE_FREEZE.json")
    require(descriptor(s("SOURCE_FREEZE.json"))["sha256"] == FREEZE_SHA, "freeze_sha")
    require(len(freeze["files"]) == 19, "frozen_source_19")
    for item in freeze["files"]:
        exact(s(item["path"]), item, "freeze_" + item["path"])
    manifest = sj("MANIFEST.json")
    require(len(manifest["files"]) == manifest["file_count_excluding_manifest"] == 21, "manifest21")
    require({m["path"] for m in manifest["files"]} == {m["path"] for m in originals} - {"MANIFEST.json"}, "manifest_set")
    for item in manifest["files"]:
        exact(s(item["path"]), item, "manifest_" + item["path"])
    require(manifest["source_freeze_sha256"] == FREEZE_SHA, "manifest_freeze")

    admission = cj("ROOT_ADMISSION.json")
    binding = cj("RUNTIME_BINDING.json")
    intent = sj("actual_once/INTENT.json")
    dispatch = cj("DISPATCH_INTENT.json")
    external = cj("EXTERNAL_RECEIPT.json")
    result = sj("actual_once/RESULT.json")
    terminal = sj("actual_once/TERMINAL.json")
    stdout = json.loads(data["root_control/STDOUT.txt"])
    exact(data["root_control/RUNTIME_BINDING.json"], admission["runtime_binding"], "admission_runtime_binding")
    require(admission["source_freeze_sha256"] == intent["source_freeze_sha256"] == result["source_freeze_sha256"] == FREEZE_SHA, "all_freeze_links")
    require(intent["root_admission_sha256"] == descriptor(data["root_control/ROOT_ADMISSION.json"])["sha256"], "admission_identity")
    require(intent["runtime_binding_sha256"] == descriptor(data["root_control/RUNTIME_BINDING.json"])["sha256"], "intent_binding_identity")
    require(admission["offline_mock_regression_admitted"] is True and admission["external_wall_s"] == 10, "root_fixed_mock_admission")
    for key in ("cloud_execution_admitted", "installed_release_mutation_admitted", "private_science_admitted", "provider_or_sdk_execution_admitted"):
        require(admission[key] is False, "not_admitted_" + key)
    require(len(binding["runtime_key_files"]) == 44, "runtime_44")
    require(len({x["path"] for x in binding["runtime_key_files"]}) == 44, "runtime_unique")
    require(sum(x["bytes"] for x in binding["runtime_key_files"]) == 23522887, "runtime_bytes")
    require(binding["full_os_closure_claimed"] is False and binding["version_info"] == [3, 12, 16], "runtime_scope")
    for key in binding["runtime_key_files"]:
        require(type(key["bytes"]) is int and 0 < key["bytes"] <= 67108864, "runtime_descriptor_size")
        require(type(key["sha256"]) is str and len(key["sha256"]) == 64 and all(c in "0123456789abcdef" for c in key["sha256"]), "runtime_digest_shape")
    require(binding["python_real_path"].endswith("/python3.12"), "resolved_interpreter")
    require(binding["python_real_path"] in {x["path"] for x in binding["runtime_key_files"]}, "interpreter_bound")
    require(dispatch["attempt"] == 1 and dispatch["retry_allowed"] is False and dispatch["timeout_s"] == 10, "one_dispatch")
    require(dispatch["argv"] == [binding["python_executable"], "-I", "-B",
        "/dev/shm/bd719729_wsp/symmetry_readback_observability_patch_v1/tests/run_once.py",
        "--root", "/dev/shm/bd719729_wsp/symmetry_readback_observability_patch_v1",
        "--source-freeze-sha256", FREEZE_SHA,
        "--root-admission", "/dev/shm/bd719729_wsp/r33_observability_root_control/ROOT_ADMISSION.json"], "original_exact_argv")
    require(external["exit_code"] == 0 and external["status"] == "PROCESS_EXITED" and external["timeout_s"] == 10, "external_exit0")
    require(0 < external["elapsed_wall_s"] < 10, "external_wall")
    for field, name in (("stdout", "STDOUT.txt"), ("stderr", "STDERR.txt")):
        exact(data["root_control/" + name], external[field], "external_" + field)
    require(data["root_control/STDERR.txt"] == b"", "stderr_empty")
    require(result["status"] == stdout["status"] == "COMPLETED_OFFLINE_MOCK_REGRESSION", "completed")
    require(terminal["local_status"] == "completed" and terminal["external_exit_still_required"] is True, "terminal_joint")
    require(terminal["origins_differ_not_additive"] is True and terminal["external_observation"] is None, "timing_scope")
    require(0 < terminal["cpu_since_process_start_s"] < 5 and 0 < terminal["wall_since_first_module_monotonic_prefix_s"] < 8, "producer_resource_prefix")
    require(intent["limits"] == {"address_space_bytes":268435456,"cpu_affinity_count":1,"cpu_soft_hard_s":[5,6],"direct_exit_wall_s":9,"output_files":64,"output_tree_bytes":1048576,"required_external_wall_s":10,"work_success_wall_s":8}, "original_limits")
    require(result["source_runtime_before_after_equal"] is True, "producer_before_after_assertion")
    for field in ("cloud_tasks", "installed_release_writes", "private_science_input_bytes", "real_network_calls", "real_sdk_imports", "science_calls", "sql_writes"):
        require(type(result[field]) is int and result[field] == 0, "producer_zero_" + field)
    require(result["original_job_state_changed"] is False, "original_job_unchanged_assertion")

    fixtures = sj("tests/FIXED_CASES.json")["expected_cases"]
    records_raw = s("actual_once/CASE_RECORDS.jsonl")
    require(records_raw.endswith(b"\n"), "records_final_lf")
    lines = records_raw.splitlines()
    require(len(lines) == 32 and max(map(len, lines)) <= 16384, "records_bound")
    records = [json.loads(line) for line in lines]
    require(len(fixtures) == 16, "fixed16")
    actual_names = [n for n in data if n.startswith("source_package/actual_once/")]
    require(len(actual_names) == 19 and sum(len(data[n]) for n in actual_names) == 67120, "actual_inventory")
    require(stdout["output_inventory"] == {"files":19,"bytes":67120,"directories":49}, "producer_inventory_agrees_files")
    forbidden = b"FIXTURE_ONLY_SECRET_96d40a5e_NOT_A_CREDENTIAL"
    require(forbidden not in records_raw, "no_fixture_secret_in_records")
    authority_false = ("release_authorized", "resume_authorized", "retry_authorized", "scientific_dispatch_authorized")
    retained_count = 0
    retained_event_count = 0
    summaries = []
    for i, fixed in enumerate(fixtures):
        enter, returned = records[2*i:2*i+2]
        case = fixed["id"]
        require(enter["case_id"] == returned["case_id"] == case, "fixed_case_order_" + case)
        require(enter["kind"] == "CASE_ENTER" and returned["kind"] == "CASE_RETURN", "record_pair_" + case)
        require(enter["expected_result"] == returned["expected_result"] == fixed["result"], "expected_result_" + case)
        require(enter["synthetic_input_bytes"] == fixed["bytes"], "input_size_" + case)
        require(returned["passed"] is True and returned["mock_put_returns_per_variant"] == fixed["puts"], "case_pass_" + case)
        for field in ("wire_request_sequence_equal", "phase_sequence_equal", "input_verification_checks_equal"):
            require(returned[field] is True, "saved_assertion_" + field + "_" + case)
        require(returned["original_exception_class"] == fixed.get("error") and returned["original_exception_errno"] == fixed.get("errno"), "typed_original_error_" + case)
        if fixed.get("error") in ("OSError","PermissionError","HostileOSError"):
            require(returned["original_exception_object_preserved"] is True, "injected_object_preserved_" + case)
        else:
            require(returned["original_exception_object_preserved"] is None, "non_injected_object_scope_" + case)
        require(returned["partial_mock_write_bytes"] == (7 if i in (2,13,14) else 0), "partial_write_" + case)
        for field in ("real_network_calls","real_sdk_imports","science_calls"):
            require(returned[field] == 0, "saved_zero_" + field + "_" + case)
        summary = returned["public_summary"]
        require(summary["input_archive_bytes"] == fixed["bytes"] and summary["input_archive_sha256"] == enter["synthetic_input_sha256"], "input_identity_" + case)
        require(summary["put_calls_returned"] == fixed["puts"], "put_summary_" + case)
        require(summary["first_error_phase"] == fixed["phase"], "phase_" + case)
        require(summary["http_statuses_observed"] == ([] if fixed["http"] is None else [fixed["http"]]), "http_" + case)
        require(summary["readback_callback_returned"] is (fixed["result"] == "RETURN"), "callback_" + case)
        require(summary["events_truncated"] is False and summary["remote_effect_outcome"] == "unknown" and summary["terminal_transition"] is False, "unknown_scope_" + case)
        require(all(summary[key] is False for key in authority_false), "no_authority_" + case)
        if fixed["result"] == "RAISE":
            require(summary["original_error"]["reason"] == fixed["reason"], "reason_" + case)
        else:
            require(summary["original_error"] is None, "no_error_" + case)
        require(summary["private_observation"]["retained"] is fixed["retained"], "retained_" + case)
        path = "source_package/actual_once/" + case + "/patched/00000000-0000-4000-8000-000000000001.private-readback-observation-v1.json"
        if fixed["retained"]:
            retained_count += 1
            require(path in data, "observation_exists_" + case)
            obs_raw = data[path]
            exact(obs_raw, returned["private_observation"], "private_descriptor_" + case)
            exact(obs_raw, summary["private_observation"], "public_descriptor_" + case)
            require(len(obs_raw) <= 32768 and forbidden not in obs_raw, "private_size_and_redaction_" + case)
            obs = json.loads(obs_raw)
            require(obs["archive"] == {"bytes":fixed["bytes"],"sha256":enter["synthetic_input_sha256"]}, "observation_archive_" + case)
            require(obs["first_error_phase"] == fixed["phase"] and obs["put_calls_returned"] == fixed["puts"], "observation_phase_" + case)
            require(obs["remote_request_path"] == "/content/hepta_jobs/00000000-0000-4000-8000-000000000001.private-inputs-v1/inputs.zip", "bounded_request_path_" + case)
            require(obs["chunk_bytes"] == 262144 and obs["method"] == "GET", "original_get_scope_" + case)
            for flag in authority_false + ("headers_retained","query_or_credentials_retained","response_body_retained","exception_text_retained","original_job_terminal_inferred","events_truncated"):
                require(obs[flag] is False, "private_flag_" + flag + "_" + case)
            require(obs["remote_effect_outcome"] == "unknown", "private_unknown_" + case)
            events = obs["events"]
            retained_event_count += len(events)
            require(0 < len(events) <= 48 and [e["sequence"] for e in events] == list(range(1,len(events)+1)), "event_sequence_" + case)
            times = [obs["started_monotonic_ns"]] + [e["monotonic_ns"] for e in events] + [obs["finished_monotonic_ns"]]
            require(all(type(t) is int for t in times) and times == sorted(times), "event_time_order_" + case)
            http = sorted({e["http_status"] for e in events if "http_status" in e})
            require(http == summary["http_statuses_observed"], "event_http_" + case)
            raised = [e["phase"] for e in events if e["transition"] == "RAISE"]
            require((raised[0] if raised else None) == fixed["phase"], "event_first_error_" + case)
            require(summary["observation_error"] is None, "observer_no_failure_" + case)
        else:
            require(returned["private_observation"] is None, "no_new_observation_" + case)
            require(summary["observation_error"]["reason"] == fixed["observation_error"], "observer_failure_" + case)
            if case.startswith("14_"):
                require(path not in data, "sink_failure_no_file")
            else:
                require(data[path] == b"PREEXISTING_OBSERVATION_MUST_NOT_CHANGE\n", "existing_sentinel_unchanged")
        summaries.append({"case_id":case,"expected_adapter_outcome":fixed["result"],
            "saved_case_checks_passed":True,"put_returns_per_variant":fixed["puts"],
            "first_error_phase":fixed["phase"],"http_status":fixed["http"],
            "error_class":fixed.get("error"),"errno":fixed.get("errno"),
            "observation_retained":fixed["retained"],"observer_error":fixed.get("observation_error")})
    counts = {"cases_started":16,"cases_completed":16,"adapter_upload_attempts":32,
        "adapter_upload_calls_checked":32,"mock_put_returns":2*sum(x["puts"] for x in fixtures),
        "private_observations_retained":retained_count,"records_completed":len(records)}
    require(counts == result["counts"] == stdout["counts"], "all_counts_agree")
    require(retained_count == 14, "fourteen_observations")
    require(len({r["synthetic_input_sha256"] for r in records if r["kind"]=="CASE_ENTER" and r["synthetic_input_bytes"]==800507}) == 1, "same_large_input_digest")
    report = {"schema":"hepta.symmetry-readback.saved-actual-audit.v1","review_pass":True,
        "scope":"saved byte identity, fixed record/observation consistency and authoritative external completion",
        "execution_environment":"local Codex executor; not GitHub CI and not HeptaRuntime",
        "original_archive":descriptor(raw),"original_members_verified":47,"zip_members":48,
        "source_files_verified_against_pre_execution_git_custody":22,"frozen_source_members":19,
        "original_source_tree":expected["source_tree"],"source_freeze_sha256":FREEZE_SHA,
        "runtime_descriptor_files":44,"runtime_descriptor_total_bytes":23522887,
        "runtime_hash_before_after":"producer-asserted by frozen original runner; saved audit did not rehash runtime or reconstruct historical state",
        "python_version_recorded":binding["version_info"],"original_actual_files":19,
        "original_actual_bytes":67120,"root_control_files":6,"root_control_bytes":12484,
        "counts":counts,"ordinary_adapter_returns":4,"expected_adapter_raises":28,
        "retained_event_records":retained_event_count,"case_summaries":summaries,
        "timing":{"outer_elapsed_wall_s":external["elapsed_wall_s"],
          "worker_cpu_since_process_start_s":terminal["cpu_since_process_start_s"],
          "worker_wall_since_first_module_monotonic_prefix_s":terminal["wall_since_first_module_monotonic_prefix_s"],
          "different_origins_not_additive":True,"worker_terminal_write_excluded_from_worker_prefix":True},
        "external_exit_code":0,"source_fixture_replays":0,"source_target_imports":0,
        "original_job_recovered":False,"original_cloud_root_cause":"NOT_DETERMINED",
        "installed_release_qualified":False,"github_ci_executed":False,"full_os_closure_claimed":False,
        "limitations":["Raw mock wire traces were not separately persisted. Equality flags are original fixture assertions, not independently replayed wire evidence.",
          "Input synthetic payload digests were cross-checked between saved records and observations; payloads were not regenerated.",
          "The ZIP retains every regular original file, not empty-directory metadata. Forty-nine actual directories is the original runner's saved inventory.",
          "Expected mock errors are successful fixed-case outcomes. They neither identify the real cloud OSError cause nor authorize release/resume/retry."],
        "identities":{"result":descriptor(s("actual_once/RESULT.json")),"terminal":descriptor(s("actual_once/TERMINAL.json")),
          "records":descriptor(records_raw),"root_admission":descriptor(data["root_control/ROOT_ADMISSION.json"]),
          "runtime_binding":descriptor(data["root_control/RUNTIME_BINDING.json"]),
          "external_receipt":descriptor(data["root_control/EXTERNAL_RECEIPT.json"])},
        "audit_checks_before_output":CHECKS,"saved_bytes_read_excluding_crc_internal_pass":READ_BYTES,
        "saved_audit_wall_prefix_s":time.monotonic()-START,"saved_audit_cpu_interval_prefix_s":time.process_time()-CPU_START}
    out = create_json("SAVED_ACTUAL_REVIEW.json", report)
    print(json.dumps({"status":"SAVED_AUDIT_COMPLETED","review":out,"checks":CHECKS,
        "fixture_replays":0,"source_target_imports":0,"records":len(records),"cases":len(fixtures)}))

if __name__ == "__main__":
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(10)
    resource.setrlimit(resource.RLIMIT_CPU, (5,6))
    resource.setrlimit(resource.RLIMIT_AS, (268435456,268435456))
    main()
