"""Verify exact restored hashes, then run original checks on an expendable copy."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(restored):
    manifest = json.loads((BASE / "PACKAGE_MANIFEST.json").read_text())
    originals = manifest["original_files"]
    for name, info in originals.items():
        path = restored / name
        if path.stat().st_size != info["bytes"] or sha(path) != info["sha256"]:
            raise RuntimeError("Restored original mismatch: " + name)
    checks = []
    original_manifests = [
        ("evidence_v1/ARTIFACT_MANIFEST.json", "evidence_v1"),
        ("native_probe_execution_v1/evidence_v1/MANIFEST.json", "native_probe_execution_v1/evidence_v1"),
        ("calibration_followup_v1/evidence_v1/MANIFEST.json", "calibration_followup_v1/evidence_v1"),
    ]
    hash_entries = 0
    for path, folder in original_manifests:
        for name, expected in json.loads((restored / path).read_text())["sha256"].items():
            if sha(restored / folder / name) != expected:
                raise RuntimeError("Historical evidence manifest mismatch")
            hash_entries += 1
    with tempfile.TemporaryDirectory(prefix="temporal-original-checks-", dir=restored.parent) as temporary:
        working = Path(temporary) / "study"
        shutil.copytree(restored, working)
        commands = [
            ("original verify_evidence.py", working, [sys.executable, "verify_evidence.py"]),
            ("original native audit_trace.py; saved bytes only", working / "native_probe_execution_v1", [sys.executable, "audit_trace.py"]),
            ("original calibration verify_freezes(); no experiment", working / "calibration_followup_v1", [sys.executable, "-c", "import sys; sys.dont_write_bytecode=True; import json,run_calibration; c=run_calibration.verify_freezes(); print(json.dumps({'status':'PASS','verified_seed_count':len(c['seeds']),'training_runs':0,'native_calls':0}))"]),
        ]
        for label, cwd, argv in commands:
            process = subprocess.run(argv, cwd=cwd, check=False, capture_output=True, text=True)
            checks.append({"check": label, "returncode": process.returncode, "stdout": process.stdout.strip(), "stderr": process.stderr.strip()})
            if process.returncode:
                raise RuntimeError("Original verifier failed: " + label + "\n" + process.stderr)
        changed = [name for name, info in originals.items() if sha(working / name) != info["sha256"]]
        allowed_changes = {"evidence_v1/POSTRUN_CHECKS.json", "evidence_v1/ARTIFACT_MANIFEST.json"}
        if not set(changed) <= allowed_changes:
            raise RuntimeError("Original checks unexpectedly changed scientific/source bytes: " + repr(changed))
    for name, info in originals.items():
        if sha(restored / name) != info["sha256"]:
            raise RuntimeError("Pristine restored snapshot changed")
    return {
        "status": "PASS", "restored_directory": str(restored),
        "original_files_sha256_verified": len(originals),
        "historical_evidence_manifest_entries_verified": hash_entries,
        "original_checks": checks,
        "verifier_copy_metadata_rewritten": changed,
        "pristine_snapshot_unchanged": True,
        "scientific_bytes_changed": 0, "new_training_runs": 0, "new_native_calls": 0,
        "explanation": "The original verify_evidence.py updates its own post-check receipt and artifact manifest; it ran only on a disposable copy, preserving the byte-identical restored snapshot.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--restored", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if args.report.exists():
        raise SystemExit("Refusing to replace an existing validation report")
    result = main(args.restored.resolve())
    args.report.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result, ensure_ascii=False))
