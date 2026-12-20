"""Copy exact product Git blobs plus this isolated crate; execute no Rust code."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    product = json.loads((here / "product_sources.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    copied = []
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    for entry in product["files"]:
        relative = Path(entry["path"])
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or relative.parts[0] != "codex-rs"
        ):
            raise ValueError("invalid pinned source path")
        raw = subprocess.check_output(
            ["git", "-C", str(args.repository), "cat-file", "blob", entry["git_blob"]],
            env=env,
        )
        digest = hashlib.sha256(raw).hexdigest()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if (
            digest != entry["sha256"]
            or len(raw) != entry["bytes"]
            or blob != entry["git_blob"]
        ):
            raise ValueError("product source bytes differ")
        destination = args.output / Path(*relative.parts[1:])
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        copied.append(
            {"workspace_path": str(destination.relative_to(args.output)), **entry}
        )
    candidate = args.output / "candidate"
    candidate.mkdir()
    for path in sorted(here.glob("*.rs")) + [here / "Cargo.toml"]:
        shutil.copyfile(path, candidate / path.name)
    shutil.copyfile(here / "Workspace.toml", args.output / "Cargo.toml")
    shutil.copyfile(here / "justfile", args.output / "justfile")
    lock = here / "Cargo.lock"
    if lock.exists():
        shutil.copyfile(lock, args.output / "Cargo.lock")
    files = {}
    for path in sorted(args.output.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            files[str(path.relative_to(args.output))] = {
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
    record = {
        "schema": "hepta.rust-head-harness-source.v1",
        "product_head": product["head"],
        "product_files": copied,
        "files": files,
        "rust_executed": False,
    }
    (args.output / "SOURCE_MANIFEST.json").write_text(
        json.dumps(record, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "files": len(files),
                "bytes": sum(x["bytes"] for x in files.values()),
                "manifest_sha256": hashlib.sha256(
                    (args.output / "SOURCE_MANIFEST.json").read_bytes()
                ).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
