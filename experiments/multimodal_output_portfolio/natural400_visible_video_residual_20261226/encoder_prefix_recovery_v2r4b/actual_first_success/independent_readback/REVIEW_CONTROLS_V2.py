"""Read only already downloaded public controls; no candidate imports or model calls."""
from pathlib import Path
from hashlib import sha256
import json
import traceback

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "originals"
SOURCE = ROOT.parent / "repo_audit_encoder_recovery_v2r4b/source"
JOB = "1a2b4e3cb43-d253-36c8a"
COMMIT = "201f25288362cef2a6ec49e26c77b6c68ea84289"
MF = "b4891e5ab4fb5e17437c80b4da0097908f69a894b4511614999b72b08fcbd3f1"
INPUT = "3cb32d95dc1cfbf26ff5300b2b4a333932d12dbba9ede08a95aad55314733659"
checks = []
error = None
derived = {}

def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def load(name):
    return json.loads((DATA / name).read_bytes())

def need(value, name):
    checks.append({"name": name, "passed": bool(value)})
    if not value:
        raise ValueError(name)

try:
    paths = json.loads((ROOT.parent / "repo_audit_generation_v2r4b_binding_v1/ACTUAL_CONTROL_PATHS.json").read_bytes())
    manifest = load("FULL_PREFIX_MANIFEST.json")
    need(manifest["primary_error"] is None and not manifest["finalization_errors"]
         and not manifest["inventory_errors"], "No original preservation errors")
    pins = {}
    for name in paths:
        raw = (DATA / name).read_bytes()
        pins[name] = identity(raw)
        if name in manifest["members"]:
            need(pins[name] == manifest["members"][name], "Actual control bytes " + name)
    need(len(pins) == 26, "Complete frozen set of 26 actual controls")
    (ROOT / "CONTROL_IDENTITIES.json").write_text(json.dumps(pins, indent=2, sort_keys=True) + "\n")
    status = json.loads((ROOT / "STATUS.original.json").read_bytes())
    logs = json.loads((ROOT / "LOGS.original.json").read_bytes())
    need(status["job_id"] == logs["job_id"] == JOB and status["state"] == "succeeded"
         and status["exit_code"] == 0 and status["timed_out"] is False
         and status["cancelled"] is False and status["automatic_retry"] is False
         and status["output_complete"] is True and status["output_durable"] is True
         and status["terminal_publication_confirmed"] is True, "Actual complete durable normal success")
    for label, expected in (("stdout", 636), ("stderr", 2397)):
        row = logs[label]
        raw = bytes.fromhex(row["bytes_hex"])
        need(row["offset"] == 0 and row["eof"] is True and row["next_offset"] == row["size"] == expected
             and len(raw) == expected and raw == (ROOT / (label + ".original.bin")).read_bytes()
             and raw.decode("utf-8") == row["text"]
             and status["log_bytes"][label] == {"seen": expected, "stored": expected}
             and status["log_synced"][label] is True and status["log_truncated"][label] is False
             and status["log_errors"][label] is None, "Complete exact normal " + label)
    launch = ROOT / "launch/originals"
    req = json.loads((launch / "OPERATOR_REQUEST.original.json").read_bytes())
    start = json.loads((launch / "OPERATOR_START.original.json").read_bytes())
    normal_job = start["job"]
    need(normal_job["id"] == JOB and start["reused"] is False and start["local_record_pending"] is False
         and normal_job["launch_state"] == "launched" and normal_job["launch_error"] is None
         and start["launch"]["ok"] is True, "Original first launch, not a reused attempt")
    for field in ("host", "cwd", "executable", "args", "idempotency_key"):
        need(normal_job[field] == req[field], "Exact original request/START " + field)
    need(req["host"] == "desktop" and req["timeout_seconds"] == 1470
         and req["memory_max_bytes"] == 8 * 1024**3 and req["cpu_quota_percent"] == 100
         and req["nice"] == 15 and req["args"][:2] == ["-I", "-B"]
         and req["args"][req["args"].index("--commit") + 1] == COMMIT
         and req["args"][req["args"].index("--source-manifest") + 1] == MF
         and req["args"][req["args"].index("--inputs-sha256") + 1] == INPUT,
         "Frozen single-run resources and original source/input arguments")
    for outer, inner in (("ROOT_ACTUAL_PUBLICATION.json", "ROOT_ACTUAL_PUBLICATION.original.json"),
                         ("INPUT_BINDING.root.json", "INPUT_BINDING.original.json")):
        need((launch / outer).read_bytes() == (DATA / inner).read_bytes(), "Launch and consumed original " + outer)
    pub = load("ROOT_ACTUAL_PUBLICATION.original.json")
    result = load("RESULT.json")
    receipt = load("RECEIPT.json")
    process = load("PROCESS.json")
    need(pub["execution_authorized"] is True and pub["all_source_bytes_verified"] is True
         and pub["actual_source_commit"] == COMMIT and pub["source_manifest_sha256"] == MF
         and pub["input_binding_sha256"] == INPUT, "Actual root source/operation authorization")
    need(result["status"] == receipt["status"] == process["status"] == "PASSED"
         and process["error"] is None and process["pending"] is None and not process["finalization_errors"]
         and receipt["primary_error"] is None and not receipt["finalization_errors"]
         and receipt["normal_job_before"] == receipt["normal_job_after"] == result["normal_job"] == JOB,
         "Separate science, finalization, receipt and normal successful statuses")
    for value in (result, receipt):
        need(value["actual_source_commit"] == COMMIT and value["source_manifest_sha256"] == MF
             and value["input_binding_sha256"] == INPUT and value["target_reads"] == 0,
             "Actual source/input identity and no target access")
    archive = receipt["original_archive"]
    info = json.loads((ROOT / "ARCHIVE_FILE_INFO.original.json").read_bytes())
    need(archive["preservation_passed"] is True and archive["all_member_SHA_CRC_EOF"] is True
         and not archive["errors"] and archive["members"] == 297 == len(manifest["members"]) + 1
         and archive["private_target_payloads_in_archive"] is False
         and info["path"] == archive["path"]
         and {"bytes": info["size"], "sha256": info["sha256"]} == archive["record"],
         "Current independent whole-ZIP SHA matches original all-member readback receipt")
    stdout = json.loads((ROOT / "stdout.original.bin").read_bytes())
    need(stdout["original_archive"] == archive and stdout["status"] == "PASSED"
         and stdout["normal_job"] == JOB and stdout["new_foundation_forwards"] == 34
         and stdout["combined_foundation_forwards"] == 64 and stdout["target_reads"] == 0,
         "Normal stdout and complete scientific receipt agree")
    source_raw = (DATA / "source/SOURCE_MANIFEST.json").read_bytes()
    source_mf = json.loads(source_raw)
    need(sha256(source_raw).hexdigest() == MF and source_raw == (SOURCE / "SOURCE_MANIFEST.json").read_bytes(),
         "Exact published complete source manifest")
    source_expected = {row["path"]: {k: row[k] for k in ("bytes", "sha256")} for row in source_mf["members"]}
    source_expected["SOURCE_MANIFEST.json"] = identity(source_raw)
    after = load("SOURCE_AFTER.json")
    need(after["same"] is True and after["files"] == source_expected and len(source_expected) == 52,
         "Actual source after equals all 52 published source byte identities")
    for name, wanted in source_expected.items():
        need(identity((SOURCE / name).read_bytes()) == wanted == manifest["members"]["source/" + name],
             "Published/local/original-archive source " + name)
    input_after = load("INPUT_AFTER.json")
    need(input_after["same"] is True and input_after["files"] == {
        "inputs": pins["INPUT_BINDING.original.json"], "publication": pins["ROOT_ACTUAL_PUBLICATION.original.json"]},
        "Original authorization/input unchanged after all numerical work")
    index = load("OUTPUT_INDEX.json")
    need(index["process"] == pins["PROCESS.json"] and index["members"] == process["files"]
         and not index["finalization_errors"], "Original output index and process member list")
    for row in index["members"]:
        need({k: row[k] for k in ("bytes", "sha256")} == manifest["members"][row["name"]],
             "Complete prefix binds registered output " + row["name"])
    encoded = load("ENCODER_RETURN.original.json")
    need(encoded == result["result"], "Full actual encoded return equals successful result")
    full = encoded["full_return"]
    expect = {"processor": 34, "model_forward": 34, "pooling": 35}
    need(full["new_actual_stage_counts"] == expect and full["combined_actual_stage_counts"] == {k: 64 for k in expect}
         and full["old_actual_stage_counts"] == {"processor": 30, "model_forward": 30, "pooling": 29}
         and full["old_pairs_copied_exactly"] == 29 and full["new_pooling_from_one_saved_forward"] == 1
         and full["old_failure_relabelled"] is False and full["original_status"] == "FAILED"
         and full["model_parameters_trained"] is False, "Exact old/new scientific operation accounting")
    calls = full["suffix"]["new_calls"]
    need(calls["local_requested_calls"] == 103 and calls["logical_last_id"] == 192
         and calls["attempted_without_return"] == calls["requested_not_attempted_calls"] == 0
         and calls["open_call"] is None and not calls["logging_errors"]
         and calls["old_completed_calls_added_to_local_counters"] is False,
         "Actual 103-call ledger with no unmatched or fabricated operation")
    need(calls["counts"] == {role: {k: n for k in ("attempted", "returned", "recorded", "durable")}
                             for role, n in expect.items()}, "Returned/recorded/durable role counts converge")
    need(set(calls["completed_returns"]) == {str(n) for n in range(90, 193)}, "Exact 103 logical IDs")
    roles = ("processor", "model_forward", "pooling")
    for n in range(90, 193):
        row = calls["completed_returns"][str(n)]
        need(row["logical_id"] == n and row["local_id"] == n - 89
             and row["role"] == roles[(n - 1) % 3] and row["recorded"] is True and row["durable"] is True
             and row["capture"] == "encoder_return_%06d_%s" % (n, roles[(n - 1) % 3]),
             "Actual logical request/return role " + str(n))
    prefix = load("ENCODER_ACTUAL_PREFIX.json")
    # finish_suffix snapshots its numerical ledger before final_actual_asset_hash;
    # the finally prefix is later and correctly adds that one measured phase.
    late_calls = prefix["actual_new_calls"]
    need({k: v for k, v in late_calls.items() if k != "timing"}
         == {k: v for k, v in calls.items() if k != "timing"}
         and set(late_calls["timing"]) == set(calls["timing"]) | {"final_actual_asset_hash"}
         and all(late_calls["timing"][k] == v for k, v in calls["timing"].items())
         and late_calls["timing"]["final_actual_asset_hash"]["attempted"]
             == late_calls["timing"]["final_actual_asset_hash"]["returned"] == 1
         and late_calls["timing"]["final_actual_asset_hash"]["failed"] == 0,
         "Exact original pre/post asset-hash ledger timepoints")
    need(prefix["actual_new_hooks"] == {"language": 34, "vision": 17, "audio": 9}
         and prefix["old_hook_gap_not_filled"] is True and prefix["target_reads"] == 0,
         "Independent final actual-call prefix")
    tower = full["tower_evidence"]
    need(tower["old_thirtieth_hook_delta"] is None and tower["whole_dataset_hook_counts_fully_observed"] is False
         and tower["new_actual_hook_counts"] == prefix["actual_new_hooks"], "Old hook gap is not converted into a measured count")
    saved = load("SAVED_RETURN_READBACK.json")
    prior = load("PRIOR_PREFIX_ACCEPTANCE.json")
    need(saved["passed"] is True and saved["cross_producer_named_return_count"] == 257
         and saved["complete_raw_and_unit_pairs"] == 64 and saved["actual_new_stage_counts"] == expect
         and saved["model_replays_by_reader"] == saved["target_reads"] == 0
         and saved["old_named_returns"] == prior["named_completed_returns"], "Actual complete typed readback over both producers")
    old_names = {"encoder_return_%06d_%s" % (n, roles[(n - 1) % 3]) for n in range(1, 90)}
    old_names |= {"encoder_f32_return_%03d" % n for n in range(29)}
    new_names = {"encoder_return_%06d_%s" % (n, roles[(n - 1) % 3]) for n in range(90, 193)}
    new_names |= {"encoder_f32_return_%03d" % n for n in range(29, 64)} | {"encoder_final_assets_and_counts"}
    need(len(saved["old_named_returns"]) == len(old_names) == 118
         and {row["name"] for row in saved["old_named_returns"]} == old_names
         and len(saved["new_named_returns"]) == len(new_names) == 139
         and {row["name"] for row in saved["new_named_returns"]} == new_names
         and not old_names.intersection(new_names), "Exact 118 old + 139 new named-return partition")
    need(prior["original_status"] == "FAILED" and prior["original_success_relabelled"] is False
         and prior["new_numerical_operations"] == 0 and prior["old_f32_pairs"] == 29
         and prior["pending_pooling_model_call_id"] == 89 and prior["old_thirtieth_hook_delta"] is None
         and prior["original_frames_before_scan"] == prior["original_frames_after_scan"]
         == prior["original_frames_after_expansion"] == full["original_frames"], "Fixed legacy prefix preserved across real read-only admission")
    group_raw = (DATA / "returns/GROUP_CLOSE.json").read_bytes()
    need(group_raw == (DATA / "GROUP_CLOSE_RETURN.original.json").read_bytes(), "Actual GROUP_CLOSE and original returned close are identical")
    group = json.loads(group_raw)
    checkpoint = {"name": "GROUP_CLOSE.json", **identity(group_raw), "schema": "hepta.pure-group-close.v4"}
    need(group["status"] == "ACKNOWLEDGED_COMPLETE" and group["error"] is None and group["storage_failed"] is False
         and group["captures_recorded"] == group["captures_durable"] == 250
         and group["events_recorded"] == group["events_durable"] == 105
         and group["failed_frames_recorded"] == group["failed_frames_durable"] == 0
         and group["pending_capture_names"] == [] and group["pending_content_records"] == group["pending_array_cache_entries"] == 0,
         "Complete original grouped-log close")
    frontier = group["frontier"]
    need(frontier["durable_frames"] == frontier["completed_frames"] == 355
         and frontier["durable_bytes"] == frontier["append_bytes"] == 100426478
         and frontier["groups_acknowledged"] == len(group["groups"]) == 45
         and frontier["pending_complete_frames"] == [] and frontier["open_frame"] is None
         and frontier["poisoned"] is False and frontier["closed"] is True,
         "No complete or partial unacknowledged log tail")
    offset, frame = 8, 1
    for n, row in enumerate(group["groups"], 1):
        need(row["group_sequence"] == n and row["offset"] == offset and row["first_frame"] == frame
             and row["last_frame"] == frame + row["frame_count"] - 1, "Contiguous acknowledged group " + str(n))
        offset += row["bytes"]
        frame += row["frame_count"]
    need(offset == 100426478 and frame == 356 and saved["new_group_checkpoint"] == checkpoint
         and all(row["group_checkpoint"] == checkpoint for row in saved["new_named_returns"])
         and {k: group["file"][k] for k in ("bytes", "sha256")} == manifest["members"]["returns/RETURNS.frames"],
         "All new typed return identities bind the same closed complete frame file")
    storage = load("ACTUAL_STORAGE_PREFIX.json")
    need(storage["frontier"] == frontier and storage["close_report"] == group and storage["close_error"] is None
         and storage["captures_attempted"] == storage["captures_recorded"] == storage["captures_durable"] == 250
         and storage["events_recorded"] == storage["events_durable"] == 105,
         "Final actual storage prefix agrees with acknowledged close")
    embedding = load("EMBEDDING_MANIFEST.json")
    observed = load("OBSERVED_MANIFEST.json")
    need(embedding["full_forward_result"] == full and embedding["observed_manifest_sha256"] == pins["OBSERVED_MANIFEST.json"]["sha256"]
         and len(embedding["rows"]) == len(observed["rows"]) == 16, "Original cohort and all embedding outputs")
    pairs = []
    for i, row in enumerate(embedding["rows"]):
        need(row["ordinal"] == i and row["episode_id"] == observed["rows"][i]["episode_id"]
             and row["group_id"] == observed["rows"][i]["group_id"] and len(row["modalities"]) == 4,
             "Original public episode row " + str(i))
        for mode, item in enumerate(row["modalities"]):
            n = 4 * i + mode
            file = item["file"]
            need(item["index"] == n and item["mode"] == mode and file["name"] == "embeddings/%02d_%d.f32" % (i, mode)
                 and item["input_sha256"] == observed["rows"][i]["inputs"][mode]["sha256"]
                 and {k: file[k] for k in ("bytes", "sha256")} == manifest["members"][file["name"]]
                 and file["bytes"] == 6144 and saved["pairs"][n] == {"index": n, **file, "producer": item["origin"]["producer"]},
                 "Original F32 pair/input/readback/archive identity " + str(n))
            need(item["origin"]["producer"] == ("original_failed_v3" if n < 29 else "new_prefix_recovery_v1"),
                 "Exact reused/new pair membership " + str(n))
            if n == 29:
                need(item["towers"] is None, "No fabricated tower count in the resumed thirtieth pair")
            pairs.append({"index": n, "file": file, "input_sha256": item["input_sha256"],
                          "raw_f32_sha256": item["raw_f32_sha256"], "unit_f32_sha256": item["unit_f32_sha256"],
                          "origin": item["origin"], "towers": item["towers"]})
    usage = load("ACTUAL_RESOURCE_USAGE.json")
    need(all(row["attempted"] == row["returned"] == 1 and row["failed"] == 0 for row in usage["phases"].values()),
         "Every actually entered recovery phase returned")
    derived = {"normal_job": JOB, "actual_source_commit": COMMIT, "source_manifest_sha256": MF,
        "input_binding_sha256": INPUT, "actual_control_files": pins, "source_members": source_expected,
        "normal_wall_seconds_created_to_terminal": (status["at_unix_ms"] - normal_job["created_unix_ms"]) / 1000,
        "process_wall_seconds": process["wall_seconds"], "final_actual_usage": receipt["actual_final_usage"],
        "phase_intervals": usage["phases"], "invocation_timing": calls["timing"],
        "storage_timing": storage["storage_timing"], "archive": archive, "current_archive_file_info": info,
        "old_new_combined_counts": {"old": full["old_actual_stage_counts"], "new": expect,
                                   "combined": full["combined_actual_stage_counts"]},
        "new_frame_identity": manifest["members"]["returns/RETURNS.frames"], "checkpoint": checkpoint,
        "old_named_count": 118, "new_named_count": 139, "named_total": 257, "pair_count": len(pairs),
        "new_capture_count": 250, "new_event_count": 105, "new_frame_count": 355, "groups_acknowledged": 45,
        "tower_evidence": tower, "model_training": False, "target_reads": 0,
        "original_encoder_job_remains_failed": True}
    (ROOT / "EXACT_64_PAIR_IDENTITIES.json").write_text(json.dumps(pairs, indent=2, sort_keys=True) + "\n")
    (ROOT / "DERIVED_VALUES.json").write_text(json.dumps(derived, indent=2, sort_keys=True) + "\n")
except BaseException as exc:
    error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
finally:
    report = {"schema": "natural400.encoder-recovery.public-control-review.v1", "passed": error is None,
        "checks": checks, "error": error, "checks_count": len(checks),
        "scope": "Pure local JSON/hash review of exact normal/launch/26 original controls; current remote whole ZIP SHA independently returned by h_file_info. Per-member CRC/EOF and full typed expansion are the actual frozen runner's retained success evidence, not newly replayed here.",
        "new_model_or_pooling_calls": 0, "new_target_reads": 0,
        "new_scientific_processes": 0, "original_sources_or_outputs_modified": False,
        "this_review_does_not_authorize_generation": True}
    target = ROOT / "CONTROL_REVIEW_V2.json"
    with target.open("x") as handle:
        handle.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": error is None, "checks": len(checks), "error": error}))
    if error is not None:
        raise SystemExit(1)
