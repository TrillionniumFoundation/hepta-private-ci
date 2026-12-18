"""Verify deliverable structure and selected current frozen source bindings.

This does not rerun scientific experiments, prove theorems, execute imported
historical code, or convert a recorded quality failure into a success.
"""

import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile


ROOT = Path(__file__).resolve().parent
CURRENT_MANIFESTS = [
    "learning/event_time_payload_manifest_v1.json",
    "learning/smooth_adam_repair_payload_manifest_v1.json",
    "learning/smooth_identification_payload_manifest_v1.json",
    "learning/stage_operator_payload_manifest_v1.json",
    "learning/smooth_receiver_payload_manifest_v1.json",
]


def strict_json(data):
    def reject(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(data, parse_constant=reject)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verification-output", required=True, type=Path)
    parser.add_argument("--manifest-output", required=True, type=Path)
    args = parser.parse_args()
    outputs = {args.verification_output.resolve(), args.manifest_output.resolve()}
    if len(outputs) != 2 or any(path.exists() for path in outputs):
        raise FileExistsError("provide two distinct unused output paths")
    counts, errors, rows, checked_bindings = Counter(), [], [], []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.resolve() in outputs or "__pycache__" in path.parts:
            continue
        if path.suffix in {".pyc", ".pyo"}:
            continue
        relative = str(path.relative_to(ROOT))
        raw = path.read_bytes()
        rows.append({"path": relative, "bytes": len(raw),
                     "sha256": hashlib.sha256(raw).hexdigest()})
        try:
            if path.suffix == ".py":
                ast.parse(raw.decode(), filename=relative)
                counts["python_syntax"] += 1
            elif path.suffix == ".json":
                strict_json(raw)
                counts["json_documents"] += 1
            elif path.suffix == ".jsonl":
                for line in raw.decode().splitlines():
                    if line.strip():
                        strict_json(line)
                        counts["jsonl_records"] += 1
            elif path.name.endswith(".json.gz"):
                strict_json(gzip.decompress(raw))
                counts["compressed_json"] += 1
            elif path.suffix == ".npz":
                with zipfile.ZipFile(path) as archive:
                    if archive.testzip() is not None:
                        raise ValueError("NPZ member CRC mismatch")
                counts["npz_containers"] += 1
            if path.suffix == ".md" and "historical_sources" not in path.parts:
                for target in re.findall(r"\]\(([^)]+)\)", raw.decode()):
                    if target.startswith(("https://", "http://", "#", "mailto:")):
                        continue
                    target = target.split("#")[0]
                    if not target:
                        continue
                    if not (path.parent / target).exists():
                        errors.append({"path": relative, "missing_local_link": target})
                    counts["local_document_links"] += 1
        except Exception as exc:
            errors.append({"path": relative, "error": str(exc)})
    for manifest_path in CURRENT_MANIFESTS:
        manifest = strict_json((ROOT / manifest_path).read_bytes())
        bindings = manifest["files_sha256"]
        for target, expected in bindings.items():
            actual = hashlib.sha256((ROOT / target).read_bytes()).hexdigest()
            if actual != expected:
                errors.append({"manifest": manifest_path, "target": target,
                               "expected": expected, "actual": actual})
        checked_bindings.append({"manifest": manifest_path, "file_bindings": len(bindings)})
        counts["current_frozen_source_bindings"] += len(bindings)
    manifest = {
        "schema": "hepta-hcsn-delivery-files-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Files within this research directory, excluding Python caches "
                 "and the two output records of this invocation.",
        "file_count": len(rows), "total_bytes": sum(row["bytes"] for row in rows),
        "files": rows,
    }
    raw_manifest = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
    verification = {
        "schema": "hepta-hcsn-delivery-structural-verification-v1",
        "created_utc": manifest["created_utc"], "python": sys.version,
        "pass": not errors, "counts": dict(counts), "errors": errors,
        "current_source_manifests": checked_bindings,
        "delivery_manifest_sha256": hashlib.sha256(raw_manifest).hexdigest(),
        "excluded_checks": [
            "No scientific experiment or optimizer was rerun.",
            "No Rust compilation or format success is claimed.",
            "Imported historical Markdown links are preserved without repair.",
            "Older frozen source bindings are retained as historical identities, "
            "not silently rebound to newer source files.",
            "The captured partial .json.txt is not asserted to be valid JSON.",
            "External URLs and mathematical claims are not verified by this script.",
        ],
    }
    args.manifest_output.parent.mkdir(parents=True, exist_ok=True)
    args.verification_output.parent.mkdir(parents=True, exist_ok=True)
    args.manifest_output.write_bytes(raw_manifest)
    args.verification_output.write_text(json.dumps(verification, indent=2) + "\n")
    print(json.dumps({k: v for k, v in verification.items()
                      if k not in {"excluded_checks", "python"}}, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
