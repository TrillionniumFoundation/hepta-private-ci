#!/usr/bin/env python3
"""Check cargo-fmt --all inputs within Windows' command-line limit.

Follow Rust 1.96's all-target and local path dependency discovery. Each rustfmt
batch retains the original cwd, edition, --check and child-module traversal.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


MAX_COMMAND_UNITS = 16_000


def load_metadata(cwd: Path, manifest: Path | None) -> dict:
    command = [
        os.environ.get("CARGO", "cargo"),
        "metadata",
        "--format-version",
        "1",
        "--no-deps",
    ]
    if manifest is not None:
        command.extend(["--manifest-path", str(manifest)])
    # Match cargo-fmt's offline-first discovery and normal fallback. The workflow
    # retains its original clean-worktree guard and locked native test commands.
    for extra in (["--offline"], []):
        try:
            result = subprocess.run(
                command + extra,
                cwd=cwd,
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            metadata = json.loads(result.stdout)
            if not isinstance(metadata.get("packages"), list):
                raise ValueError("Cargo metadata has no packages list")
            return metadata
        except (OSError, subprocess.CalledProcessError, ValueError) as error:
            detail = getattr(error, "stderr", None) or str(error)
    raise RuntimeError(f"Cargo metadata failed for {manifest or cwd}: {detail}")


def collect_targets(cwd: Path) -> dict[str, str]:
    targets = {}
    visited = set()

    def visit(manifest: Path | None) -> None:
        metadata = load_metadata(cwd, manifest)
        packages = metadata["packages"]
        manifests = {str(Path(package["manifest_path"])) for package in packages}
        for package in packages:
            for target in package["targets"]:
                path = Path(target["src_path"])
                try:
                    path = path.resolve(strict=True)
                except OSError:
                    pass  # cargo-fmt likewise retains a path that cannot canonicalize.
                targets.setdefault(str(path), target["edition"])
            for dependency in package["dependencies"]:
                if dependency.get("path") is None or dependency["name"] in visited:
                    continue
                dependency_manifest = Path(dependency["path"]) / "Cargo.toml"
                if (
                    dependency_manifest.exists()
                    and str(dependency_manifest) not in manifests
                ):
                    visited.add(dependency["name"])
                    visit(dependency_manifest)

    visit(None)
    if not targets:
        raise RuntimeError("Failed to find targets")
    return targets


def command_units(command: list[str]) -> int:
    # Include Windows quoting, surrogate pairs, and the terminating NUL.
    return len(subprocess.list2cmdline(command).encode("utf-16-le")) // 2 + 1


def format_commands(
    targets: dict[str, str], rustfmt: str, *, limit: int = MAX_COMMAND_UNITS
) -> list[list[str]]:
    by_edition = {}
    for path, edition in sorted(targets.items()):
        by_edition.setdefault(edition, []).append(path)
    commands = []
    for edition, paths in sorted(by_edition.items()):
        suffix = ["--edition", edition, "--check"]
        batch = []
        for path in paths:
            if command_units([rustfmt, path, *suffix]) > limit:
                raise RuntimeError(
                    f"One rustfmt input exceeds the command-line budget: {path}"
                )
            if batch and command_units([rustfmt, *batch, path, *suffix]) > limit:
                commands.append([rustfmt, *batch, *suffix])
                batch = []
            batch.append(path)
        if batch:
            commands.append([rustfmt, *batch, *suffix])
    return commands


def run_check(cwd: Path, rustfmt: str) -> int:
    targets = collect_targets(cwd)
    commands = format_commands(targets, rustfmt)
    print(
        f"Checking all {len(targets)} cargo-fmt targets in {len(commands)} batches; "
        f"maximum command length {max(map(command_units, commands))} UTF-16 units",
        flush=True,
    )
    failure = 0
    for command in commands:
        try:
            status = subprocess.call(command, cwd=cwd)
        except OSError as error:
            print(f"rustfmt could not start: {error}", file=sys.stderr)
            status = 1
        if status and not failure:
            failure = status if status > 0 else 1
    return failure


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rustfmt", required=True)
    args = parser.parse_args(argv)
    try:
        return run_check(Path.cwd(), args.rustfmt)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(f"Full Cargo formatting check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
