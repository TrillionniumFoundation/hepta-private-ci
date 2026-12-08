"""Reclaim only fixed unused SDK directories on ephemeral hosted Rust CI runners."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess


SDK_PATHS = (
    Path("/usr/local/lib/android"),
    Path("/usr/share/dotnet"),
    Path("/opt/ghc"),
)
REMOVE_COMMAND = (
    "/usr/bin/sudo",
    "-n",
    "--",
    "/usr/bin/rm",
    "-rf",
    "--one-file-system",
    "--",
)
MOUNTINFO = Path("/proc/self/mountinfo")


def safe_sdk_directory(root: Path) -> bool:
    """Classify path shape; this does not grant permission to remove the directory."""
    for candidate in (root, *root.parents):
        if candidate == Path("/"):
            break
        if candidate.is_symlink():
            raise RuntimeError(f"refusing symlink SDK path: {candidate}")
    try:
        metadata = root.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISDIR(metadata.st_mode):
        raise RuntimeError(f"refusing non-directory SDK path: {root}")
    return True


def mounted_paths() -> tuple[Path, ...]:
    paths = []
    for line in MOUNTINFO.read_text(encoding="utf-8").splitlines():
        before, separator, after = line.partition(" - ")
        fields = before.split()
        if not separator or len(fields) < 6 or len(after.split()) < 3:
            raise ValueError("cannot validate SDK boundaries: malformed mountinfo")
        raw = re.sub(
            r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), fields[4]
        )
        path = Path(raw)
        if not path.is_absolute() or os.path.normpath(raw) != raw:
            raise ValueError("cannot validate SDK boundaries: invalid mount path")
        paths.append(path)
    if not paths:
        raise ValueError("cannot validate SDK boundaries: empty mountinfo")
    return tuple(paths)


def protected_workspaces(environment: dict[str, str]) -> tuple[Path, ...]:
    for name, expected in (
        ("RUNNER_OS", "Linux"),
        ("RUNNER_ENVIRONMENT", "github-hosted"),
        ("GITHUB_ACTIONS", "true"),
    ):
        if environment.get(name) != expected:
            raise ValueError(f"{name} must be {expected!r}")
    raw = environment.get("GITHUB_WORKSPACE", "")
    if not raw or not Path(raw).is_absolute():
        raise ValueError("GITHUB_WORKSPACE must be an absolute existing directory")
    lexical = Path(os.path.abspath(raw))
    resolved = Path(raw).resolve(strict=True)
    if not resolved.is_dir():
        raise ValueError("GITHUB_WORKSPACE must be an existing directory")
    return tuple(dict.fromkeys((lexical, resolved)))


def inspect_sdk(path: Path, workspaces: tuple[Path, ...]) -> dict | None:
    if path not in SDK_PATHS:
        raise ValueError(f"SDK path is outside the fixed allowlist: {path}")
    if path.resolve(strict=False) != path:
        raise ValueError(f"SDK path must equal its real path: {path}")
    if any(
        path == workspace or path in workspace.parents or workspace in path.parents
        for workspace in workspaces
    ):
        raise ValueError(f"SDK path overlaps the workspace: {path}")
    if any(mount == path or path in mount.parents for mount in mounted_paths()):
        raise ValueError(f"SDK path contains a mount point: {path}")
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(metadata.st_mode):
        raise ValueError(f"SDK path must be a directory without a symlink: {path}")
    if metadata.st_uid != 0:
        raise ValueError(f"SDK directory must be owned by root: {path}")
    return {"path": str(path), "device": metadata.st_dev, "inode": metadata.st_ino}


def collect_plan(workspaces: tuple[Path, ...]) -> list[dict]:
    plan = []
    for path in SDK_PATHS:
        entry = inspect_sdk(path, workspaces)
        if entry is not None:
            plan.append(entry)
    return plan


def apply_plan(plan: list[dict], workspaces: tuple[Path, ...]) -> list[str]:
    removed = []
    for entry in plan:
        path = Path(entry["path"])
        if inspect_sdk(path, workspaces) != entry:
            raise ValueError(f"SDK directory changed after planning: {path}")
        subprocess.run([*REMOVE_COMMAND, str(path)], check=True)
        if os.path.lexists(path):
            raise ValueError(f"SDK directory remains after removal: {path}")
        removed.append(str(path))
    return removed


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="remove the validated fixed SDK directories",
    )
    args = parser.parse_args(argv)
    try:
        workspaces = protected_workspaces(os.environ)
        plan = collect_plan(workspaces)
        print(
            json.dumps({"mode": "apply" if args.apply else "dry-run", "planned": plan}),
            flush=True,
        )
        if args.apply:
            removed = apply_plan(plan, workspaces)
            print(json.dumps({"removed": removed}), flush=True)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"SDK cleanup refused or failed: {error}\n")


if __name__ == "__main__":
    main()
