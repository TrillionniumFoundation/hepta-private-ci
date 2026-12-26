"""Complete file/ZIP admission and an explicit narrow saved-input projection."""
import json
from pathlib import Path
import zipfile
from sp_io import check_members, copy_file, encode, file_sha, safe_path, sha, write

def full_manifest(root, name="FILE_MANIFEST.json", expected=None):
    root = Path(root).resolve(strict=True)
    raw = safe_path(root, name).read_bytes()
    if expected is not None and sha(raw) != expected:
        raise ValueError("Bound complete manifest identity differs")
    value = json.loads(raw)
    if value.get("errors") or value.get("finalization_errors"):
        raise ValueError("Original prefix records finalization errors")
    members = value["files"]
    check_members(root, members)
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if any(p.is_symlink() for p in root.rglob("*")) or actual != set(members) | {name}:
        raise ValueError("Complete original member set differs")
    return value, raw

def archive_matches(root, archive, members, identity):
    archive = Path(archive)
    if (archive.is_symlink() or archive.stat().st_size != identity["bytes"]
            or file_sha(archive) != identity["sha256"]):
        raise ValueError("Original archive SHA or size differs")
    expected = dict(members)
    raw = (Path(root) / "FILE_MANIFEST.json").read_bytes()
    expected["FILE_MANIFEST.json"] = {"bytes": len(raw), "sha256": sha(raw)}
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError("Original archive has a different member set")
        for name, item in expected.items():
            info = bundle.getinfo(name)
            if info.file_size != item["bytes"] or info.file_size > 64 << 20:
                raise ValueError("Original archived size exceeds the declared bound")
            data = bundle.read(name)  # zipfile verifies CRC before this return.
            if sha(data) != item["sha256"]:
                raise ValueError("Original archived payload differs")

def _readback_records(result, process, receipt, binding):
    if (result["passed"] is not True or result["original_actual_job"] != binding["original_training_job"]
            or result["commit"] != binding["original_training_commit"]
            or result["source_manifest_sha256"] != binding["original_training_source_manifest"]
            or result["all_original_manifests_and_archive_members_passed"] is not True
            or result["complete_return_readbacks"] != 48 or result["original_iterations_extracted"] != 16
            or result["original_trials"] != 48 or result["original_reverse_returns"] != 16
            or result["new_C0_calls"] != 0 or result["new_counterfactual_solves"] != 0
            or result["new_model_calls"] != 0 or process["passed"] is not True or process["errors"]
            or process["captured_runtime_job"] != binding["readback_job"]
            or process["current_runtime_job"] != binding["readback_job"]
            or receipt["passed"] is not True or receipt["errors"]
            or receipt["model_calls"] != 0 or receipt["counterfactual_solves"] != 0
            or receipt["original_training_unchanged"] is not True
            or {k: receipt["archive"][k] for k in ("bytes", "sha256")} != binding["archive"]):
        raise ValueError("The fixed successful original readback contract is incomplete")

def copy_saved_inputs(binding, destination):
    original = Path(binding["readback_root"])
    if original.is_symlink() or str(original.resolve(strict=True)) != binding["readback_root"]:
        raise ValueError("The exact original readback root is required")
    manifest, raw_manifest = full_manifest(original, expected=binding["manifest"]["sha256"])
    if len(raw_manifest) != binding["manifest"]["bytes"] or len(manifest["files"]) != binding["manifest"]["members"]:
        raise ValueError("The complete readback manifest matrix differs")
    receipt_path = original.with_name(original.name + ".RECEIPT.json")
    raw_receipt = receipt_path.read_bytes()
    if len(raw_receipt) != binding["receipt"]["bytes"] or sha(raw_receipt) != binding["receipt"]["sha256"]:
        raise ValueError("The original readback receipt differs")
    receipt = json.loads(raw_receipt)
    archive = original.with_name(original.name + ".original.zip")
    archive_matches(original, archive, manifest["files"], binding["archive"])
    result = json.loads((original / "RESULT.json").read_bytes())
    process = json.loads((original / "PROCESS.json").read_bytes())
    _readback_records(result, process, receipt, binding)
    destination = Path(destination)
    destination.mkdir(exist_ok=False)
    for name, item in binding["selected_members"].items():
        if manifest["files"][name] != item:
            raise ValueError("The fixed selected input has a different original identity")
        copy_file(safe_path(original, name), destination / name, item)
    write(destination / "READBACK_FILE_MANIFEST.original.json", raw_manifest)
    write(destination / "READBACK_RECEIPT.original.json", raw_receipt)
    admission = {"full_original_members_verified": len(manifest["files"]),
        "full_archive_verified": binding["archive"], "selected_files": binding["selected_members"],
        "projection_scope": "five original members plus full manifest and receipt; other original members not copied",
        "actual_original_job_authority": "root already observed original normal h terminal; this code checks bytes"}
    write(destination / "INPUT_ADMISSION.json", encode(admission))
    return admission

def load_saved_inputs(root, binding):
    root = Path(root)
    expected = dict(binding["selected_members"])
    expected["READBACK_FILE_MANIFEST.original.json"] = {k: binding["manifest"][k] for k in ("bytes", "sha256")}
    expected["READBACK_RECEIPT.original.json"] = binding["receipt"]
    check_members(root, expected)
    names = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if names != set(expected) | {"INPUT_ADMISSION.json"}:
        raise ValueError("The exact declared narrow input projection is required")
    originals = json.loads((root / "READBACK_FILE_MANIFEST.original.json").read_bytes())
    for name, item in binding["selected_members"].items():
        if originals["files"][name] != item:
            raise ValueError("Selected member is not the bound readback original")
    receipt = json.loads((root / "READBACK_RECEIPT.original.json").read_bytes())
    result, process = (json.loads((root / name).read_bytes()) for name in ("RESULT.json", "PROCESS.json"))
    _readback_records(result, process, receipt, binding)
    return ([json.loads((root / "policy_inputs" / (label + ".json")).read_bytes()) for label in ("initial", "final")],
            json.loads((root / "policy_inputs" / "FIXED_BASELINE_ORIGINAL.json").read_bytes()))
