"""Create-only packaging of already frozen V3 text and saved read-only returns."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECOVERY = ROOT / "metadata_recovery_v1"
SOURCE = ROOT / "source_v3"
META = ROOT / "final_metadata_v3"
JOB = "63c872ab-21f3-4adf-9469-4df99c05f9e7"
KEY = "ndu-colab-encoder-metadata-29c21622-v1"


def raw(path):
    return Path(path).read_bytes()


def descriptor(path):
    path = Path(path)
    value = raw(path)
    return {"path": str(path), "bytes": len(value),
            "sha256": hashlib.sha256(value).hexdigest()}


def parse(path):
    return json.loads(raw(path))


def write(path, value):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()
    path = Path(path)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    if raw(path) != data:
        raise ValueError("complete output readback")
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return descriptor(path)


def tool_value(path):
    value = parse(path)
    if value.get("isError"):
        raise ValueError("saved tool error is not a successful return")
    parts = [x["text"] for x in value["content"] if x.get("type") == "text"]
    if len(parts) != 1:
        raise ValueError("one complete structured text original")
    return json.loads(parts[0])


def normal(prefix, job, stdout_bytes):
    status = tool_value(RECOVERY / (prefix + "_STATUS.tool.json"))
    logs = tool_value(RECOVERY / (prefix + "_LOGS.tool.json"))
    assert status["job_id"] == logs["job_id"] == job
    assert status["state"] == "succeeded" and status["exit_code"] == 0
    assert status["output_complete"] is True and status["output_durable"] is True
    assert status["automatic_retry"] is False and status["timed_out"] is False
    for stream, count in (("stdout", stdout_bytes), ("stderr", 0)):
        item = logs[stream]
        data = raw(RECOVERY / (prefix + "." + stream + ".original"))
        assert bytes.fromhex(item["bytes_hex"]) == data
        assert item["text"].encode() == data
        assert item["offset"] == 0 and item["eof"] is True
        assert item["size"] == item["next_offset"] == len(data) == count
        assert status["log_bytes"][stream] == {"seen": count, "stored": count}
        assert status["log_synced"][stream] is True
        assert status["log_truncated"][stream] is False
        assert status["log_errors"][stream] is None
    return {"job_id": job, "passed": True, "stdout_bytes": stdout_bytes,
            "stderr_bytes": 0, "originals": {
                name: descriptor(RECOVERY / filename)
                for name, filename in {
                    "request": prefix + "_REQUEST.json",
                    "start": prefix + "_START.tool.json",
                    "status": prefix + "_STATUS.tool.json",
                    "logs": prefix + "_LOGS.tool.json",
                    "stdout": prefix + ".stdout.original",
                    "stderr": prefix + ".stderr.original",
                }.items()}}


def seal():
    frozen = descriptor(SOURCE / "SOURCE_MANIFEST.json")
    assert frozen["sha256"] == "b4d497def333ea55d98e9f3b941cef4100ac3ec92059ffa4e679b494728cdefa"
    manifest = parse(SOURCE / "SOURCE_MANIFEST.json")
    for item in manifest["files"]:
        actual = descriptor(SOURCE / item["name"])
        assert (actual["bytes"], actual["sha256"]) == (item["bytes"], item["sha256"])
    static = parse(ROOT / "STATIC_REVIEW_V3.json")
    assert len(manifest["files"]) == 40 and len(static["python_AST"]) == 27
    assert len(static["checks"]) == 92 and all(x["passed"] is True for x in static["checks"])
    inspect = parse(RECOVERY / "INSPECT_KEY.stdout.original")
    events = parse(RECOVERY / "EVENTS.stdout.original")
    assert inspect["job"]["job_id"] == events["job"]["job_id"] == JOB
    assert inspect["job"]["state"] == events["job"]["state"] == "unknown"
    assert inspect["idempotency_key"] == events["job"]["idempotency_key"] == KEY
    assert events["complete_matching_events"] and len(events["events"]) == 6
    assert events["events"][2]["parsed_details"] == {"error_code": "HTTPError"}
    assert all(x["parsed_details"] == {"error_code": "FileNotFoundError"}
               for x in events["events"][3:])
    controls = [normal("INSPECT_KEY", "1a2b7525b14-d253-3d635", 1444),
                normal("EVENTS", "1a2b754be1d-d253-3d65f", 2652)]
    io3 = ROOT / "queries/metadata_probe/IOPUB_INFO_V3.tool.json"
    review = {
        "schema": "ndu.colab.unknown-metadata-recovery-review.v1",
        "job_id": JOB, "idempotency_key": KEY, "state": "unknown",
        "submit_attempts": events["job"]["submit_attempts"],
        "normal_readonly_observations": controls,
        "first_dispatch_observation": {"event_sequence": 95, "error_code": "HTTPError",
            "http_status_body_or_traceback_available": False},
        "subsequent_saved_observations": "FileNotFoundError",
        "iopub_latest_original": descriptor(io3),
        "iopub_interpretation": "Latest exact-path FileNotFoundError; previous SSH mux 255 retained. Neither proves remote nonexecution.",
        "active_session_gate": {
            "unknown_is_ACTIVE": True,
            "submit_rejection": "fixed_session_has_unresolved_job",
            "normal_release_rejection": "RELEASE_BLOCKED_BY_ACTIVE_OR_UNKNOWN_JOB",
            "default_gates_preserved": True},
        "private_stage_commands": {
            "stage_inspect": "requires non-null private input; current job has null",
            "stage_retire_absent": "requires source-bound private receipts and provision-key-equal job key; not this job",
            "called": False},
        "management_scope": {
            "release_or_unassign_calls": 0, "new_runtime_creates": 0,
            "SDK_bypass_calls": 0, "ledger_mutations": 0,
            "new_cloud_dispatches": 0, "new_model_asset_GETs": 0,
            "scientific_calls": 0,
            "future_owner_scoped_termination": "Separate source-only design if requested; default release and all UNKNOWN evidence must remain. No deployment or call is authorized here."},
        "source_evidence": [descriptor(RECOVERY / n) for n in (
            "stage_observation.py", "stage_absence_control.py", "stage_absence_contract.py",
            "manage_colab.py.original", "read_original_events.py")],
        "claim": "The read-only normal observations completed. The original cloud job remains UNKNOWN and no stopped/nonexecution claim is made.",
    }
    recovery_review = write(RECOVERY / "RECOVERY_REVIEW.json", review)
    recovery_index = write(RECOVERY / "FILE_INDEX.json", {
        "schema": "ndu.colab.unknown-metadata-recovery-files.v1",
        "files": [descriptor(p) for p in sorted(RECOVERY.iterdir()) if p.is_file()],
        "external_iopub_original": descriptor(io3),
        "self_not_included": True})
    files = [SOURCE / x["name"] for x in manifest["files"]]
    files.append(SOURCE / "SOURCE_MANIFEST.json")
    files.extend(sorted(p for p in META.iterdir() if p.is_file()))
    for name in ("STATIC_REVIEW_V3.json", "SOURCE_V3_DIFF.patch", "revision_v3_build.py",
                 "seal_v3_handoff.py", "metadata/MODEL_ASSET_CONTRACT.json", "metadata/CPU_SOURCE_PINS.json",
                 "provenance/OWNED_BIND.original.json", "provenance/GPU_ENVIRONMENT.original.json"):
        files.append(ROOT / name)
    assert len(files) == len(set(files))
    packed = []
    for path in files:
        item = descriptor(path)
        packed.append({"name": str(path.relative_to(ROOT)), "bytes": item["bytes"],
                       "sha256": item["sha256"], "text": raw(path).decode()})
    packet = write(ROOT / "SOURCE_PACKET_V3.json", {
        "schema": "ndu.owned-gpu-encoder-source-packet.v3",
        "status": "SOURCE_ONLY_READY_FOR_ROOT_AND_PEER",
        "source_manifest": frozen, "files": packed,
        "scope": "40 frozen members plus manifest, 19 templates, full static/diff/build provenance. No candidate imports or fixtures.",
        "actual_download_calls": 0, "actual_model_calls": 0, "actual_new_GPU_jobs": 0,
        "old_unknown_cloud_job": JOB, "recovery_review": recovery_review,
        "recovery_file_index": recovery_index})
    handoff = {
        "schema": "ndu.owned-gpu-encoder-handoff.v3",
        "status": "SOURCE_ONLY_READY_FOR_ROOT_AND_PEER",
        "source_root": str(SOURCE), "source_manifest": frozen,
        "source_packet": packet, "source_members": 40,
        "metadata_root": str(META), "metadata_members": 19,
        "python_AST_compile_only": 27, "static_checks_passed": 92,
        "static_review": descriptor(ROOT / "STATIC_REVIEW_V3.json"),
        "exact_diff": descriptor(ROOT / "SOURCE_V3_DIFF.patch"),
        "changed_from_V2": static["changed_from_V2"],
        "preserved_V2": descriptor(ROOT / "source_v2/SOURCE_MANIFEST.json"),
        "implemented_fixes": [
            "Raw Python executable alias and exact resolved binary identity are separately checked before assets, then retained and checked downstream.",
            "File fsync/readback plus parent-directory synchronization and created-root ancestry synchronization precede capture ACK. Close failure never yields success; actual normal/PROCESS gates remain mandatory.",
            "Local execute work/normal 1920/1980s and collect 2100/2160s explicitly reserve cleanup/finalization. Cloud1560s and all output/resource limits remain unchanged; local timeout does not establish cloud stop."],
        "proposed_pure_qualification": {
            "cases": 13, "new_cases": ["G11 capture directory fsync failure", "G12 close directory fsync failure", "G13 exact raw/resolved interpreter identity"],
            "actual_cases_run": 0, "template": descriptor(META / "NORMAL_PURE13.template.json")},
        "admission_api": {
            "entry": descriptor(SOURCE / "admit_encoder.py"),
            "dependencies": [descriptor(SOURCE / "science/gpu_io.py"), descriptor(SOURCE / "science/gpu_returns.py")],
            "reader_source_keys": ["gpu_io.py", "gpu_returns.py"],
            "ABI": descriptor(SOURCE / "ADMISSION_ABI_ZH.md"),
            "schema": "ndu.modal4.gpu-encoder-admission.v1", "actual_success": None},
        "N7_preselection_templates": {
            name: descriptor(META / name) for name in (
                "ENCODER_LOCK.template.json", "NORMAL_ENV_RUN.template.json", "ENVIRONMENT_ACTUAL_SCHEMA.json")},
        "lock_preparation_plan_identity_must_remain_null": True,
        "environment_ten_source_actual_pins": None,
        "fixed_science": {
            "forwards": 28, "stage_calls": 112, "typed_captures": 372,
            "output_pairs": 28, "pair_bytes": 6144, "pair_dtype": "F32LE", "shape": [2, 768],
            "new_target_reads": 0, "new_selector_calls": 0,
            "new_directory_sync_and_metadata_cost": "Explicit new control/IO work; not claimed free or measured."},
        "capacity": {"asset_per_file_bytes": 2147483648, "assets15_bytes": 1525810627,
            "model_monolithic_bytes": 1488915288,
            "model_sha256": "197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79",
            "aggregate_artifacts_bytes": 134217728, "per_stream_log_bytes": 8388608,
            "budget_original": descriptor(META / "EXECUTION_PLAN.json")},
        "original_UNKNOWN": {"job_id": JOB, "state": "unknown", "recovery_review": recovery_review,
            "originals_index": recovery_index, "actual_original_cloud_terminal": None},
        "root_next_actions": "Independent V3 source review/peer; root-only installation and actual qualification after valid resource admission. Current exact endpoint/kernel cannot accept a new job while original UNKNOWN remains ACTIVE. Another runtime requires a separate identity-bound revision, not silent substitution.",
        "remote_installs": 0, "candidate_imports": 0, "fixture_calls": 0,
        "model_loads": 0, "asset_GETs": 0, "scientific_STARTs": 0,
        "not_claimed": ["current T4 readiness", "old metadata nonexecution", "V3 fixture success", "complete environment lock", "encoder results", "main CI passed"],
    }
    final = write(ROOT / "HANDOFF_V3.json", handoff)
    print(json.dumps({"handoff": final, "packet": packet,
                      "source_manifest": frozen, "recovery_review": recovery_review,
                      "recovery_index": recovery_index,
                      "N7_templates": handoff["N7_preselection_templates"]}, sort_keys=True))


if __name__ == "__main__":
    seal()
