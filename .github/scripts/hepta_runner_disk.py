#!/usr/bin/env python3
"""Reclaim unused SDK directories on GitHub-hosted Linux and record disk capacity."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

MIN_FREE_BYTES = 6 * 1024**3
# PowerShell is used by ordinary Rust tests. Keep .NET, CodeQL, hosted tool
# caches, Cargo, Rustup, V8 inputs, and build outputs out of this fixed list.
CLEANUP_ROOTS = (
    Path("/usr/local/lib/android"),
    Path("/opt/ghc"),
    Path("/usr/local/.ghcup"),
)
PRESERVED_ROOTS = (
    Path("/usr/local/share/powershell"),
    Path("/usr/share/dotnet"),
    Path("/opt/hostedtoolcache"),
)


def hosted_linux(env: dict[str, str]) -> bool:
    return (
        sys.platform == "linux"
        and env.get("GITHUB_ACTIONS") == "true"
        and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and env.get("RUNNER_OS") == "Linux"
    )


def locations_from_env(env: dict[str, str]) -> dict[str, Path]:
    locations = {}
    for name, key in (("workspace", "GITHUB_WORKSPACE"), ("temp", "RUNNER_TEMP")):
        value = env.get(key, "")
        path = Path(value)
        if not value or not path.is_absolute() or not path.is_dir():
            raise ValueError(f"{key} must identify an existing absolute directory")
        path = path.resolve(strict=True)
        if path == Path("/"):
            raise ValueError(f"{key} must not identify the filesystem root")
        locations[name] = path
    return locations


def disk_snapshot(locations: dict[str, Path]) -> dict:
    """Group shared devices once, while sampling and checking both locations."""
    filesystems = {}
    samples = {}
    for name, path in locations.items():
        usage = shutil.disk_usage(path)
        device = str(path.stat().st_dev)
        group = filesystems.setdefault(
            device, {"locations": [], "minimum_free_bytes": usage.free}
        )
        group["locations"].append(name)
        group["minimum_free_bytes"] = min(group["minimum_free_bytes"], usage.free)
        samples[name] = {
            "path": str(path),
            "device": device,
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
        }
    return {
        "observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "filesystems": filesystems,
        "locations": samples,
    }


def capacity_check(snapshot: dict) -> dict:
    checks = {
        name: sample["free_bytes"] >= MIN_FREE_BYTES
        for name, sample in snapshot["locations"].items()
    }
    return {
        "minimum_free_bytes": MIN_FREE_BYTES,
        "locations": checks,
        "passed": all(checks.values()),
    }


def mount_points() -> tuple[Path, ...]:
    points = []
    for line in Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if len(fields) < 6:
            raise ValueError("cannot determine mounted directories")
        decoded = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), fields[4])
        points.append(Path(decoded))
    if not points:
        raise ValueError("no mounted-directory information")
    return tuple(points)


def protected_paths(
    env: dict[str, str], locations: dict[str, Path]
) -> tuple[Path, ...]:
    paths = [*PRESERVED_ROOTS, *locations.values()]
    for key in (
        "HOME",
        "CARGO_HOME",
        "RUSTUP_HOME",
        "RUSTY_V8_ARCHIVE",
        "RUSTY_V8_SRC_BINDING_PATH",
    ):
        value = env.get(key)
        if value:
            path = Path(value)
            if not path.is_absolute():
                path = locations["workspace"] / path
            paths.append(path)
    target = Path(env.get("CARGO_TARGET_DIR", "target"))
    if not target.is_absolute():
        target = locations["workspace"] / "codex-rs" / target
    paths.append(target)
    for tool in (
        "python3",
        "bash",
        "cargo",
        "rustc",
        "cc",
        "gcc",
        "clang",
        "ld",
        "just",
        "cargo-nextest",
        "dotslash",
        "pwsh",
        "node",
    ):
        value = shutil.which(tool, path=env.get("PATH", ""))
        if value:
            paths.append(Path(value))
    return tuple(path.resolve() for path in paths)


def cleanup_skip_reason(
    path: Path, protected: tuple[Path, ...], mounts: tuple[Path, ...]
) -> str | None:
    if path not in CLEANUP_ROOTS:
        raise ValueError(f"cleanup path is not in the fixed SDK list: {path}")
    for component in reversed((path, *path.parents)):
        try:
            mode = component.lstat().st_mode
        except FileNotFoundError:
            return "not installed"
        if stat.S_ISLNK(mode):
            return f"symlink component: {component}"
        if not stat.S_ISDIR(mode):
            return f"not a directory: {component}"
    for keep in protected:
        if path == keep or path in keep.parents or keep in path.parents:
            return f"overlaps required path: {keep}"
    for mounted in mounts:
        if mounted == path or path in mounted.parents:
            return f"contains mounted directory: {mounted}"
    return None


def record_command(command: list[str]) -> dict:
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    return {
        "command": command,
        "exit_code": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def write_report(output: Path, report: dict) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=output.parent, delete=False
    ) as stream:
        temporary = Path(stream.name)
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    try:
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def run_phase(
    phase: str, env: dict[str, str], checkpoint=lambda report: None
) -> tuple[dict, int]:
    report = {
        "schema": "hepta-scoped-runner-disk.v1",
        "phase": phase,
        "status": "running",
        "runner_environment": env.get("RUNNER_ENVIRONMENT"),
        "runner_os": env.get("RUNNER_OS"),
        "cleanup": [],
        "snapshots": {},
    }
    if not hosted_linux(env):
        report["status"] = "skipped"
        report["reason"] = (
            "cleanup and capacity policy apply only to GitHub-hosted Linux"
        )
        checkpoint(report)
        return report, 0
    locations = None
    try:
        if phase not in ("prepare", "after-tests"):
            raise ValueError(f"unknown disk-observation phase: {phase}")
        locations = locations_from_env(env)
        report["snapshots"]["before" if phase == "prepare" else "after-tests"] = (
            disk_snapshot(locations)
        )
        checkpoint(report)
        if phase == "prepare":
            protected = protected_paths(env, locations)
            mounts = mount_points()
            report["preserved_paths"] = [str(path) for path in protected]
            for path in CLEANUP_ROOTS:
                item = {
                    "path": str(path),
                    "skip_reason": cleanup_skip_reason(path, protected, mounts),
                }
                report["cleanup"].append(item)
                checkpoint(report)
                if item["skip_reason"]:
                    continue
                item["size_before"] = record_command(
                    ["sudo", "-n", "du", "-sk", "--", str(path)]
                )
                # Recheck after the diagnostic command before any removal.
                item["skip_reason"] = cleanup_skip_reason(
                    path, protected, mount_points()
                )
                if item["skip_reason"]:
                    checkpoint(report)
                    continue
                item["removal"] = record_command(
                    [
                        "sudo",
                        "-n",
                        "rm",
                        "-rf",
                        "--one-file-system",
                        "--preserve-root=all",
                        "--",
                        str(path),
                    ]
                )
                checkpoint(report)
                if item["removal"]["exit_code"]:
                    raise RuntimeError(f"SDK directory removal failed: {path}")
            report["snapshots"]["after"] = disk_snapshot(locations)
            report["capacity"] = capacity_check(report["snapshots"]["after"])
            if not report["capacity"]["passed"]:
                raise RuntimeError(
                    "less than 6 GiB available in workspace or runner temp"
                )
        else:
            target = Path(env.get("CARGO_TARGET_DIR", "target"))
            if not target.is_absolute():
                target = locations["workspace"] / "codex-rs" / target
            if target.is_dir():
                report["target_size"] = record_command(["du", "-sk", "--", str(target)])
        report["status"] = "passed"
    except (OSError, ValueError, RuntimeError) as error:
        report["status"] = "failed"
        report["error"] = str(error)
        if (
            phase == "prepare"
            and locations is not None
            and "after" not in report["snapshots"]
        ):
            try:
                report["snapshots"]["after"] = disk_snapshot(locations)
            except OSError as snapshot_error:
                report["after_snapshot_error"] = str(snapshot_error)
    checkpoint(report)
    return report, 0 if report["status"] == "passed" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("prepare", "after-tests"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    report, code = run_phase(
        args.phase, dict(os.environ), lambda value: write_report(args.output, value)
    )
    print(json.dumps(report, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
