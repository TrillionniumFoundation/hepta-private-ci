#!/usr/bin/env python3
"""Bind historical qualification source manifests to immutable ec884 blobs."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent / "hepta-private-ci"
REF = "ec8844c4a4e7ad89dd8b26ecf22407c174db07db"
BASE = ROOT / "EC884_ORIGINALS" / "qualification"
result = {"ref": REF, "qualifications": []}
for name in ("neuron_owner_ready_20261208", "direct_neuron_delivery_20261209", "preapproved_neuron_delivery_20261209"):
    manifest = json.loads((BASE / name / "SOURCE_MANIFEST.json").read_text())
    rows = manifest["files"] if isinstance(manifest, dict) else manifest
    out = {"name": name, "files": []}
    for row in rows:
        path = row["path"]
        data = subprocess.check_output(["git", "show", REF + ":" + path], cwd=REPO)
        sha = hashlib.sha256(data).hexdigest()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        expected_blob = row.get("git_blob", row.get("gitblob"))
        out["files"].append({"path": path, "current_git_blob": blob, "manifest_git_blob": expected_blob,
                            "current_sha256": sha, "manifest_sha256": row["sha256"],
                            "exact_final_current_match": sha == row["sha256"] and blob == expected_blob,
                            "as_tested_sha256": row.get("as_tested_sha256", row.get("as_tested")),
                            "current_equals_as_tested_bytes": sha == row.get("as_tested_sha256", row.get("as_tested"))})
    result["qualifications"].append(out)

directory = BASE / "neuron_owner_ready_20261208"
payload_raw = gzip.decompress((directory / "sources/patch-v5.json.gz").read_bytes())
payload = json.loads(payload_raw)
source_manifest = json.loads((directory / "SOURCE_MANIFEST.json").read_text())
expected = {row["path"]: row for row in source_manifest["files"]}
assert len(payload["files"]) == len(expected)
for row in payload["files"]:
    data = base64.b64decode(row["content_base64"], validate=True)
    assert len(data) == row["size"]
    assert hashlib.sha256(data).hexdigest() == row["sha256"] == expected[row["path"]]["as_tested_sha256"]
result["owner_ready_v5_payload"] = {"decoded_sha256": hashlib.sha256(payload_raw).hexdigest(), "files_verified": len(payload["files"]), "source_manifest_exact_as_tested_hash_binding": True}
(ROOT / "SOURCE_QUALIFICATION_BINDING.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({"qualifications": [{"name": q["name"], "files": len(q["files"]), "matches_current_final": sum(r["exact_final_current_match"] for r in q["files"]), "matches_as_tested_bytes": sum(r["current_equals_as_tested_bytes"] for r in q["files"]), "changed_since_qualification": [r["path"] for r in q["files"] if not r["exact_final_current_match"]]} for q in result["qualifications"]], "owner_ready_payload": result["owner_ready_v5_payload"], "result_sha256": hashlib.sha256((ROOT / "SOURCE_QUALIFICATION_BINDING.json").read_bytes()).hexdigest()}, indent=2))
