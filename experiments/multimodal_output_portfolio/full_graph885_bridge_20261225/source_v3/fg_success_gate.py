"""Same-source success admission; actual outer process authority remains with root."""
import json
import resource
from pathlib import Path
import zipfile
from fg_stage_io import check_members, file_sha, sha

def verify_inner(root, expected):
    root = Path(root).resolve(strict=True)
    mf_raw = (root / "FILE_MANIFEST.json").read_bytes()
    if sha(mf_raw) != expected["qualification_manifest_sha256"]:
        raise ValueError("Qualification prefix manifest differs")
    mf = json.loads(mf_raw)
    if mf["errors"] or (root / "science" / "FAILURE.json").exists():
        raise ValueError("Qualification has failure or finalization errors")
    check_members(root, mf["files"])
    actual_files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if actual_files != set(mf["files"]) | {"FILE_MANIFEST.json"}:
        raise ValueError("Qualification member set is not complete")
    admission = json.loads((root / "ADMISSION.json").read_bytes())
    execution = json.loads((root / "EXECUTION.json").read_bytes())
    child = json.loads((root / "CHILD_ADMISSION.json").read_bytes())
    process = json.loads((root / "science" / "PROCESS.json").read_bytes())
    summary = json.loads((root / "science" / "RESULT.json").read_bytes())
    close = json.loads((root / "science" / "JOURNAL_CLOSE.json").read_bytes())
    science_manifest = json.loads((root / "science" / "FILE_MANIFEST.json").read_bytes())
    if science_manifest["finalization_errors"]:
        raise ValueError("Qualification science manifest records finalization failure")
    check_members(root / "science", science_manifest["files"])
    retention = json.loads((root / "RETENTION_QUALIFICATION.json").read_bytes())
    if (retention["passed"] is not True or retention["case_groups"] != 10
            or len(retention["cases"]) != 10 or not all(x["passed"] is True for x in retention["cases"])
            or any(retention[key] != 0 for key in ("model_calls", "physics_calls", "optimizer_calls", "old_array_reads"))
            or retention["storage_format"] != 3
            or (root / "retention_qualification" / "RESULT.json").read_bytes()
                != (root / "RETENTION_QUALIFICATION.json").read_bytes()):
        raise ValueError("Same-source pure storage gate incomplete")
    original_source = root / "source_snapshot"
    check_members(original_source, json.loads((original_source / "SOURCE_MANIFEST.json").read_bytes())["files"])
    binding = json.loads((original_source / "UPSTREAM_BINDING.json").read_bytes())
    check_members(original_source / "closure", {item["closure_path"]: item for item in binding["closure_members"]})
    wanted_limits = {str(resource.RLIMIT_CPU): [85, 90], str(resource.RLIMIT_AS): [3 << 30, 3 << 30],
        str(resource.RLIMIT_FSIZE): [64 << 20, 64 << 20], str(resource.RLIMIT_NOFILE): [64, 64]}
    if child["actual_limits"] != wanted_limits or child["requested_limits"] != wanted_limits or len(child["affinity"]) != 1:
        raise ValueError("Qualification actual resource profile differs")
    for row in (admission, child, process):
        if (row["role"] != "qualify"
                or row["source_manifest_sha256"] != expected["source_manifest_sha256"]
                or row["environment_sha256"] != expected["environment_sha256"]):
            raise ValueError("Qualification role/source/environment differs")
    if (admission["executor_manifest_sha256"] != expected["executor_manifest_sha256"]
            or admission["commit"] != expected["commit"]
            or execution["child_status"] != "exited" or execution["child_exit_code"] != 0
            or execution["errors_before_finalization"]
            or execution["captured_runtime_job"] != execution["current_runtime_job"]
            or child["runtime_job"] != admission["captured_runtime_job"]
            or process["status"] != "PASSED" or process["error"] is not None
            or process["finalization_errors"]
            or summary["passed"] is not True or summary["full_graphs"] != 43
            or summary["fd_comparisons"] != 36 or summary["parameter_refusals"] != 6
            or summary["pure_mock_assessments"] != 90 or len(summary["pure_control_cases"]) != 3
            or summary["scientific_fit_iterations"] != 0):
        raise ValueError("Qualification did not finish the complete fixed gate")
    expected_counts = {"encoder_prepare": 44, "initial_state": 44,
        "qvi_step": 13760, "qvi_reverse_segment": 60, "initial_reverse": 3, "actor": 903}
    if summary["expected_operator_calls"] != expected_counts:
        raise ValueError("Qualification expected matrix differs")
    for name, count in expected_counts.items():
        observed = summary["observed_operator_counts"][name]
        if (observed["attempted"] != count or observed["completed"] != count
                or observed["attempted_examples"] != 2 * count or observed["completed_examples"] != 2 * count):
            raise ValueError("Qualification operator count incomplete")
    if (close["complete"] is not True or close["last_tag"] != "qualification_passed"
            or close["source_manifest_sha256"] != expected["source_manifest_sha256"]):
        raise ValueError("Qualification journal was not successfully closed")
    event_paths = sorted((root / "science" / "events").glob("*.json"))
    if (close["event_files"] != len(event_paths) or not event_paths
            or close["last_event"] != event_paths[-1].name
            or [p.name for p in event_paths] != [f"{i:07d}.json" for i in range(1, len(event_paths) + 1)]):
        raise ValueError("Qualification event prefix is incomplete")
    last_path = root / "science" / "events" / close["last_event"]
    last_raw = last_path.read_bytes()
    if sha(last_raw) != close["last_event_sha256"] or json.loads(last_raw)["tag"] != close["last_tag"]:
        raise ValueError("Qualification terminal journal identity differs")
    if (file_sha(root / "source_snapshot" / "SOURCE_MANIFEST.json") != expected["source_manifest_sha256"]
            or file_sha(root / "ENVIRONMENT_LOCK.json") != expected["environment_sha256"]):
        raise ValueError("Qualification full source/environment snapshot differs")
    return mf, summary

def verify_outer(root, expected, receipt_path, receipt_sha, archive_path):
    root, receipt_path, archive_path = Path(root), Path(receipt_path), Path(archive_path)
    raw = receipt_path.read_bytes()
    if sha(raw) != receipt_sha:
        raise ValueError("Root-authorized outer receipt identity differs")
    receipt = json.loads(raw)
    if (receipt["passed"] is not True or receipt["errors"]
            or receipt["child_status"] != "exited" or receipt["child_exit_code"] != 0
            or receipt["role"] != "qualify" or receipt["archive"] is None):
        raise ValueError("Qualification outer finalization did not pass")
    archive = receipt["archive"]
    if (archive_path.is_symlink() or archive_path.stat().st_size != archive["bytes"]
            or archive["bytes"] > (1 << 30) or file_sha(archive_path) != archive["sha256"]):
        raise ValueError("Complete qualification archive differs")
    mf, summary = verify_inner(root, expected)
    expected_members = set(mf["files"]) | {"FILE_MANIFEST.json"}
    with zipfile.ZipFile(archive_path) as bundle:
        if (len(bundle.infolist()) != len(expected_members) or set(bundle.namelist()) != expected_members
                or bundle.testzip() is not None):
            raise ValueError("Qualification archive member/CRC gate failed")
    # Consistency of retained material is not authenticity of an h-process terminal.
    # Root must observe the original actual outer exit0 before authorizing training.
    return mf, summary
