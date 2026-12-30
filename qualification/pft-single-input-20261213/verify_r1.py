"""Verify the collected R1 bytes and provenance without rerunning the model."""
import ast
import base64
import hashlib
import json
import zlib
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "evidence"
ARTIFACTS = ROOT / "r1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    return json.loads((ARTIFACTS / name).read_text())


receipt = json.loads((ROOT / "fresh_cloud_public_receipt.json").read_text())
manifest = read("hepta-execution-manifest.json")
results = read("results.json")
selection = read("selection.json")
task = read("task.json")
submitted = read("submitted_source.json")
assert receipt["state"] == "COLLECTED"
assert receipt["outcome"]["compute_succeeded"] is True
assert receipt["provider_observation"]["identity_verified"] is True
assert receipt["provider_observation"]["remote_effect_unknown"] is False
assert manifest["request_id"] == receipt["provider_request_id"]

entries = receipt["artifacts"] + receipt["logs"]
expected_paths = {item["path"] for item in entries}
observed_paths = {str(p.relative_to(ARTIFACTS))
                  for p in ARTIFACTS.rglob("*") if p.is_file()}
assert expected_paths == observed_paths
verified = []
for item in entries:
    path = ARTIFACTS / item["path"]
    assert not path.is_symlink()
    data = path.read_bytes()
    assert len(data) == item["bytes"], item["path"]
    assert sha(data) == item["sha256"], item["path"]
    verified.append(dict(item))
manifest_entries = {i["path"]: i for i in manifest["files"]}
receipt_entries = {i["path"]: i for i in receipt["artifacts"]
                   if i["path"] != "hepta-execution-manifest.json"}
assert manifest_entries == receipt_entries
assert receipt["missing_expected_artifacts"] == []

wrapper = ROOT.parent / "workers" / "r1.py"
assert sha(wrapper.read_bytes()) == receipt["source_sha256"]
constants = {}
for node in ast.parse(wrapper.read_text()).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = node.targets[0]
        if isinstance(target, ast.Name) and target.id in ("SOURCE_B64", "SOURCE_SHA"):
            constants[target.id] = ast.literal_eval(node.value)
payload = zlib.decompress(base64.b64decode(constants["SOURCE_B64"], validate=True))
assert sha(payload) == constants["SOURCE_SHA"] == receipt["payload_sha256"]
assert submitted["archive_sha256"] == sha(payload)
files = json.loads(payload)
assert submitted["files"] == {name: sha(text.encode()) for name, text in files.items()}
for name, digest in results["source_sha256"].items():
    assert submitted["files"][name] == digest
for name, digest in results["fixture_sha256"].items():
    assert submitted["files"]["fixtures/" + name] == digest
assert results["selection_sha256"] == sha((ARTIFACTS / "selection.json").read_bytes())
assert selection["task_sha256"] == sha((ARTIFACTS / "task.json").read_bytes())
assert results["selected"] == selection["selected"]
assert results["calibration"] == selection["calibration"]
assert selection["before_new_test_observations"] is True
for name, digest in selection["candidate_sha256"].items():
    filename = "candidate_" + name.removeprefix("field_") + ".npz"
    assert sha((ARTIFACTS / filename).read_bytes()) == digest

raw_log = read("logs/stdout.log")
assert all(a["time"] <= b["time"] for a, b in zip(raw_log, raw_log[1:]))
stages = []
for entry in raw_log:
    for line in entry.get("data", "").splitlines():
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and "stage" in obj:
            stages.append(obj)
assert all(a["unix_time"] <= b["unix_time"] for a, b in zip(stages, stages[1:]))
frozen = [i for i, row in enumerate(stages) if row["stage"] == "selection_frozen"]
tests = [i for i, row in enumerate(stages)
         if row["stage"] == "generation" and row.get("panel") == "test"]
assert len(frozen) == 1 and tests and frozen[0] < min(tests)
assert stages[frozen[0]]["sha256"] == results["selection_sha256"]
assert selection["frozen_unix"] <= stages[frozen[0]]["unix_time"]
assert stages[-1]["stage"] == "completed"
assert stages[-1]["selected"] == selection["selected"]
provider_times = [datetime.fromisoformat(item["at"]) for item in receipt["events"]]
assert provider_times == sorted(provider_times)

sequence_rows = 0
sequence_answers = 0
rows_to_check = list(results["results"].values())
rows_to_check += [x["generation"] for x in selection["calibration"].values()]
for rows in rows_to_check:
    for row in rows:
        answers = row["answers"]
        goals = task["target_ids"]
        assert len(answers) == row["n"] == len(goals)
        correct = [answer == goal for answer, goal in zip(answers, goals)]
        assert sum(correct) == row["exact_to_eos"]
        first_correct = sum(bool(a) and a[0] == g[0] for a, g in zip(answers, goals))
        assert first_correct == row["first_correct"]
        assert sum(row["intervention_counts"]) == row["intervention_steps"]
        assert sum(not ok and n > 0 for ok, n in zip(correct, row["intervention_counts"])) == row["wrong_with_intervention"]
        sequence_rows += 1
        sequence_answers += len(answers)
for name, report in results["negatives"].items():
    values = report["per_row_max_abs"]
    assert len(values) == report["n"] == len(task["negatives"]["test"])
    assert max(values) == report["all_vocabulary_max_abs"]
    assert sum(v > 0 for v in values) == report["intervention_rows"]

summary = {
    "schema": "hepta-pft-r1-artifact-verification-v1",
    "verified": True,
    "files": verified,
    "verified_file_count": len(verified),
    "verified_total_bytes": sum(x["bytes"] for x in verified),
    "manifest_matches_collection_receipt": True,
    "submitted_payload_matches_frozen_wrapper": True,
    "selection_source_candidate_and_task_hashes_match": True,
    "selection_precedes_test_log_events": True,
    "provider_events_and_runtime_log_timestamps_monotonic": True,
    "generation_rows_recounted": sequence_rows,
    "generated_sequences_recounted": sequence_answers,
    "device": results["environment"]["device"],
    "gpu": results["environment"]["gpu"],
    "observations": results["observations"],
    "qualification": "Hash/provenance and stored-sequence verification; no model rerun and no independent reexecution of unsaved full logit arrays.",
}
(ROOT / "fresh_cloud_artifact_validation.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps({k: v for k, v in summary.items() if k != "files"}, indent=2))
