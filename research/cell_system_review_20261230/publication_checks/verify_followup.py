#!/usr/bin/env python3
"""Check retained bytes and tested source without rerunning experiments."""

import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile


ROOT = Path(__file__).resolve().parents[3]
AUDIT = ROOT / "research/cell_system_review_20261230"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    output = Path(sys.argv[1])
    if output.exists():
        raise ValueError("Output exists; preserve the previous verification")
    names = [
        "flow_gain_validation/MANIFEST.json",
        "parameter_gain_validation/MANIFEST.json",
        "checkpoint_gain_profile/MANIFEST.json",
        "typed_worker_integration/validation/MANIFEST.json",
        "objective_handoff_integration/validation/MANIFEST.json",
        "numeric_head_integration/validation/MANIFEST.json",
        "numeric_head_integration/final_validation/MANIFEST.json",
    ]
    manifests = []
    for name in names:
        path = AUDIT / name
        data = json.loads(path.read_bytes())
        entries = data.get("artifacts", data.get("files"))
        for item in entries:
            if "stored_sha256" in item:
                local = path.parent / item.get("stored_name", item.get("file"))
                value = local.read_bytes()
                assert len(value) == item["stored_bytes"] and sha(value) == item["stored_sha256"], local
                encoding = item.get("compression", item.get("encoding"))
                if encoding in {"gzip", "gzip-mtime-0"}:
                    raw = gzip.decompress(value)
                elif encoding in {"none", "identity"}:
                    raw = value
                else:
                    raise ValueError(f"Unknown retained encoding: {encoding}")
                assert len(raw) == item["raw_bytes"] and sha(raw) == item["raw_sha256"], local
            else:
                base = AUDIT if name.startswith("flow_gain_validation/") else path.parent
                local = base / item["path"]
                value = local.read_bytes()
                assert len(value) == item["bytes"] and sha(value) == item["sha256"], local
        manifests.append({"path": name, "sha256": sha(path.read_bytes()), "entries": len(entries)})
    phase = json.loads((AUDIT / "numeric_head_integration/validation/PHASE4_VALIDATION_V1.json").read_bytes())
    identities = phase["source_sha256"] | phase["workspace_configuration_sha256"]
    for name, digest in identities.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    archive = AUDIT / "numeric_head_integration/validation/TESTED_SOURCE.tar.gz"
    with tarfile.open(archive, "r:gz") as saved:
        files = [item for item in saved.getmembers() if item.isfile()]
        assert {item.name for item in files} == set(phase["source_sha256"])
        for item in files:
            assert saved.extractfile(item).read() == (ROOT / item.name).read_bytes(), item.name
    final = json.loads((AUDIT / "numeric_head_integration/final_validation/FINAL_SOURCE_RECONCILIATION.json").read_bytes())
    assert final["final_source_sha256"] == phase["source_sha256"]
    assert final["workspace_configuration_sha256"] == phase["workspace_configuration_sha256"]
    parsed = list(AUDIT.rglob("*.json"))
    for path in parsed:
        json.loads(path.read_bytes())
    private = [str(path.relative_to(AUDIT)) for path in AUDIT.rglob("*") if path.is_file()
               and path.suffix in {".npz", ".npy", ".pt", ".pth", ".safetensors"}]
    assert not private, private
    result = {
        "schema": "hepta.cell.followup-retained-verification.v1", "status": "passed",
        "candidate": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "verifier_sha256": sha(Path(__file__).read_bytes()), "manifests": manifests,
        "tested_source_files": len(phase["source_sha256"]),
        "unchanged_configuration_files": len(phase["workspace_configuration_sha256"]),
        "tested_archive_members_identical": len(files), "json_files_parsed": len(parsed),
        "raw_parameter_files": private, "tests_or_models_rerun": 0,
        "scope": "Retained bytes, gzip identities, source/configuration, source archive and JSON syntax",
    }
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": "passed", "manifests": len(names), "source_files": len(files), "json_files": len(parsed)}))


if __name__ == "__main__":
    main()
