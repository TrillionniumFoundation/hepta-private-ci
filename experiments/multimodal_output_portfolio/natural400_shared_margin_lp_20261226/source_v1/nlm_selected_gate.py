"""Accepted shared8 originals for the independent robustness profile; no model, target or old qualification replay."""
from hashlib import sha256
import json
from pathlib import Path
from outer_support import record, checked_manifest

SOURCE = "d0bda490f45aed5f0bc38c5ef0c75a45e7d8a78c7b7dbcfd0e0f0f448e25f0a8"
EXECUTOR = "c5f0d67b56af0de64b8302df25cccb18a9fa05a0203dbcadfce570ff009286f2"
COMMIT = "cf0d27632b75dac4bd31b7f0f85fa2c0ce13f1a5"

def canonical(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def _path(path):
    path = Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Canonical original evidence path")
    return path

def admit(binding, expected_identity, retain):
    if (type(binding) is not dict or canonical(binding) != expected_identity
            or binding.get("schema") != "natural400.accepted-shared8.margin-input.v1"
            or binding.get("source_commit") != COMMIT or binding.get("source_manifest") != SOURCE
            or binding.get("executor_manifest") != EXECUTOR or not callable(retain)):
        raise ValueError("Frozen actual selected-owner input binding differs")
    root = _path(binding["root"])
    reads = {}
    def take(name):
        path = root / name
        expected = binding["files"][name]
        if expected["bytes"] > 16 << 20 or record(path) != expected:
            raise ValueError("Pinned bounded selected metadata differs: " + name)
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Selected metadata changed during read")
        retain({"operation": "selected_input_admission", "name": name, "raw": raw, "record": expected})
        reads[name] = expected
        return json.loads(raw)
    execution = take("EXECUTION.json")
    process = take("science/PROCESS.json")
    receipt = take("science.RECEIPT.json")
    admission = take("science/ADMISSION.json")
    science = take("science/FILE_MANIFEST.json")
    outer = take("FILE_MANIFEST.json")
    publication = take("PUBLICATION.original.json")
    take("source/SOURCE_MANIFEST.json"); take("executor/EXECUTOR_MANIFEST.json")
    if (publication.get("commit") != COMMIT or publication.get("publication_verified") is not True
            or publication.get("science", {}).get("manifest_sha256") != SOURCE
            or publication.get("executor", {}).get("manifest_sha256") != EXECUTOR
            or process.get("status") != "PASSED" or process.get("science_returned_passed") is not True
            or process.get("error", "missing") is not None or process.get("finalization_errors") != []
            or receipt.get("passed") is not True or receipt.get("process") != process
            or receipt.get("finalization_errors") != [] or execution.get("science_passed") is not True
            or execution.get("child_returncode") != 0 or execution.get("child_terminal") is not True
            or execution.get("timed_out") is not False or execution.get("error", "missing") is not None
            or science.get("inventory_errors") != [] or outer.get("inventory_errors") != []
            or admission.get("runtime_job_id") != binding["normal_job_id"]
            or admission.get("source_manifest") != SOURCE
            or admission.get("published_commit") != COMMIT
            or admission.get("role") != "shared_text_real8_static_interpolation"
            or execution.get("accepted") is not True
            or execution.get("selected_owner_identity") != binding["selected_owner"]):
        raise ValueError("Original selected pilot did not completely succeed")
    normal = binding["normal_original"]
    status = normal["status"]
    if (status.get("job_id") != binding["normal_job_id"] or status.get("state") != "succeeded"
            or status.get("exit_code") != 0 or status.get("output_complete") is not True
            or status.get("output_durable") is not True or status.get("timed_out") is not False
            or status.get("cancelled") is not False or status.get("automatic_retry") is not False
            or status.get("log_truncated") != {"stdout": False, "stderr": False}
            or status.get("log_synced") != {"stdout": True, "stderr": True}
            or status.get("log_errors") != {"stdout": None, "stderr": None}
            or status.get("terminal_publication_confirmed") is not True
            or status.get("terminal_publication_protocol") != 1
            or status.get("launch_nonce") != binding["normal_launch_nonce"]):
        raise ValueError("Original normal operator completion required")
    for name in ("stdout", "stderr"):
        row = normal[name]; raw = bytes.fromhex(row["bytes_hex"])
        if (row["offset"] != 0 or row["eof"] is not True or row["next_offset"] != row["size"]
                or len(raw) != row["size"] or raw != row["text"].encode()
                or status["log_bytes"][name] != {"seen": len(raw), "stored": len(raw)}):
            raise ValueError("Complete original normal log bytes required")
    outside = binding["outer_receipt"]
    path = _path(outside["path"])
    wanted = {k: outside[k] for k in ("bytes", "sha256")}
    if wanted["bytes"] > 16 << 20 or record(path) != wanted:
        raise ValueError("Original independent outer receipt differs")
    raw = path.read_bytes()
    if len(raw) != wanted["bytes"] or sha256(raw).hexdigest() != wanted["sha256"]:
        raise ValueError("Original outer receipt changed during read")
    retain({"operation": "selected_outer_receipt", "raw": raw, "record": wanted})
    outer_receipt = json.loads(raw)
    if (outer_receipt.get("passed") is not True or outer_receipt.get("finalization_errors") != []
            or outer_receipt.get("execution") != execution
            or outer_receipt.get("archive", {}).get("preservation_passed") is not True
            or outer_receipt["archive"].get("within_fixed_cap") is not True
            or outer_receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True
            or outer_receipt["archive"].get("archive_record") != binding["original_outer_archive"]):
        raise ValueError("Original full archive completion required")
    checked_manifest(root / "source", "SOURCE_MANIFEST.json", SOURCE)
    checked_manifest(root / "executor", "EXECUTOR_MANIFEST.json", EXECUTOR)
    checked_manifest(root / "science", "FILE_MANIFEST.json",
                     binding["files"]["science/FILE_MANIFEST.json"]["sha256"])
    for name, expected in binding["files"].items():
        if record(root / name) != expected:
            raise ValueError("Selected original file bytes differ")
        if name != "FILE_MANIFEST.json" and outer["files"].get(name) != expected:
            raise ValueError("Original outer inventory binding differs")
    if (science["files"].get("records/RETURNS.frames") != binding["files"]["science/records/RETURNS.frames"]
            or (root / "science/records/STORAGE_FAILURE.json").exists()
            or (root / "science/FAILURE.json").exists()
            or {str(p.relative_to(root / "science")) for p in (root / "science").rglob("*")
                if p.is_file()} != set(science["files"]) | {"FILE_MANIFEST.json"}):
        raise ValueError("Original complete aggregate frame source required")
    handoff = binding["root_handoff"]
    path = _path(handoff["path"])
    wanted = {key: handoff[key] for key in ("bytes", "sha256")}
    if wanted["bytes"] > 262144 or record(path) != wanted:
        raise ValueError("Actual root accepted-shared handoff changed")
    raw = path.read_bytes()
    if len(raw) != wanted["bytes"] or sha256(raw).hexdigest() != wanted["sha256"]:
        raise ValueError("Root handoff changed during read")
    retain({"operation": "root_accepted_shared_handoff", "raw": raw, "record": wanted})
    # The full root handoff stays opaque here. It contains old quality analysis.
    # Its complete frozen bytes are bound; explicit normal/source facts above
    # are independently checked against their actual original files.
    identity = {"binding_sha256": expected_identity, "normal_job_id": binding["normal_job_id"],
        "source_commit": COMMIT, "source_manifest": SOURCE, "executor_manifest": EXECUTOR,
        "science_manifest": binding["files"]["science/FILE_MANIFEST.json"],
        "frames": binding["files"]["science/records/RETURNS.frames"],
        "result": binding["files"]["science/RESULT.json"],
        "outer_archive": binding["original_outer_archive"],
        "root_handoff_opaque_record": wanted,
        "new_full_original_ZIP_read": False,
        "all_original_science_source_executor_files_hashed": True,
        "original_RESULT_hashed_not_decoded_before_new_generation": True,
        "selected_owner": binding["selected_owner"]}
    retain({"operation": "selected_input_gate", "identity": identity})
    return root, identity
