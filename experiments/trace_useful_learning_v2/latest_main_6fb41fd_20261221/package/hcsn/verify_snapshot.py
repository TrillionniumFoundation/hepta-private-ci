#!/usr/bin/env python3
"""Read-only identity checks on saved source text. Never imports experimental code."""
from pathlib import Path
import hashlib
import json

if not __debug__:
    raise RuntimeError("optimized Python is not a verification mode")

ROOT = Path(__file__).resolve().parent
def sha256(data):
    return hashlib.sha256(data).hexdigest()
def write_json(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
def read_snapshot(path):
    return json.loads((ROOT / "snapshots" / path).read_text())

metadata = json.loads((ROOT / "RETRIEVAL.json").read_text())
rows = []
for entry in metadata["files"]:
    data = (ROOT / entry["snapshot"]).read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    if blob != entry["declared_git_blob"]:
        raise RuntimeError("Git blob mismatch: " + entry["path"])
    rows.append(dict(entry, bytes=len(data), sha256=sha256(data), git_blob=blob))
actual = {row["path"]: row for row in rows}
write_json("SOURCE_MANIFEST.json", {
    "schema": "hepta.hcsn.readonly.source-manifest.v1",
    "repository": metadata["repository"], "ref": metadata["ref"],
    "exact_snapshot_files": len(rows), "total_snapshot_bytes": sum(x["bytes"] for x in rows),
    "all_declared_git_blobs_match": True, "files": rows,
})
protocol_rows = []
for protocol, field in [
    ("tools/hcsn/reachable_inverse_20261221/PROTOCOL.json", "v2_sources"),
    ("tools/hcsn/feedback_edit_20261221/PROTOCOL.json", "sealed_sources"),
]:
    document = read_snapshot(protocol)
    for path, expected in document[field].items():
        if path not in actual:
            raise RuntimeError("Missing a source required to check a sealed pin: " + path)
        observed = actual[path]["sha256"]
        protocol_rows.append({
            "protocol": protocol, "field": field, "path": path,
            "expected_sha256": expected, "snapshot_sha256": observed,
            "snapshot_bytes": actual[path]["bytes"], "matches": observed == expected,
        })
historical_rows = []
for execution in [
    "tools/hcsn/inverse_force_20261221/EXECUTION.json",
    "tools/hcsn/reachable_inverse_20261221/EXECUTION.json",
    "tools/hcsn/feedback_edit_20261221/EXECUTION.json",
    "tools/hcsn/qvi_sensitivity_20261221/TRAINING_EXECUTION.json",
]:
    document = read_snapshot(execution)
    for original in document["input_manifest"]:
        path = original["path"]
        if path in actual:
            historical_rows.append({
                "execution": execution, "path": path,
                "execution_sha256": original["sha256"],
                "snapshot_sha256": actual[path]["sha256"],
                "execution_bytes": original.get("size", original.get("bytes")),
                "snapshot_bytes": actual[path]["bytes"],
                "matches": original["sha256"] == actual[path]["sha256"],
            })
mismatches = [x for x in protocol_rows if not x["matches"]]
write_json("SOURCE_BINDING_CHECK.json", {
    "schema": "hepta.hcsn.readonly.source-binding.v1",
    "ref": metadata["ref"],
    "scope": "Recomputed content identity only; no experimental source imported or executed, no owner or worker started.",
    "sealed_source_checks": len(protocol_rows),
    "sealed_source_mismatches": mismatches,
    "sealed_source_rows": protocol_rows,
    "historical_execution_source_rows": historical_rows,
    "historical_scope": "A current snapshot differing from an executed input is not evidence that the historical execution failed. Format-only equivalence was not assumed or re-proved.",
    "finding": "Both v3 and v4 pin training_common.rs to SHA 701577d4..., while main@6fb contains SHA b23015a2.... Their unchanged owners reject this mismatch before model work. This is a checkout-to-protocol reproduction mismatch, not a new failed training run.",
})
write_json("SNAPSHOT_VERIFICATION.json", {
    "schema": "hepta.hcsn.readonly.snapshot-verification.v1",
    "passed": True, "snapshot_files": len(rows),
    "all_git_blobs_recomputed_and_equal": True,
    "source_manifest_sha256": sha256((ROOT / "SOURCE_MANIFEST.json").read_bytes()),
    "source_binding_sha256": sha256((ROOT / "SOURCE_BINDING_CHECK.json").read_bytes()),
    "verifier_sha256": sha256(Path(__file__).read_bytes()),
    "model_runs": 0, "solver_runs": 0, "compiler_runs": 0,
    "sealed_source_mismatches": len(mismatches),
    "passed_meaning": "Snapshot content identities agree with fetched immutable Git blobs. It is not a claim that all experiment reproduction gates pass.",
})
print(json.dumps({
    "snapshot_files": len(rows), "snapshot_bytes": sum(x["bytes"] for x in rows),
    "git_blob_mismatches": 0, "sealed_source_checks": len(protocol_rows),
    "sealed_source_mismatches": mismatches,
    "historical_nonmatching_source_paths": sorted(set(x["path"] for x in historical_rows if not x["matches"])),
}, ensure_ascii=False, indent=2))
