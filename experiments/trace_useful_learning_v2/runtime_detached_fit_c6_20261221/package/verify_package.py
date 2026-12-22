#!/usr/bin/env python3
"""Byte/provenance checks only. No Rust, model, fitting, or training is run."""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import stat
import subprocess
import tempfile

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("package", type=pathlib.Path)
    args = parser.parse_args()
    root = args.package.resolve()
    manifest = json.loads((root / "PACKAGE_MANIFEST.json").read_bytes())
    expected = {row["path"]: row for row in manifest["files"]}
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual != set(expected) | {"PACKAGE_MANIFEST.json"}:
        raise ValueError("package member set mismatch")
    for path, row in expected.items():
        p = root / path
        if pathlib.PurePosixPath(path).is_absolute() or ".." in pathlib.PurePosixPath(path).parts:
            raise ValueError("unsafe relative path")
        if p.is_symlink() or not stat.S_ISREG(p.lstat().st_mode):
            raise ValueError("non-regular package member")
        data = p.read_bytes()
        if len(data) != row["bytes"] or digest(data) != row["sha256"]:
            raise ValueError("package bytes mismatch: " + path)
    freeze = json.loads((root / "final-source-v1/FREEZE.json").read_bytes())
    full = (root / "final-source-v1/FULL_SOURCE_MANIFEST.json").read_bytes()
    if digest(full) != freeze["full_source_manifest_sha256"]:
        raise ValueError("full source manifest pin")
    mapped = json.loads(full)
    if mapped["tree"] != freeze["tree"] or mapped["codex_tree"] != freeze["codex_tree"]:
        raise ValueError("source tree identity mismatch")
    if len(mapped["files"]) != freeze["full_source_count"] or sum(r["bytes"] for r in mapped["files"]) != freeze["full_source_bytes"]:
        raise ValueError("source totals mismatch")
    full_map = {r["path"]: r for r in mapped["files"]}
    for row in freeze["changed_files"]:
        data = (root / "final-source-v1/after" / row["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if digest(data) != row["sha256"] or blob != row["blob"] or full_map[row["path"]] != row:
            raise ValueError("after source pin mismatch")
    patch = root / "final-source-v1/INSTALL.patch"
    if digest(patch.read_bytes()) != freeze["install_patch_sha256"]:
        raise ValueError("install patch pin")
    with tempfile.TemporaryDirectory(prefix="hepta-c6-install-byte-check-") as temp:
        scratch = pathlib.Path(temp)
        for p in (root / "final-source-v1/before").rglob("*"):
            if p.is_file():
                dest = scratch / p.relative_to(root / "final-source-v1/before")
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
        subprocess.run(["git", "apply", "--check", str(patch)], cwd=scratch, check=True)
        subprocess.run(["git", "apply", str(patch)], cwd=scratch, check=True)
        for row in freeze["changed_files"]:
            p = scratch / row["path"]
            data = p.read_bytes()
            mode = "100755" if p.stat().st_mode & 0o111 else "100644"
            if digest(data) != row["sha256"] or mode != row["mode"]:
                raise ValueError("actual installed source differs")
        shutil.rmtree(scratch / "codex-rs")
        for p in (root / "final-source-v1/before").rglob("*"):
            if p.is_file():
                dest = scratch / p.relative_to(root / "final-source-v1/before")
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
        for name in ("stage1-production.patch", "stage2-tests.patch"):
            staged = root / "final-source-v1" / name
            subprocess.run(["git", "apply", "--check", str(staged)], cwd=scratch, check=True)
            subprocess.run(["git", "apply", str(staged)], cwd=scratch, check=True)
        if any(digest((scratch / r["path"]).read_bytes()) != r["sha256"] for r in freeze["changed_files"]):
            raise ValueError("staged installation differs")
    links = []
    for relative in ("README.md", "C6_DETACHED_FIT_REPORT_20261221_ZH.md"):
        text = (root / relative).read_text()
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if "://" in target or target.startswith("#"):
                continue
            resolved = (root / target.split("#", 1)[0]).resolve()
            if root not in resolved.parents or not resolved.is_file():
                raise ValueError("missing/unsafe local report link: " + target)
            links.append(target)
    ledger = json.loads((root / "CASE_LEDGER_DERIVED_FROM_LOG_V1.json").read_bytes())
    if ledger["single_run_85_pass_claim"] is not False or ledger["latest_distinct_passed_cases"] != 85:
        raise ValueError("qualification wording/ledger mismatch")
    print(json.dumps({
        "schema": "hepta.c6.package-byte-verification.v1",
        "package_members_checked": len(expected), "changed_sources": len(freeze["changed_files"]),
        "local_links_checked": len(links), "complete_and_staged_patch_actual_apply": "PASS",
        "full_source_manifest_sha256": digest(full),
        "tree": freeze["tree"], "codex_tree": freeze["codex_tree"],
        "no_model_rust_or_training_execution": True
    }, indent=2))

if __name__ == "__main__":
    main()
