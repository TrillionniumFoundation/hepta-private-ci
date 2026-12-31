"""Verify retained original bytes only; never import or run scientific sources."""
import ast
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "READBACK_INPUT.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        require(stream.write(raw) == len(raw), "short local evidence write")


def iso_ns(value):
    sec, ns = divmod(value, 1_000_000_000)
    return datetime.fromtimestamp(sec, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + f".{ns:09d}Z"


request = json.loads(INPUT.read_bytes())
require(request["schema"] == "hepta.quadratic.readonly-recovery-input.v1", "input schema")
manifest = []
for name, item in request["files"].items():
    path = Path(name)
    require(not path.is_absolute() and ".." not in path.parts, "relative evidence path")
    if "hex" in item:
        raw = bytes.fromhex(item["hex"])
        require(item["eof"] is True and len(raw) == item["bytes"], "complete original stream")
    elif "chunks" in item:
        parts = item["chunks"]
        offset = 0
        assembled = []
        for index, part in enumerate(parts):
            raw_part = base64.b64decode(part["data_base64"], validate=True)
            require(part["offset"] == offset and sha(raw_part) == part["chunk_sha256"],
                    "transport chunk offset or digest")
            offset += len(raw_part)
            require(part["next_offset"] == offset and part["version"] == parts[0]["version"]
                    and part["path"] == parts[0]["path"] and part["size"] == parts[0]["size"],
                    "one original file version")
            require(part["eof"] is (index == len(parts) - 1), "complete chunk sequence")
            assembled.append(raw_part)
        raw = b"".join(assembled)
        require(len(raw) == parts[0]["size"], "complete original byte count")
    else:
        raw = item["text"].encode()
    if "sha256" in item:
        require(sha(raw) == item["sha256"], "pinned installed source")
    create(ROOT / name, raw)
    manifest.append({"path": name, "bytes": len(raw), "sha256": sha(raw),
                     "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()})

read = lambda name: (ROOT / name).read_bytes()
js = lambda name: json.loads(read(name))
inspect07 = js("original/INSPECT07.stdout.json")["result"]
inspection = js("original/INSPECT_KEY.stdout.json")
job = inspection["job"]
read_failure = js("original/READ_STDOUT.stdout.json")
error = js("original/UPLOAD_ERROR.json")
raw_stage = read("original/STAGE_RECEIPTS.jsonl")
require(raw_stage.endswith(b"\n") and len(raw_stage) == 78087, "complete frozen stage bytes")
rows = [json.loads(line) for line in raw_stage.splitlines()]
require(len(rows) == 56, "original stage prefix exact count")
binding = error["binding"]
entered, finished, previous = {}, set(), "0" * 64
for index, (row, line) in enumerate(zip(rows, raw_stage.splitlines()), 1):
    require(row["schema"] == "hepta-colab-stage-receipts-v1"
            and row["binding"] == binding and row["sequence"] == index
            and row["previous_sha256"] == previous, "stage binding/chain/sequence")
    claimed = row["record_sha256"]
    unsigned = {k: v for k, v in row.items() if k != "record_sha256"}
    require(sha(canonical(unsigned)) == claimed and canonical(row) == line,
            "stage original canonical bytes and record digest")
    if row["transition"] == "ENTER":
        require(row["enter_sha256"] is None, "ENTER has no predecessor ENTER")
        entered[claimed] = row["phase"]
    elif row["transition"] in {"RETURN", "RAISE"}:
        entry = row["enter_sha256"]
        require(entered.get(entry) == row["phase"] and entry not in finished,
                "matching single phase completion")
        finished.add(entry)
    else:
        require(row["transition"] == "OBSERVED", "known transition")
    previous = claimed
require(set(entered) == finished, "all retained entered phases completed")
require(inspection["found"] is True and inspection["ledger_present"] is True
        and inspection["absence_verified"] is False, "original key is present")
require(job["job_id"] == "15979aa5-556b-4033-a85b-b172a0586c0e"
        == inspect07["adapter_job_id"] == binding["identity"]["job_id"], "original job")
for key in ("endpoint", "kernel_id", "session_id"):
    require(job[key] == inspection[key] == binding["identity"][key], "original identity")
require(inspection["profile_hash"] == binding["profile_sha256"]
        == "7a0b9a7f3ca27817e8c3c0d19d1c7d328c37a0480071a8c3dc65d1bccf9acb0c", "profile")
require(job["payload_sha256"] == binding["payload_sha256"]
        and job["code_sha256"] == binding["code_sha256"]
        and inspection["request"]["runner_sha256"] == binding["runner_sha256"]
        and inspection["request"]["runner_matches_current"] is True, "payload/source/runner")
require(job["private_inputs"]["archive"] == error["archive"]
        and sha(canonical(job["private_inputs"])) == binding["private_contract_sha256"],
        "exact private-input contract")
require(job["submit_attempts"] == 1 and job["cancel_requested_at"] is None
        and job["state"] == "unknown" and job["cloud_receipt"] is None
        and job["artifacts"] == {} and inspect07["artifact_manifest"] == {},
        "unchanged uncertain scientific outcome")
require(error["operation"] == "archive_put" and error["method"] == "PUT"
        and error["chunk"] == {"bytes": 262144, "marker": 2, "offset": 262144}
        and error["scientific_dispatch_authorized"] is False
        and error["retry_authorized"] is False, "original upload stop")
require([node["class"] for node in error["error"]["nodes"]]
        == ["ConnectionError", "ProtocolError", "TimeoutError"], "typed original failure")
iopub = json.loads(read("original/IOPUB.jsonl"))
claim = json.loads(iopub["text"])
require(claim == {"job_id": job["job_id"], "private_inputs_claimed": True,
                  "scientific_child_started": False}, "original preparation-only IOPub")
require(not any(row["phase"] == "science_wrapper_execute" for row in rows), "no science phase in prefix")
require(any(row["phase"] == "archive_upload" and row["transition"] == "RAISE" for row in rows),
        "recorded upload exception")
require(read_failure == {"code": "fixed_cloud_runtime_no_longer_exists", "error": "IntegrityError"},
        "actual original-profile existing-output read failure")
for stem, expected_exit in (("INSPECT07", 0), ("INSPECT_KEY", 0), ("READ_STDOUT", 2)):
    status = js("evidence/" + stem + "_PROCESS_STATUS.json")
    require(status["exit_code"] == expected_exit and status["output_complete"] is True
            and status["output_durable"] is True and status["automatic_retry"] is False
            and status["cancelled"] is False and status["timed_out"] is False
            and not any(status["log_truncated"].values()), "actual observation terminal")
    require(status["log_bytes"]["stdout"]["stored"] == len(read("original/" + stem + ".stdout.json"))
            and status["log_bytes"]["stderr"]["stored"] == 0, "original observation log count")
for name in ("hepta_colab.py", "stage_phase_receipts.py"):
    ast.parse(read("reference_sources/" + name), filename=name)
timeline = [{"sequence": row["sequence"], "phase": row["phase"], "transition": row["transition"],
             "observed_utc": iso_ns(row["observed_wall_ns"]), "details": row["details"]}
            for row in rows]
result = {
    "schema": "hepta.quadratic.readonly-recovery-verification.v1",
    "verified": True,
    "original_request_id": request["original_request"],
    "original_job_id": job["job_id"],
    "original_submit_attempts": job["submit_attempts"],
    "original_cancel_requested_at": job["cancel_requested_at"],
    "original_profile_sha256": inspection["profile_hash"],
    "original_capture_policy": binding["capture_policy"],
    "stage_original_bytes": len(raw_stage), "stage_records": len(rows),
    "stage_all_record_digests_and_previous_links_match": True,
    "stage_all_entered_phases_have_one_return_or_raise": True,
    "last_record_sha256": previous,
    "stage_science_wrapper_execute_records": 0,
    "stage_recording_is_best_effort_not_a_dispatch_fence": True,
    "science_not_reached_basis": "Recorded archive_upload RAISE is re-raised by Recorder.call; pinned Engine.run reaches science_wrapper_execute only after _stage_private returns. This is a bound-control-flow conclusion, not absence-of-log alone.",
    "original_scientific_terminal_receipt": None,
    "scientific_quality_result": None,
    "runtime_read_observation": read_failure,
    "read_attempt_runtime_job_id": "1a2c9e056dc-13a23-3bf",
    "read_attempt_exit_code": 2,
    "recovery_status": "ORIGINAL_FIXED_RUNTIME_NO_LONGER_EXISTS_AND_NO_VERIFIED_ARTIFACT_CACHE_OBSERVED",
    "read_failure_scope": "The original authenticated provider implementation refreshed same-account assignments and found no entry for the fixed endpoint. This does not reveal the provider's deletion cause/time.",
    "new_scientific_submissions_by_this_recovery": 0,
    "scientific_retries_or_cancellations_by_this_recovery": 0,
    "account_or_profile_override": False,
    "cloud_execution_stopped_false_is_running_proof": False,
    "source_ast_parsed_only_not_imported_or_executed": True,
    "timeline": timeline,
    "files": manifest
}
output = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
create(ROOT / "VERIFICATION.json", output)
print(json.dumps({"verified": True, "files": len(manifest), "stage_records": len(rows),
                  "verification_bytes": len(output), "verification_sha256": sha(output),
                  "new_scientific_executions": 0}, sort_keys=True))
