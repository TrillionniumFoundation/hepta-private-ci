"""Same-source success gate; root separately observes authoritative h exit0."""
import json
from pathlib import Path
import resource
from sp_admission import archive_matches, full_manifest
from sp_contract import ROLE_LIMITS, AS_LIMIT, FILE_LIMIT, NOFILE, EXPECTED
from sp_io import check_members, file_sha
from sp_journal import read_journal

def verify_inner(root, role, identity):
    root = Path(root)
    mf, _ = full_manifest(root)
    if (root / "FAILURE.json").exists():
        raise ValueError("A failure prefix cannot be a successful science input")
    admission = json.loads((root / "ADMISSION.json").read_bytes())
    process = json.loads((root / "PROCESS.json").read_bytes())
    result = json.loads((root / "RESULT.json").read_bytes())
    close = json.loads((root / "JOURNAL_CLOSE.json").read_bytes())
    for record in (admission, process, result):
        for key in ("role", "source_manifest_sha256", "executor_manifest_sha256", "commit"):
            expected = role if key == "role" else identity[key]
            if record.get(key) != expected:
                raise ValueError("Successful role/source/executor/publication identity differs")
    if (process["status"] != "PASSED" or process["error"] is not None
            or process["finalization_errors"] or close["status"] != "PASSED" or close["errors"]
            or result["passed"] is not True or process["captured_runtime_job"] != process["current_runtime_job"]
            or admission["runtime_job"] != process["captured_runtime_job"]):
        raise ValueError("Process, closure, and successful result must agree")
    limits = {str(resource.RLIMIT_CPU): ROLE_LIMITS[role]["cpu"],
              str(resource.RLIMIT_AS): [AS_LIMIT, AS_LIMIT],
              str(resource.RLIMIT_FSIZE): [FILE_LIMIT, FILE_LIMIT],
              str(resource.RLIMIT_NOFILE): [NOFILE, NOFILE]}
    if admission["requested_limits"] != limits or admission["actual_limits"] != limits or len(admission["affinity"]) != 1:
        raise ValueError("Actual child resource limits differ")
    records, last = read_journal(root / "journal")
    if (len(records) < 2 or len(records) != close["events"] or last != close["last_sha256"]
            or records[-1]["tag"] != "journal_close"
            or records[-1]["data"]["status"] != "PASSED"
            or records[-2]["tag"] != "role_passed"):
        raise ValueError("The complete successful journal terminal differs")
    before = [x["data"] for x in records if x["tag"] == "before_call"]
    returned = [x["data"] for x in records if x["tag"] == "returned_call"]
    if ([x["id"] for x in before] != list(range(len(before)))
            or [x["id"] for x in returned] != list(range(len(before)))
            or any(x["name"] != y["name"] for x, y in zip(before, returned))
            or any(x["tag"] == "call_failure" for x in records)):
        raise ValueError("The actual call/return journal is incomplete")
    for name, counts in close["calls"].items():
        observed = sum(x["name"] == name for x in returned)
        if counts != {"attempted": observed, "returned": observed, "retained": observed}:
            raise ValueError("Observed complete returns disagree with reported counts")
    if role == "qualify":
        if (result["pure_case_groups"] != 16 or len(result["cases"]) != 16
                or not all(x["passed"] is True for x in result["cases"])
                or result["input_refusals"] != 10 or result["synthetic_callback_returns"] != 1
                or any(result[k] != 0 for k in ("actual_coefficient_map_calls",
                    "actual_implicit_bernoulli_calls", "model_calls", "original_data_reads"))
                or any(any(row.values()) for row in close["calls"].values())):
            raise ValueError("The same-source fixed pure qualification is incomplete")
    elif role == "diagnose":
        if (result["context_policy_returns"] != 1052 or len(result["snapshots"]) != 2
                or sum(x["tag"] == "returned_context_policy" for x in records) != 1052
                or result["actual_calls"] != close["calls"]):
            raise ValueError("Complete saved-generator diagnosis is absent")
        for name in ("coefficient_map", "implicit_bernoulli"):
            count = EXPECTED[name]
            if close["calls"][name] != {"attempted": count, "returned": count, "retained": count}:
                raise ValueError("A declared numerical matrix is incomplete")
        if any(close["calls"]["pure_callback"].values()):
            raise ValueError("A pure mock cannot replace a diagnostic operator")
        for snapshot in result["snapshots"]:
            if len(snapshot["menu"]) != 245 or snapshot["consistency"]["maximum_absolute_error"] > 1e-12:
                raise ValueError("Original-policy consistency or fixed finite menu failed")
    else:
        raise ValueError("Unknown role")
    return {"manifest": mf, "admission": admission, "process": process, "result": result, "close": close}

def verify_outer(root, role, identity, expected_manifest):
    root = Path(root)
    mf, _ = full_manifest(root, expected=expected_manifest)
    receipt_path = root.with_name(root.name + ".RECEIPT.json")
    receipt = json.loads(receipt_path.read_bytes())
    execution = json.loads((root / "EXECUTION.json").read_bytes())
    outer_admission = json.loads((root / "ADMISSION.json").read_bytes())
    if (receipt["passed"] is not True or receipt["errors"] or receipt["role"] != role
            or execution["child_status"] != "exited" or execution["child_exit_code"] != 0
            or receipt["child_status"] != "exited" or receipt["child_exit_code"] != 0
            or execution["errors_before_finalization"] or execution["captured_runtime_job"] != execution["current_runtime_job"]
            or outer_admission["captured_runtime_job"] != execution["captured_runtime_job"]
            or receipt["archive"] is None):
        raise ValueError("The outer qualification did not finish successfully")
    for key in ("source_manifest_sha256", "executor_manifest_sha256", "commit"):
        if outer_admission[key] != identity[key]:
            raise ValueError("The outer successful identity differs")
    archive = root.with_name(root.name + ".original.zip")
    archive_matches(root, archive, mf["files"], receipt["archive"])
    source = root / "source_snapshot"
    if file_sha(source / "SOURCE_MANIFEST.json") != identity["source_manifest_sha256"]:
        raise ValueError("The full successful source snapshot differs")
    check_members(source, json.loads((source / "SOURCE_MANIFEST.json").read_bytes())["files"])
    if file_sha(source / "execution" / "EXECUTOR_MANIFEST.json") != identity["executor_manifest_sha256"]:
        raise ValueError("The actual successful supervisor snapshot differs")
    check_members(source / "execution", json.loads((source / "execution" / "EXECUTOR_MANIFEST.json").read_bytes())["files"])
    checked = verify_inner(root / "science", role, identity)
    checked["outer_manifest"] = mf
    checked["receipt"] = receipt
    return checked
