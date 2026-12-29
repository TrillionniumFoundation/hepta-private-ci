"""Read-only evidence checks under ordinary Python and Python -O."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(root, output):
    relative = Path("research/cell_rsi_audit_20261228/native_memory_refinement")
    manifest_path = relative / "PUBLIC_FILES.json"
    manifest_bytes = (root / manifest_path).read_bytes()
    manifest = json.loads(manifest_bytes)
    verifier = Path("tools/cells/native_memory_refinement_20261228/verify_bundle.py")
    output.mkdir(parents=True, exist_ok=False)
    results = []
    with tempfile.TemporaryDirectory(prefix="hepta-nmref-verifier-check-") as work:
        isolated = Path(work)
        for entry in manifest["files"]:
            path = Path(entry["path"])
            if path.is_absolute() or ".." in path.parts or "private" in path.parts:
                raise ValueError("Invalid public manifest path")
            target = isolated / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / path, target)
        shutil.copyfile(root / manifest_path, isolated / manifest_path)
        query = isolated / relative / "candidate_2/queries/04-core_to_final_image_return_abort_and_caller_bytes.smt2"
        original = query.read_bytes()
        for tampered in (False, True):
            if tampered:
                changed = bytearray(original)
                changed[0] ^= 1
                query.write_bytes(changed)
            for optimized in (False, True):
                name = ("tampered" if tampered else "clean") + ("_optimized" if optimized else "_normal")
                command = [sys.executable] + (["-O"] if optimized else [])
                command += [str(isolated / verifier), "--root", str(isolated), "--check-manifest"]
                process = subprocess.run(command, capture_output=True, timeout=30, check=False)
                passed = process.returncode == 0 and json.loads(process.stdout)["ok"] is True
                rejected = process.returncode != 0 and b"ValueError: Evidence requirement 11 failed" in process.stderr
                if (tampered and not rejected) or (not tampered and not passed):
                    raise RuntimeError("Unexpected validation result: " + name)
                public_stderr = process.stderr.replace(str(isolated).encode(), b"<isolated-checkout>")
                (output / (name + ".stdout.txt")).write_bytes(process.stdout)
                (output / (name + ".stderr.txt")).write_bytes(public_stderr)
                results.append({"case": name, "optimized": optimized, "tampered": tampered,
                    "returncode": process.returncode, "ok_reported": passed,
                    "explicit_integrity_rejection": rejected,
                    "stdout_sha256": digest(process.stdout),
                    "stderr_original_sha256": digest(process.stderr),
                    "stderr_public_sha256": digest(public_stderr),
                    "stderr_redaction": "isolated temporary directory only"})
        mutation = {"path": str(query.relative_to(isolated)), "changed_bytes": 1,
                    "operation": "toggle the least-significant bit of byte 0",
                    "original_sha256": digest(original), "modified_sha256": digest(query.read_bytes())}
    result = {"schema": "hepta.research.verifier-modes-check.v1", "ok": True,
        "verifier_sha256": digest((root / verifier).read_bytes()),
        "input_public_manifest_sha256": digest(manifest_bytes), "cases": results,
        "mutation": mutation, "new_native_calls": 0, "new_solver_calls": 0,
        "new_training_or_scientific_samples": 0,
        "original_evidence_modified": False}
    (output / "RESULT.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.root.resolve(), args.output.resolve())
