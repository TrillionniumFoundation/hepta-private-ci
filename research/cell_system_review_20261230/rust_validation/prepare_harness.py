#!/usr/bin/env python3
"""Recreate the documented three-crate qualification workspace, without builds."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil


def main() -> None:
    evidence = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="a new, nonexistent directory")
    parser.add_argument("--repo", type=Path, default=evidence.parents[2])
    args = parser.parse_args()
    repo = args.repo.resolve()
    destination = args.destination.resolve()
    if destination.exists():
        parser.error("destination already exists; choose a fresh directory")
    identity = json.loads((evidence / "FINAL_SOURCE_IDENTITY.json").read_text())
    for entry in identity["files"]:
        source = repo / entry["path"]
        if not source.is_file():
            parser.error(f"required source is absent: {entry['path']}")
        if hashlib.sha256(source.read_bytes()).hexdigest() != entry["sha256"]:
            parser.error(f"source differs from the final recorded tree: {entry['path']}")
    destination.mkdir(parents=True)
    workspace = destination / "codex-rs"
    workspace.mkdir()
    for package in ("hepta-neuron", "hepta-types", "hepta-infer-core"):
        shutil.copytree(repo / "codex-rs" / package, workspace / package)
    for name, target in (
        ("HARNESS_Cargo.toml.gz", workspace / "Cargo.toml"),
        ("HARNESS_Cargo.lock", workspace / "Cargo.lock"),
        ("HARNESS_nextest.toml.gz", workspace / ".config" / "nextest.toml"),
    ):
        target.parent.mkdir(parents=True, exist_ok=True)
        encoded = (evidence / name).read_bytes()
        target.write_bytes(gzip.decompress(encoded) if name.endswith(".gz") else encoded)
    shutil.copy2(repo / "codex-rs/rust-toolchain.toml", workspace / "rust-toolchain.toml")
    shutil.copy2(repo / "justfile", destination / "justfile")
    scripts = destination / "scripts"
    scripts.mkdir()
    for name in ("run-nextest.py", "just-shell.py"):
        shutil.copy2(repo / "scripts" / name, scripts / name)
    print(f"Verified {len(identity['files'])} source/package files against the final identity.")
    print(f"Prepared only three crates at {workspace}")
    print("No build or test has been run. See README.md for scope and commands.")


if __name__ == "__main__":
    main()
