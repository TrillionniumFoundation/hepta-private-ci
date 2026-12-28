#!/usr/bin/env python3
"""Replay the pinned R10 source audit; a reproduced open blocker exits 1.

This checks source identities and reviewed lexical evidence, not Rust macro
expansion, formal reachability, a build, deployment, or learning correctness.
Changed inputs exit 2 and require a new review; they never imply closure.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path, PurePosixPath

FIXTURE = Path(__file__).parent / "audit_fixtures" / "cell_default_wiring_r10"


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def safe_path(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        raise ValueError(f"noncanonical source path: {value!r}")
    return path


def inventory(root: Path) -> set[str]:
    result = set()
    for directory, children, names in os.walk(root, followlinks=False):
        children[:] = [name for name in children if name not in {"target", ".git"}]
        for name in names:
            if name.endswith(".rs") or name == "Cargo.toml":
                result.add((Path(directory) / name).relative_to(root).as_posix())
    return result


def occurrences(path: str, text: str, pattern: re.Pattern[str]) -> list[dict]:
    rows: dict[int, dict] = {}
    for match in pattern.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        if line not in rows:
            start = text.rfind("\n", 0, match.start()) + 1
            end = text.find("\n", match.end())
            rows[line] = {"path": path, "line": line, "symbols": [], "text": text[start : len(text) if end < 0 else end]}
        if match.group() not in rows[line]["symbols"]:
            rows[line]["symbols"].append(match.group())
    return list(rows.values())


def audit(root: Path, manifest_bytes: bytes, review: dict) -> dict:
    if hashlib.sha256(manifest_bytes).hexdigest() != review["manifest_gzip_sha256"]:
        raise ValueError("input manifest differs from the reviewed artifact")
    manifest = json.loads(gzip.decompress(manifest_bytes))
    for field in ("commit", "codex_rs_git_tree"):
        if manifest[field] != review[field]:
            raise ValueError(f"review identity differs: {field}")
    paths = [safe_path(entry["path"]).as_posix() for entry in manifest["entries"]]
    if len(paths) != len(set(paths)) or len(paths) != review["input_count"]:
        raise ValueError("manifest source count or uniqueness differs")
    if sum(path.endswith(".rs") for path in paths) != review["rust_count"]:
        raise ValueError("manifest Rust count differs")
    expected, actual = set(paths), inventory(root)
    errors = [{"path": path, "error": "missing"} for path in sorted(expected - actual)]
    errors += [{"path": path, "error": "unreviewed_source"} for path in sorted(actual - expected)]
    report = {"schema_version": 1, "status": "unverified_input", "commit": manifest["commit"], "codex_rs_git_tree": manifest["codex_rs_git_tree"], "source_errors": errors}
    pattern = re.compile("|".join(re.escape(value) for value in review["patterns"]))
    needed = {fact["path"] for fact in review["facts"] + review["test_gates"] + review["dependency_checks"]}
    retained, observed, byte_count = {}, [], 0
    for entry in manifest["entries"]:
        if entry["path"] not in actual:
            continue
        path = root.joinpath(*safe_path(entry["path"]).parts)
        if path.is_symlink():
            errors.append({"path": entry["path"], "error": "symlink_not_reviewed"})
            continue
        data = path.read_bytes()
        byte_count += len(data)
        digest = git_blob(data)
        if digest != entry["git_blob"]:
            errors.append({"path": entry["path"], "error": "blob_changed", "expected": entry["git_blob"], "actual": digest})
            continue
        text = data.decode("utf-8")
        if entry["path"].endswith(".rs"):
            observed.extend(occurrences(entry["path"], text, pattern))
        if entry["path"] in needed:
            retained[entry["path"]] = text
    report["inputs"] = {"files": len(paths), "rust_files": review["rust_count"], "bytes": byte_count}
    if errors:
        return report
    if observed != [row["occurrence"] for row in review["references"]]:
        errors.append({"error": "reference_inventory_changed", "observed_count": len(observed)})
        return report
    checks = []
    for fact in review["facts"] + review["test_gates"]:
        count = retained[fact["path"]].count(fact["needle"])
        passed = count == fact["count"]
        checks.append({"id": fact["id"], "passed": passed, "observed_count": count})
        if not passed:
            errors.append({"error": "reviewed_evidence_changed", "id": fact["id"]})
    for check in review["dependency_checks"]:
        section, found = None, []
        for line in retained[check["path"]].splitlines():
            if re.fullmatch(r"\[[^\[\]]+\]", line.strip()):
                section = line.strip()[1:-1]
            if re.match(re.escape(check["dependency"]) + r"\s*=", line):
                found.append(section)
        passed = found == check["sections"]
        checks.append({"id": check["id"], "passed": passed, "sections": found})
        if not passed:
            errors.append({"error": "dependency_direction_changed", "id": check["id"]})
    report["evidence_checks"] = checks
    if errors:
        return report
    report.update({"status": "blocked", "all_reviewed_inputs_match": True, "reference_count": len(observed), "reference_classifications": dict(Counter(row["classification"] for row in review["references"]))})
    for key in ("scope", "limitations", "references", "blockers", "actual_entrypoints", "next_integration_requirements", "candidate_boundary"):
        report[key] = review[key]
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True, help="Pinned codex-rs directory; read only")
    parser.add_argument("--manifest", type=Path, default=FIXTURE / "input_manifest.json.gz")
    parser.add_argument("--review", type=Path, default=FIXTURE / "review.json")
    parser.add_argument("--output", type=Path, help="Write complete JSON to this new file")
    args = parser.parse_args(argv)
    try:
        review = json.loads(args.review.read_text(encoding="utf-8"))
        report = audit(args.source_root, args.manifest.read_bytes(), review)
    except (OSError, ValueError, KeyError, TypeError) as error:
        report = {"schema_version": 1, "status": "unverified_input", "error": str(error)}
    encoded = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output is None:
        print(encoded, end="")
    else:
        with args.output.open("x", encoding="utf-8") as target:
            target.write(encoded)
        summary_keys = ("status", "commit", "codex_rs_git_tree", "inputs", "all_reviewed_inputs_match", "reference_count", "reference_classifications", "source_errors", "error")
        print(json.dumps({key: report[key] for key in summary_keys if key in report}, indent=2))
    return 1 if report["status"] == "blocked" else 2


if __name__ == "__main__":
    raise SystemExit(main())
