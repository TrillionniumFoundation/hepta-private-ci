import collections
import hashlib
import json
import pathlib

base = pathlib.Path("/tmp/rsi_root_qualification_review_v10")
remote = json.loads((base / "remote_originals.json").read_text())
lock = json.loads(remote["lock"])
n = base / "native_zip/native-workflow-hosted-attempt1"
sha = lambda b: hashlib.sha256(b).hexdigest()
def read(path):
    return json.loads(path.read_text())
def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}
def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

manifest = read(n / "ARTIFACTS.json")
for name, expected in manifest["files"].items():
    assert identity(n / name) == expected, name
groups = ["AUTHORITY", "LEGACY_INPUTS", "LEGACY_RUNTIME", "NEW_SOURCE", "POINT", "REPOSITORY", "RUNTIME"]
for group in groups:
    assert (n / (group + "_BEFORE.json")).read_bytes() == (n / (group + "_AFTER.json")).read_bytes(), group
for group, field in [("NEW_SOURCE", "repository_files"), ("LEGACY_INPUTS", "legacy_files"), ("POINT", "point_files"), ("RUNTIME", "runtime_files")]:
    current = read(n / (group + "_BEFORE.json"))
    assert not current["errors"], group
    assert current["files"] == lock[field], group
for path, expected in lock["runtime_files"].items():
    assert identity(n / "runtime" / path) == expected, path
repo = read(n / "REPOSITORY_BEFORE.json")
assert repo["head"] == "f4b0be763390e7db7b066b75e85a13afbf5b29df"
assert repo["tree"] == "6e39afef568c79c3a9080fcf83169181331de333"
assert repo["dirty"] == ""
assert repo["manifest_blob"] == git_blob(remote["lock"].encode())
assert repo["manifest"] == {"bytes": len(remote["lock"].encode()), "sha256": sha(remote["lock"].encode())}
run = json.loads(remote["run_api"])
assert (run["head_sha"], run["conclusion"], run["run_attempt"]) == (repo["head"], "success", 1)
artifact = next(x for x in json.loads(remote["artifacts_api"])["artifacts"] if x["id"] == 18452471750)
assert (artifact["size_in_bytes"], artifact["digest"]) == (72482, "sha256:0c440865a1f41e301f8c686fdf225a2a40fdfd31ab498af303ed80f30264c5cd")
result = read(n / "qualification/RESULT.json")
process = read(n / "PROCESS.json")
assert result["success"] and result["tests"] == 9 and not result["failures"] and not result["errors"] and not result["skipped"]
assert process["exit_code"] == 0 and not process["timed_out"]
trace = [json.loads(line) for line in (n / "qualification/TRACE.jsonl").read_text().splitlines()]
begins = {row["test"]: row for row in trace if row["kind"] == "case_begin"}
ends = [row for row in trace if row["kind"] == "case_end"]
assert len(begins) == len(ends) == 9 and len(trace) == 46
totals = collections.Counter()
for row in ends:
    start = begins[row["test"]]
    assert {k: row["counts"][k] - start["counts"][k] for k in row["counts"]} == row["delta"]
    totals.update(row["delta"])
assert dict(totals) == result["counts"] == lock["expected_counts"] == result["expected_counts"]

c = base / "compute_zip"
before = read(c / "BEFORE.json")
after = read(c / "AFTER.json")
frozen = read(c / "FROZEN_INPUTS.json")
assert before == after
assert before["source"] == frozen["source"] and before["runtime"] == frozen["runtime"]
assert len(before["source"]["files"]) == 15 and len(before["source"]["actual_imported_source_paths"]) == 14
for row in before["source"]["files"]:
    raw = (c / "source" / row["path"]).read_bytes()
    assert len(raw) == row["bytes"] and sha(raw) == row["sha256"] and git_blob(raw) == row["git_blob"], row["path"]
expected = {x["path"]: x["git_blob"] for x in read(c / "EXPECTED_SOURCE.json")}
assert expected == {x["path"]: x["git_blob"] for x in before["source"]["files"]}
compute = read(c / "RESULT.json")
assert compute["successful"] and compute["tests_run"] == 7
assert compute["errors"] == compute["failures"] == compute["skipped"] == 0
assert compute["native_calls"] == 0
assert compute["counts"]["numeric.forward"] == compute["counts"]["Model.step.original"] == 19
assert compute["counts"]["Model.point.python"] == 5 and len(compute["injections"]) == 4
reservations = [x for x in compute["events"] if x["kind"] == "admission_return"]
assert len(reservations) == 18 and sum(x["reserved_neural_calls"] for x in reservations) == 35
counts = collections.Counter(x["action"] for x in reservations)
assert dict(counts) == {"construct": 7, "observe": 6, "feedback": 5}
execution = read(c / "EXECUTION.json")
assert execution["exit_code"] == 0 and not execution["timeout"]
for name, expected_id in execution["logs"].items():
    assert identity(c / name) == expected_id
review = {
    "schema": "hepta.root.original-readback.v1",
    "operation": "read existing evidence only; no model imports, forward calls, test reruns or new qualification",
    "native": {"evidence_commit": "7611b894a564bd1c969460907e9b769b29ec61fc", "actual_head": repo["head"], "actual_tree": repo["tree"], "run_id": run["id"], "run_attempt": 1, "artifact_id": artifact["id"], "artifact_members": 34, "manifest_files_checked": len(manifest["files"]), "before_after_groups": groups, "repository_inputs": 32, "legacy_inputs": 23, "point_inputs": 22, "runtime_sources_checked": 11, "trace_rows": len(trace), "tests": 9, "counts": dict(totals), "process": process, "result_identity": identity(n / "qualification/RESULT.json"), "trace_identity": identity(n / "qualification/TRACE.jsonl")},
    "compute": {"tested_commit": before["runtime"]["candidate_commit"], "evidence_commit": "d7d27d867ecd4dfff7f037ebe0027ad8f1827796", "artifact_members": 27, "source_files_checked": 15, "tests": 7, "numeric_forwards": 19, "python_dual_axis_point_readouts": 5, "fault_injections": 4, "reservations": len(reservations), "reserved_neural_calls": 35, "reservation_by_kind": dict(counts), "budget_errors": [x["message"] for x in compute["exceptions"] if x["type"] == "BudgetError"], "source_before_after_equal": True, "sqlite_snapshot_retained": False, "result_identity": identity(c / "RESULT.json")},
    "boundaries": ["native source is the pre-budget Workflow; compute budget evidence is numeric, not combined native", "compute final formatting changes are reviewed separately; no test rerun after formatting", "SQLite transaction effects are asserted by tests; no independent raw SQLite snapshot was retained", "no device, GPU, new native compilation, cross-process workflow recovery or general RSI qualification"],
}
out = pathlib.Path("/workspace/scratch/26aed7e827ca/rsi_root_qualification_review_v10")
out.mkdir(exist_ok=True)
(out / "ROOT_READBACK_REVIEW.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"status": "passed", "native_tests": 9, "compute_tests": 7, "native_trace_rows": 46, "native_manifest_files": 31, "compute_source_files": 15, "receipt": str(out / "ROOT_READBACK_REVIEW.json"), "receipt_sha256": sha((out / "ROOT_READBACK_REVIEW.json").read_bytes())}))
