"""Read every tracked blob in pinned worktrees and record explicit audit scope."""

import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tomllib


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def audit(root, expected, destination, label):
    actual = git(root, "rev-parse", "HEAD").decode().strip()
    if actual != expected:
        raise ValueError(f"Unexpected {label} commit: {actual}")
    entries = git(root, "ls-tree", "-rz", "--full-tree", expected).split(b"\0")
    rows, packages = [], []
    counts = collections.defaultdict(lambda: {"files": 0, "bytes": 0})
    extensions = collections.Counter()
    for entry in entries:
        if not entry:
            continue
        metadata, relative_bytes = entry.split(b"\t", 1)
        mode, kind, expected_blob = metadata.decode().split()
        relative = os.fsdecode(relative_bytes)
        path = root / relative
        if kind != "blob":
            raise ValueError(f"Explicit additional handling required: {kind} {relative}")
        data = os.fsencode(os.readlink(path)) if mode == "120000" else path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != expected_blob:
            raise ValueError(f"Worktree differs from pinned tree: {relative}")
        rows.append((relative, mode, len(data), blob, hashlib.sha256(data).hexdigest()))
        top = relative.split("/", 1)[0]
        counts[top]["files"] += 1
        counts[top]["bytes"] += len(data)
        extensions[path.suffix or "<none>"] += 1
        if path.name == "Cargo.toml":
            manifest = tomllib.loads(data.decode())
            package = manifest.get("package")
            if package:
                packages.append({"path": relative, "name": package["name"],
                                 "dependencies": sorted(manifest.get("dependencies", {}))})
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("path", "mode", "bytes", "git_blob_sha1", "sha256"))
    writer.writerows(rows)
    csv_data = buffer.getvalue().encode()
    inventory = destination / f"{label}_FILES.csv.gz"
    inventory.write_bytes(gzip.compress(csv_data, mtime=0))
    summary = {
        "commit": actual,
        "root_tree": git(root, "rev-parse", f"{actual}^{{tree}}").decode().strip(),
        "files": len(rows), "bytes": sum(row[2] for row in rows),
        "all_worktree_blob_hashes_equal_pinned_git_tree": True,
        "inventory_uncompressed_sha256": hashlib.sha256(csv_data).hexdigest(),
        "inventory_file": inventory.name,
        "inventory_gzip_sha256": hashlib.sha256(inventory.read_bytes()).hexdigest(),
        "cargo_packages": len(packages),
        "hepta_named_packages": sum("hepta" in item["name"] for item in packages),
        "top_level": dict(sorted(counts.items())),
        "extensions": dict(sorted(extensions.items())),
        "coverage": "Complete pinned-tree byte inventory and Cargo dependency scan; semantic review is scoped to the named control, neuron, encoder, numerical and experiment paths. This is not a line-by-line review of all files or historical branches.",
    }
    (destination / f"{label}_PACKAGES.json").write_text(json.dumps(packages, indent=2) + "\n")
    (destination / f"{label}_SCOPE.json").write_text(json.dumps(summary, indent=2) + "\n")
    return {key: summary[key] for key in ("commit", "root_tree", "files", "bytes", "cargo_packages", "hepta_named_packages")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--main", type=Path, required=True)
    parser.add_argument("--research", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = {
        "main": audit(args.main, "7b19b2269f57776d464d0f5364dd601a2765ba2b", args.output, "MAIN"),
        "research": audit(args.research, "7010e79ad01c8bd989b3803aa8c0e3776a3152d9", args.output, "RESEARCH"),
    }
    base = "494689d10dde0883f9140b9ed6c42f1c97833fac"
    delta = git(args.main, "diff", "--name-status", base, summary["main"]["commit"]).decode()
    (args.output / "MAIN_DELTA.tsv").write_text(delta)
    summary["main_changed_paths_since_previous_audit"] = len(delta.splitlines())
    summary["main_core_source_changed"] = bool(git(args.main, "diff", "--name-only", base, summary["main"]["commit"], "--", "codex-rs", "scripts", "docs/learning").strip())
    (args.output / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
