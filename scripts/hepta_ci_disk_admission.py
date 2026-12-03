"""Exact-source identity and durable receipts for hosted disk admission."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import uuid


DRIVER_FILES = (
    "hepta_ci_scoped_disk.py",
    "hepta_ci_runner_disk.py",
    "hepta_ci_disk_admission.py",
)


def git(workspace: Path, *arguments: str) -> bytes:
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(workspace), *arguments],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    ).stdout


def exact_sha(value: str, label: str) -> str:
    if re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise ValueError(f"{label} must be an exact lowercase Git SHA")
    return value


def verify_checkout(workspace: Path, source_sha: str) -> str:
    actual = git(workspace, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    if actual != source_sha:
        raise ValueError("checked-out HEAD differs from the bound source SHA")
    git(workspace, "diff", "--no-ext-diff", "--exit-code", "HEAD", "--")
    if git(workspace, "status", "--porcelain", "--untracked-files=no").strip():
        raise ValueError("checked-out tracked source is not clean")
    return actual


def bind_source(workspace: Path, driver_directory: Path, environment: dict) -> dict:
    source = exact_sha(environment.get("SOURCE_SHA", ""), "SOURCE_SHA")
    tested = exact_sha(environment.get("TESTED_SHA", source), "TESTED_SHA")
    driver = exact_sha(environment.get("DRIVER_SHA", source), "DRIVER_SHA")
    if source != tested:
        raise ValueError("SOURCE_SHA and TESTED_SHA must identify the same tested tree")
    actual = verify_checkout(workspace, source)
    git(workspace, "cat-file", "-e", driver + "^{commit}")
    files = {}
    for name in DRIVER_FILES:
        path = driver_directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"driver must contain regular fixed files: {name}")
        data = path.read_bytes()
        expected = git(workspace, "show", f"{driver}:scripts/{name}")
        if data != expected:
            raise ValueError(f"driver bytes differ from DRIVER_SHA: {name}")
        files[name] = hashlib.sha256(data).hexdigest()
    return {
        "source_sha": source,
        "tested_sha": actual,
        "driver_sha": driver,
        "driver_files_sha256": files,
        "workspace": str(workspace),
        "source_unchanged": True,
    }


def validate_receipt(path: Path, workspaces: tuple[Path, ...]) -> Path:
    if not path.is_absolute():
        raise ValueError("receipt must be an absolute path outside the source")
    if path.resolve(strict=False) != path:
        raise ValueError("receipt must not contain a symlink or noncanonical path")
    if any(path == workspace or workspace in path.parents for workspace in workspaces):
        raise ValueError("receipt must be outside the checked-out source")
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("existing receipt must be a regular file")
    return path


def write_receipt(path: Path, evidence: dict, workspaces: tuple[Path, ...]) -> None:
    validate_receipt(path, workspaces)
    path.parent.mkdir(parents=True, exist_ok=True)
    validate_receipt(path, workspaces)
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    temporary = f".{path.name}.{uuid.uuid4().hex}.tmp"
    try:
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=parent,
        )
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(evidence, sort_keys=True, indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path.name, src_dir_fd=parent, dst_dir_fd=parent)
        os.fsync(parent)
    finally:
        try:
            os.unlink(temporary, dir_fd=parent)
        except FileNotFoundError:
            pass
        os.close(parent)
