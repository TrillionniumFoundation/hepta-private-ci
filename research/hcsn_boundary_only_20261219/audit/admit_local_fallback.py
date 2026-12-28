"""Independently join the declared local fallback to its unchanged capsule."""

import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import zipfile
import zlib


ROOT = Path(__file__).resolve().parents[3]
INTENT = "research/hcsn_boundary_only_20261219/audit/LOCAL_FALLBACK_8201_LEVEL1_INTENT.json"
LAUNCHER = "research/hcsn_boundary_only_20261219/audit/run_local_fallback.py"


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def committed(commit, path):
    return subprocess.check_output(["git", "show", commit + ":" + path], cwd=ROOT)


def admit(directory):
    execution = json.loads((directory / "EXECUTION_RECEIPT.json").read_bytes())
    commit = execution["intent_commit"]
    intent = json.loads(committed(commit, INTENT))
    require(execution["schema"] == "hcsn.local-fallback-execution.v1" and execution["intent"] == intent,
            "Execution differs from the published fallback intent")
    require(directory.resolve() == (ROOT / intent["output_directory"]).resolve(), "Unexpected operation directory")
    require(execution["provider"] == "local_cpu" and execution["exit_code"] == 0 and "error" not in execution
            and execution["process_stopped"] is True and execution["automatic_retries"] == 0,
            "Local process is not a completed, stopped single execution")
    cleanup = execution["process_cleanup"]
    require(cleanup["parent_process_stopped"] is True and cleanup["process_group_present_after_cleanup"] is False,
            "Owned process group is not reconciled")
    require(execution["launcher_sha256"] == digest(committed(commit, LAUNCHER)), "Executed launcher source differs")
    rejection_bytes = committed(commit, intent["original_rejection_path"])
    rejection = json.loads(rejection_bytes)
    require(digest(rejection_bytes) == intent["original_rejection_sha256"]
            and execution["original_rejection"] == rejection and rejection["state"] == "REJECTED"
            and rejection["outcome"]["provider_terminal_state"] == "not_dispatched"
            and rejection["receipts"]["allocate"]["kernel_submit_attempts"] == 0
            and rejection["receipts"]["allocate"]["runtime_submit_attempts"] == 0,
            "Original Colab non-dispatch is not preserved")
    for entry in execution["files"]:
        require(PurePosixPath(entry["path"]).name == entry["path"], "Unsafe outer evidence path")
        body = (directory / entry["path"]).read_bytes()
        require(len(body) == entry["bytes"] and digest(body) == entry["sha256"], "Outer recorded file differs")
    capsule = (directory / "frozen_capsule.py").read_bytes()
    require(len(capsule) == intent["capsule_bytes"] and digest(capsule) == intent["capsule_sha256"]
            and execution["capsule_sha256"] == intent["capsule_sha256"], "Capsule bytes differ")
    constants = {}
    for node in ast.parse(capsule).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("PAYLOAD_BASE64", "WORKER_SOURCE"):
                constants[node.targets[0].id] = ast.literal_eval(node.value)
    raw_payload = zlib.decompress(base64.b64decode(constants["PAYLOAD_BASE64"], validate=True))
    require(digest(raw_payload) == intent["payload_sha256"], "Published payload differs")
    payload = json.loads(raw_payload)
    frozen = json.loads(committed(intent["capsule_manifest_commit"], intent["capsule_manifest_path"]))
    selected = [entry for entry in frozen["cases"] if entry["seed"] == intent["seed"] and entry["level"] == intent["level"]]
    require(len(selected) == 1 and selected[0]["sha256"] == digest(capsule), "Capsule differs from original frozen matrix")
    external = json.loads((directory / selected[0]["declared_artifacts"][1]).read_bytes())
    archive_path = directory / selected[0]["declared_artifacts"][0]
    archive_bytes = archive_path.read_bytes()
    require(external["archive"]["sha256"] == digest(archive_bytes) and external["archive"]["bytes"] == len(archive_bytes)
            and external["worker_exit_code"] == 0 and external["timed_out"] is False
            and external["source_commit"] == intent["science_commit"] == payload["source_commit"]
            and external["payload_sha256"] == intent["payload_sha256"], "Capsule completion identity differs")
    record = Path(external["workspace_record_directory"])
    require(record.resolve().is_relative_to(directory.resolve()) and not record.is_symlink(), "Record directory leaves owned operation")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        information = archive.infolist()
        require(len({entry.filename for entry in information}) == len(information)
                and sum(entry.file_size for entry in information) <= 128 * 1024 ** 2
                and archive.testzip() is None, "Invalid original archive structure")
        members = {}
        for entry in information:
            relative = PurePosixPath(entry.filename)
            require(not relative.is_absolute() and ".." not in relative.parts and str(relative) == entry.filename
                    and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG), "Unsafe archive member")
            members[entry.filename] = archive.read(entry)
            require((record / entry.filename).read_bytes() == members[entry.filename], "Retained record differs from original archive")
    inventory = json.loads(members["FILES.json"])
    require(inventory["self_excluded"] is True and len({entry["path"] for entry in inventory["files"]}) == len(inventory["files"])
            and set(members) == {entry["path"] for entry in inventory["files"]} | {"FILES.json"}, "Archive inventory coverage differs")
    for entry in inventory["files"]:
        require(len(members[entry["path"]]) == entry["bytes"] and digest(members[entry["path"]]) == entry["sha256"],
                "Archive member identity differs")
    source_manifest = json.loads(members["source_manifest.json"])
    require(source_manifest == frozen["source_manifest"] == payload["source_manifest"] and len(source_manifest) == 12,
            "Frozen scientific source inventory differs")
    for entry in source_manifest:
        require(members["source_snapshot/" + entry["path"]] == committed(intent["science_commit"], entry["path"]),
                "Scientific snapshot differs from original Git source")
    require(members["worker_source.py"] == constants["WORKER_SOURCE"].encode()
            and digest(members["worker_source.py"]) == frozen["worker_source_sha256"], "Worker source differs")
    worker = json.loads(members["worker_receipt.json"])
    require(worker == external["worker"] and all(worker.get(name) is True for name in
            ("run_case_returned", "source_guard_validated", "sources_unchanged_after_case")), "Scientific worker is incomplete")
    admission = {"schema": "hcsn.main-local-admission.v1", "case_id": intent["case_id"],
        "source_and_provider_join": "passed", "source_commit": intent["science_commit"],
        "request_id": intent["fallback_operation_key"], "provider": "local_cpu",
        "archive_sha256": digest(archive_bytes), "archive_bytes": len(archive_bytes), "files": len(members),
        "case_returned": True, "worker_seconds": worker["run_case_elapsed_seconds"],
        "scientific_gate_used_for_admission": False, "fallback_intent_commit": commit,
        "original_rejected_colab_request": intent["original_request_id"],
        "original_rejection_sha256": digest(rejection_bytes),
        "local_execution_receipt_sha256": digest((directory / "EXECUTION_RECEIPT.json").read_bytes()),
        "cost_scope": "Actual local CPU execution; historical Colab request fields in the unchanged capsule are not provider attestation."}
    with (record / "MAIN_ADMISSION.json").open("x") as stream:
        json.dump(admission, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return {"record_directory": str(record), "archive": str(archive_path), "admission": admission}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(admit(arguments.directory)), flush=True)


if __name__ == "__main__":
    main()
