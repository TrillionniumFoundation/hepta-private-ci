"""Recreate the disposable B04 history build patch from pinned, private source files.

This tool performs no checkout, build, model call or activation. See b04_history_fixture.md.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path

CRATE = "codex-rs/hepta-infer-worker-host"
DRIVER = f"{CRATE}/src/native_app_server.rs"
BINARY = "hepta-infer-worker-b04-retained"
ALIAS = f"{CRATE}/src/bin/{BINARY}.rs"
BASE_TREE = "d82f991e8895682b44b53b280ddf94ac4321c56f"
TRIAL_TREE = "9b2079596fb669b3f43fff35e75c78d2ba402815"
PATCH_SHA256 = "1d29cef438eb663963e4f8c23c5f8ee7a5ca94dfb44d80ed32ce4d2e53644a1d"
INPUTS = {
    f"{CRATE}/Cargo.toml": (
        "ef7b277b730b9e5812fbdb2adf67123f019dfd86d8ff58595383fde940e78746"
    ),
    f"{CRATE}/src/bin/hepta-infer-worker.rs": (
        "e0ed77fa3be06615ab8ebe4a104084c3b2cd123324084e841b6e420da88373d8"
    ),
    f"{CRATE}/src/native_cli.rs": (
        "43339915fa3c41930cb112a0f7019be8daa1383d15660761013d86abc51e417f"
    ),
    f"{CRATE}/src/native_app_server.rs": (
        "219cf3c44c0787383509233057f479be66bc848bdb6ecaf1a68c7ac74319b795"
    ),
    f"{CRATE}/src/native_run_control.rs": (
        "b16305ee9662776e9126f0070e25554a10c6ecd36911bc6188137d570b7482e0"
    ),
    f"{CRATE}/src/final_use_authorizer.rs": (
        "8b1e46d047a6804b4e97f6a5c2ad4a5624980bb842d04f83e78117fc1804a699"
    ),
}
EXPECTED_BLOBS = {
    DRIVER: "7ea42e80041f6d9d52c73c8445f746119a4db20c",
    ALIAS: "f6ffc6aea94e6cee762ea0767103ed5fae1179df",
}
ALIAS_TEXT = """// Private scratch target. Never package this binary.
include!("hepta-infer-worker.rs");
"""
GUARD = """        // Private, local experiment only. No change to the default CLI.
        let temporary = std::env::current_exe()?
            .file_name()
            .is_some_and(|name| name == "hepta-infer-worker-b04-retained");
        if temporary {
            use std::os::unix::fs::MetadataExt;

            let dir = std::env::current_dir()?;
            let marker = dir.join("b04-temporary-history");
            let meta = std::fs::symlink_metadata(&marker)?;
            let expected = Digest32::of_bytes(codex_home.as_bytes()).to_string();
            if !cfg!(debug_assertions)
                || request_id != "b04-renewed"
                || self.config.agent_id.to_string() != "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12"
                || !prompt.starts_with("Report the fixture observation b04-renewed read ")
                || !prompt.contains(" [public-route-v1=")
                || context_query.is_some()
                || intelligence.is_some()
                || control.journal_path() != dir.join("ordinary.journal")
                || !meta.is_file()
                || meta.mode() & 0o777 != 0o600
                || meta.uid() != std::fs::metadata(&dir)?.uid()
                || meta.len() != 64
                || std::fs::read_to_string(&marker)? != expected
            {
                return Err("not the disposable B04 local history fixture".into());
            }
            // Remove the test consent marker before turn/start.
            std::fs::remove_file(marker)?;
        }
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def blob(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode()
    return hashlib.sha1(header + data, usedforsecurity=False).hexdigest()


def read_inputs(root: Path) -> dict[str, bytes]:
    """Read only the six named worker files, never a home, profile or build cache."""
    values = {}
    for name, expected in INPUTS.items():
        source = root / name
        if not source.is_file() or source.resolve() != source:
            raise ValueError(f"missing or redirected source {name}")
        data = source.read_bytes()
        if sha256(data) != expected:
            raise ValueError(f"source identity mismatch {name}")
        values[name] = data
    if (root / ALIAS).exists() or (root / ALIAS).is_symlink():
        raise ValueError("temporary binary source already present")
    return values


def make_patch(root: Path) -> bytes:
    original = read_inputs(root)[DRIVER].decode("utf-8")
    anchor = "        let started: ThreadStartResponse = timeout("
    policy = "                    ephemeral: Some(true),"
    if original.count(anchor) != 1 or original.count(policy) != 1:
        raise ValueError("expected the pinned thread start")
    trial = original.replace(anchor, GUARD + anchor)
    trial = trial.replace(policy, "                    ephemeral: Some(!temporary),")
    lines = []
    for path, before, after in [(DRIVER, original, trial), (ALIAS, "", ALIAS_TEXT)]:
        if blob(after.encode()) != EXPECTED_BLOBS[path]:
            raise ValueError(f"trial object mismatch {path}")
        lines.append(f"diff --git a/{path} b/{path}\n")
        if not before:
            lines.append("new file mode 100644\n")
        lines.extend(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                f"a/{path}" if before else "/dev/null",
                f"b/{path}",
            )
        )
    data = "".join(lines).encode()
    if len(data) != 2917 or sha256(data) != PATCH_SHA256:
        raise ValueError("patch does not reproduce the local experiment")
    return data


def save_once(root: Path, output: Path, data: bytes) -> None:
    """Write a new owner-only file outside the source tree. Do not apply it."""
    path = output.parent.resolve(strict=True) / output.name
    if path.is_relative_to(root) or output.name in {"", ".", ".."}:
        raise ValueError("choose a new patch file outside the source tree")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as target:
        target.write(data)
        target.flush()
        os.fsync(target.fileno())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--write-patch", type=Path)
    args = parser.parse_args()
    root = args.checkout.resolve(strict=True)
    data = make_patch(root)
    if args.write_patch is not None:
        save_once(root, args.write_patch, data)
    summary = {
        "expected_base_tree": BASE_TREE,
        "expected_trial_tree": TRIAL_TREE,
        "whole_tree_verified": False,
        "checked_inputs": len(INPUTS),
        "target": BINARY,
        "patch_sha256": sha256(data),
        "patch_bytes": len(data),
        "patch_written": args.write_patch is not None,
        "trial_blobs": EXPECTED_BLOBS,
    }
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
