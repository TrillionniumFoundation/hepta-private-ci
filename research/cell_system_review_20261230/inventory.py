#!/usr/bin/env python3
"""Reproduce the fixed-tree census; discovery matches are not semantic review."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess


SOURCE_SUFFIXES = (
    ".md", ".rs", ".py", ".hepta", ".hia", ".hiaasm", ".json", ".toml",
    ".yaml", ".yml", ".ts", ".js", ".mjs", ".cjs", ".sh", ".ps1",
    ".c", ".cpp", ".h", ".proto", ".sql", ".bzl", ".bazel", ".nix",
)
DISCOVERY_PATTERN = (
    r"\b(cell|cells|stem|rsi|hia|hcsn|plasticity|neuron|neurons|differentiation)\b"
    r"|Cell[A-Z]|Stem[A-Z]|TemporalTrace|propose_cell|cell_"
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True
    ).stdout


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--base", default="adb081b28a1daa46552f022510e37db7a520270b")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "inventory")
    parser.add_argument("--remote-heads", type=Path)
    args = parser.parse_args()
    base = git(args.repo, "rev-parse", "--verify", f"{args.base}^{{commit}}").decode().strip()
    tree = git(args.repo, "rev-parse", f"{base}^{{tree}}").decode().strip()
    args.output.mkdir(parents=True, exist_ok=True)
    records = []
    for raw in git(args.repo, "ls-tree", "-rz", "--full-tree", base).split(b"\0"):
        if not raw:
            continue
        metadata, encoded_path = raw.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        records.append({"path": encoded_path.decode(), "mode": mode, "type": kind, "oid": oid})
    paths = [record["path"] for record in records]
    source_paths = [path for path in paths if path.endswith(SOURCE_SUFFIXES)]
    scan = subprocess.run(
        ["git", "-C", str(args.repo), "grep", "-IlEz", "-e", DISCOVERY_PATTERN,
         base, "--", *(f"*{suffix}" for suffix in SOURCE_SUFFIXES)],
        capture_output=True,
    )
    if scan.returncode not in (0, 1):
        raise RuntimeError(scan.stderr.decode(errors="replace"))
    matches = sorted(item.decode().split(":", 1)[1] for item in scan.stdout.split(b"\0") if item)
    if not set(matches).issubset(source_paths):
        raise RuntimeError("Discovery returned a path outside the frozen source census")
    registry = json.loads(git(args.repo, "show", f"{base}:docs/modules/MODULES.json"))
    modules = []
    for module in registry["modules"]:
        roots = [binding["path"] for binding in module["rootBindings"]]
        mapped = [path for path in paths if any(path == root or path.startswith(root + "/") for root in roots)]
        modules.append({"module": module["id"], "roots": roots, "tracked_paths": len(mapped),
                        "rust_source_paths": sum(path.endswith(".rs") for path in mapped),
                        "hepta_source_paths": sum(path.endswith(".hepta") for path in mapped)})
    # Deterministic parts stay beneath the repository's 500 KiB new-blob gate.
    parts = []
    for start in range(0, len(records), 4000):
        block = records[start:start + 4000]
        data = ("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in block) + "\n").encode()
        encoded = gzip.compress(data, mtime=0)
        name = f"tracked_{start // 4000:03d}.jsonl.gz"
        (args.output / name).write_bytes(encoded)
        parts.append({"path": name, "records": len(block), "bytes": len(encoded),
                      "sha256": hashlib.sha256(encoded).hexdigest()})
    matched_bytes = ("\n".join(matches) + "\n").encode()
    (args.output / "discovery_matches.txt.gz").write_bytes(gzip.compress(matched_bytes, mtime=0))
    remote = None
    if args.remote_heads:
        raw = args.remote_heads.read_bytes()
        remote_rows = [line.split("\t", 1) for line in raw.decode().splitlines() if line]
        if any(len(row) != 2 or not row[1].startswith("refs/heads/") for row in remote_rows):
            raise ValueError("Invalid ls-remote --heads capture")
        (args.output / "remote_heads.tsv.gz").write_bytes(gzip.compress(raw, mtime=0))
        remote = {"heads": len(remote_rows), "capture_sha256": hashlib.sha256(raw).hexdigest(),
                  "all_branch_contents_reviewed": False}
    summary = {
        "schema": "hepta.cell-rsi.fixed-tree-census.v1", "base_commit": base, "base_tree": tree,
        "tracked_entries": len(records),
        "top_level": dict(sorted(Counter(path.split("/")[0] for path in paths).items())),
        "suffixes": dict(sorted(Counter(Path(path).suffix.lower() for path in paths).items())),
        "source_discovery": {"suffixes": SOURCE_SUFFIXES, "candidate_paths": len(source_paths),
                             "matching_paths": len(matches), "pattern": DISCOVERY_PATTERN,
                             "command_exit_code": scan.returncode,
                             "semantic_review_of_every_match": False},
        "canonical_modules": len(modules), "inventory_parts": parts, "remote": remote,
        "coverage": {"complete_tracked_path_and_object_census": True,
                     "binary_contents_reviewed": False, "every_line_semantically_reviewed": False,
                     "runtime_or_quality_pass_inferred_from_counts": False},
    }
    write_json(args.output / "SUMMARY.json", summary)
    write_json(args.output / "MODULES.json", modules)
    print(json.dumps({"base": base, "entries": len(records), "source_candidates": len(source_paths),
                      "discovery_matches": len(matches), "modules": len(modules), "remote": remote}))


if __name__ == "__main__":
    main()
