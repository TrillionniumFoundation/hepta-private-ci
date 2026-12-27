#!/usr/bin/env python3
"""Bundle exact Git blobs and a research-only Rust transport for an offline build."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    root = args.destination
    root.mkdir(parents=True, exist_ok=False)

    def git(*arguments):
        return subprocess.check_output(["git", "-C", str(args.repo), *arguments],
                                       env={**__import__("os").environ, "GIT_NO_LAZY_FETCH": "1"})

    commit = git("rev-parse", "--verify", args.revision + "^{commit}").decode().strip()
    entries = git("ls-tree", "-r", "-z", commit, "codex-rs/hepta-types", "codex-rs/hepta-plasticity").split(b"\0")
    manifest = []
    for entry in filter(None, entries):
        metadata, encoded_path = entry.split(b"\t", 1)
        mode, kind, blob = metadata.decode().split()
        source = encoded_path.decode()
        relative = source.removeprefix("codex-rs/")
        if not (relative.endswith("/Cargo.toml") or "/src/" in relative):
            continue
        if kind != "blob" or mode != "100644":
            raise RuntimeError(f"unexpected source file kind: {source}")
        data = git("cat-file", "blob", blob)
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest.append({"repository_path": source, "workspace_path": relative,
                         "git_blob": blob, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    shutil.copytree(Path(__file__).resolve().parent / "runner", root / "runner")
    (root / "Cargo.toml").write_text('''[workspace]
members = ["hepta-types", "hepta-plasticity", "runner"]
resolver = "2"
[workspace.package]
version = "0.0.0"
edition = "2024"
license = "Apache-2.0"
[workspace.dependencies]
sha2 = "=0.10.9"
[workspace.lints.rust]
''')
    # Cargo retains the original compatible dependency selections and prunes unrelated packages.
    (root / "Cargo.lock").write_bytes(git("show", commit + ":codex-rs/Cargo.lock"))
    (root / "rust-toolchain.toml").write_text('[toolchain]\nchannel = "1.96.0"\nprofile = "minimal"\n')
    (root / "justfile").write_text("fmt:\n    cargo +1.96.0 fmt -p hepta-generator-v3-reference\n")
    document = {"schema": "hepta.generator-v3.source-manifest.v1", "repository_revision": commit,
                "source_files": manifest, "production_source_modified": False,
                "isolation": "Two exact source crates; separate transport/workspace manifest; not full product workspace."}
    (root / "SOURCE_MANIFEST.json").write_text(json.dumps(document, indent=2) + "\n")
    archive = root.with_suffix(".tar.gz")
    with tarfile.open(archive, "w:gz") as bundle:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                raw = path.read_bytes()
                info = tarfile.TarInfo(path.relative_to(root).as_posix())
                info.size, info.mode, info.mtime = len(raw), 0o644, 0
                bundle.addfile(info, io.BytesIO(raw))
    print(json.dumps({"workspace": str(root), "archive": str(archive),
                      "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                      "archive_bytes": archive.stat().st_size, "source_files": len(manifest)}))


if __name__ == "__main__":
    main()
