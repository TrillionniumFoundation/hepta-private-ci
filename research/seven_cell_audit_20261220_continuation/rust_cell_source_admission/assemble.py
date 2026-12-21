#!/usr/bin/env python3
"""Assemble exact product/A2 inputs into a fresh isolated workspace."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group(required=True)
mode.add_argument("--product-repo", type=Path)
mode.add_argument("--source-workspace", type=Path)
parser.add_argument("--candidate", type=Path)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
if args.product_repo and args.candidate is None:
    parser.error("--product-repo requires --candidate")
manifest = json.loads(gzip.decompress((here / "SOURCE_MANIFEST.json.gz").read_bytes()))
final = json.loads((here / "FORMAT_RESULT.json").read_text())
files = {}
for entry in manifest["product_files"]:
    name = entry["workspace_path"]
    if args.source_workspace:
        raw = (args.source_workspace / name).read_bytes()
    else:
        raw = subprocess.check_output([
            "git", "-C", str(args.product_repo), "cat-file", "blob", entry["git_blob"]
        ])
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + bytes([0]) + raw).hexdigest() == entry["git_blob"], name
    assert hashlib.sha256(raw).hexdigest() == entry["sha256"], name
    files[name] = raw
for name, pin in manifest["files"].items():
    if not name.startswith("candidate/"):
        continue
    source = args.source_workspace / name if args.source_workspace else args.candidate / Path(name).name
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == pin["sha256"], name
    files[name] = raw
for path in sorted(here.glob("*.rs")):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == final["after_sha256"][path.name], path.name
    files["admission/" + path.name] = raw
files["admission/Cargo.toml"] = (here / "Cargo.toml").read_bytes()
for source, target in [("Workspace.toml", "Cargo.toml"), ("Cargo.lock", "Cargo.lock"), ("justfile", "justfile")]:
    files[target] = (here / source).read_bytes()
args.output.mkdir(parents=True, exist_ok=False)
for name, raw in files.items():
    destination = args.output / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(raw)
record = dict(manifest)
record["files"] = {
    name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    for name, raw in sorted(files.items())
}
record["assembly_only_no_tests_executed"] = True
(args.output / "SOURCE_MANIFEST.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps({"output": str(args.output), "verified_product_files": len(manifest["product_files"]),
                  "files_written": len(files), "tests_executed": False}))
