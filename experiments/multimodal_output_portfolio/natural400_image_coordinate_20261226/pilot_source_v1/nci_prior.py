"""Read prior pure18 evidence before any current NumPy/model import."""
from hashlib import sha256
import json
from pathlib import Path
import zipfile
from checked_io import write_bytes, write_json
from outer_support import record, checked_manifest, stream_record
from interval_success import verify

SOURCE = "c774e903ccf817e5e8907e32de2cacc93e462f9b4b86444033af31dc807d08bd"
EXECUTOR = "d3d2b23a77e3e842f0fe411d6be34b5a2c8b6f24818bfbfad08ecaf582050ae4"
COMMIT = "47c6778583eb3f51172bb53310767fd907d0eda4"
RESULT = {"bytes": 326887, "sha256": "bdb0369349392abd1c113c289b2387fb2ff239a89d1b0d833fa895cd22d50c7d"}

def admit(source, output, expected_binding):
    source = Path(source); output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    binding_path = source / "PURE18_INPUT_BINDING.json"
    if record(binding_path) != expected_binding:
        raise ValueError("Frozen prior18 successful-input bytes differ")
    binding = json.loads(binding_path.read_bytes())
    if (binding.get("schema") != "natural400.pure18.successful-input.v1"
            or binding.get("source_commit") != COMMIT or binding.get("source_manifest") != SOURCE
            or binding.get("executor_manifest") != EXECUTOR or binding["files"]["science/RESULT.json"] != RESULT):
        raise ValueError("Exact original pure18 version required")
    root = Path(binding["root"])
    if not root.is_absolute() or any(p.is_symlink() for p in (root, *root.parents)):
        raise ValueError("Canonical original prior18 root required")
    normal = binding["normal_original"]; status = normal["status"]; logs = normal["logs"]
    if (status.get("job_id") != binding["normal_job_id"] or logs.get("job_id") != status["job_id"]
            or status.get("state") != "succeeded" or status.get("exit_code") != 0
            or status.get("output_complete") is not True or status.get("output_durable") is not True
            or status.get("cancelled") is not False or status.get("timed_out") is not False
            or status.get("automatic_retry") is not False
            or status.get("log_truncated") != {"stdout": False, "stderr": False}):
        raise ValueError("Completed original normal job identity required")
    for key in ("status", "logs"):
        raw = binding["normal_raw_originals"][key].encode()
        write_bytes(output / ("NORMAL_" + key + ".original.json"), raw)
        envelope = json.loads(raw)
        decoded = envelope.get("structuredContent")
        if decoded is None:
            decoded = json.loads(next(row["text"] for row in envelope["content"] if row["type"] == "text"))
        if decoded != normal[key] or envelope.get("isError") is True:
            raise ValueError("Normal parsed identity differs from original raw tool envelope")
    for key in ("stdout", "stderr"):
        row = logs[key]; raw = bytes.fromhex(row["bytes_hex"])
        write_bytes(output / (key + ".raw"), raw)
        if (row["offset"] != 0 or row["eof"] is not True or row["next_offset"] != row["size"]
                or len(raw) != row["size"] or row["text"].encode() != raw
                or status["log_bytes"][key] != {"seen": len(raw), "stored": len(raw)}):
            raise ValueError("Complete original operator bytes required")
    values = {}
    for name, expected in binding["files"].items():
        path = root / name
        if expected["bytes"] > 16 << 20 or record(path) != expected:
            raise ValueError("Prior18 pinned original differs: " + name)
        raw = path.read_bytes()
        write_bytes(output / name.replace("/", "__"), raw)
        if sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Prior18 metadata changed during read")
        values[name] = json.loads(raw)
    for sub, manifest, identity in (("source", "SOURCE_MANIFEST.json", SOURCE),
                                   ("executor", "EXECUTOR_MANIFEST.json", EXECUTOR)):
        checked_manifest(root / sub, manifest, identity)
    old_files = values["source/SOURCE_MANIFEST.json"]["files"]
    for name in ("image_coordinate_exact_gate.py", "image_coordinate_proposal.py",
                 "constant_image_proposal.py", "interval_success.py",
                 "n4_fraction.py", "checked_io.py", "outer_support.py"):
        if record(source / name) != old_files[name]:
            raise ValueError("Current reused pure primitive/helper differs: " + name)
    plan_raw = (source / "PURE18_PLAN_original.json").read_bytes()
    if (record(source / "PURE18_PLAN_original.json") != binding["files"]["executor/PLAN_FIXED.json"]
            or plan_raw != (root / "executor/PLAN_FIXED.json").read_bytes()):
        raise ValueError("Read-only gate must consume the original frozen plan")
    publication = values["PUBLICATION.original.json"]
    if (publication.get("commit") != COMMIT or publication.get("publication_verified") is not True
            or publication.get("science", {}).get("manifest_sha256") != SOURCE
            or publication.get("executor", {}).get("manifest_sha256") != EXECUTOR):
        raise ValueError("Prior scientific publication differs")
    # This qualified stdlib gate checks all18 saved cases/counts and the child ZIP.
    returned = verify(root, json.loads(plan_raw), COMMIT)
    write_json(output / "ORIGINAL_GATE_RETURN_BEFORE_ASSERT.json", returned)
    execution = values["EXECUTION.json"]
    if (execution.get("child_started") is not True or execution.get("child_terminal") is not True
            or execution.get("child_returncode") != 0 or execution.get("timed_out") is not False
            or execution.get("science_passed") is not True or execution.get("error", "missing") is not None
            or returned["admission"].get("runtime_job_id") != status["job_id"]):
        raise ValueError("Original actual outer/child identity differs")
    receipt_row = binding["outer_receipt"]; receipt_path = Path(receipt_row["path"])
    expected = {k: receipt_row[k] for k in ("bytes", "sha256")}
    if record(receipt_path) != expected:
        raise ValueError("Original independent outer receipt differs")
    raw = receipt_path.read_bytes()
    write_bytes(output / "OUTER_RECEIPT.original.json", raw)
    receipt = json.loads(raw)
    if (receipt.get("passed") is not True or receipt.get("execution") != execution
            or receipt.get("finalization_errors") != []
            or receipt["archive"].get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True
            or receipt["archive"].get("archive_record") != binding["outer_archive"]):
        raise ValueError("Original outer archive completion required")
    archive = root.parent / (root.name + ".original.zip")
    if record(archive) != binding["outer_archive"]:
        raise ValueError("Complete original outer archive SHA differs")
    manifest = values["FILE_MANIFEST.json"]
    if manifest.get("inventory_errors") != []:
        raise ValueError("Prior original inventory was incomplete")
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or set(names) != set(manifest["files"]) | {"FILE_MANIFEST.json"}:
            raise ValueError("Prior outer archive membership differs")
        for name in names:
            expected = (binding["files"]["FILE_MANIFEST.json"] if name == "FILE_MANIFEST.json"
                        else manifest["files"][name])
            with z.open(name) as stream:
                if stream_record(stream) != expected:
                    raise ValueError("Prior full outer payload SHA/CRC differs: " + name)
    result = {"passed": True, "source_commit": COMMIT, "source_manifest": SOURCE,
        "executor_manifest": EXECUTOR, "normal_job_id": status["job_id"],
        "result": RESULT, "science_file_manifest": returned["science_file_manifest"],
        "outer_archive": binding["outer_archive"],
        "binding_file": expected_binding, "original_fixed_cases": 18,
        "original_directed_divisions": 9428, "original_series_stages": 4354,
        "original_typed_readbacks": 202, "all_saved_cases_and_costs_rechecked": True,
        "full_original_outer_SHA_members_and_CRC_rechecked": True,
        "new_qualification_calls": 0, "new_model_calls": 0,
        "pure_gate_is_not_current_owner_or_adoption_authorization": True}
    write_json(output / "SUCCESS.json", result)
    return result
