#!/usr/bin/env python3
"""Format repository sources or check that they are already formatted."""

import argparse
import hashlib
import re
import stat
import os
import shlex
import subprocess
import sys
import json

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 uses Cargo for Rust edition metadata.
    tomllib = None
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]

FROZEN_ARTIFACT_MANIFEST = ".github/format-frozen-artifacts.json"


def _read_frozen_regular_file(path: str, *, limit: int) -> bytes:
    """Reject observed links in a bounded read of a quiescent trusted checkout."""
    root = REPO_ROOT.resolve()
    absolute = root / path
    current = root
    for part in Path(path).parts:
        current /= part
        if current.is_symlink():
            raise ValueError(f"frozen formatting path is a symlink: {path!r}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(absolute, flags)
        with os.fdopen(descriptor, "rb") as source:
            before = os.fstat(source.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise ValueError(
                    f"frozen formatting input is not a regular single-link file: {path!r}"
                )
            data = source.read(limit + 1)
            after = os.fstat(source.fileno())
        if len(data) > limit:
            raise ValueError(
                f"frozen formatting input exceeds its size bound: {path!r}"
            )
        identity = lambda value: (
            value.st_dev,
            value.st_ino,
            value.st_size,
            value.st_mtime_ns,
        )
        if identity(before) != identity(after) or len(data) != after.st_size:
            raise ValueError(f"frozen formatting input changed while read: {path!r}")
        return data
    except OSError as error:
        raise ValueError(
            f"cannot read frozen formatting input {path!r}: {error.strerror}"
        ) from error


def frozen_rust_artifacts() -> frozenset[str]:
    """Validate exact sealed evidence before excluding it from a formatter.

    This is a reviewed integrity policy, not a directory exemption. A Cargo
    ancestor is an additional registration guard, not a complete active-source
    detector: reviewed provenance determines which exact files are historical.
    Concurrent path replacement is outside this formatter's checkout contract.
    The policy itself is mandatory.
    """
    try:
        document = json.loads(
            _read_frozen_regular_file(FROZEN_ARTIFACT_MANIFEST, limit=1 << 20)
        )
    except (ValueError, UnicodeError) as error:
        raise ValueError(f"invalid frozen formatting manifest: {error}") from error
    if (
        not isinstance(document, dict)
        or document.get("schema") != "hepta.format-frozen-rust.v1"
        or not isinstance(document.get("entries"), list)
    ):
        raise ValueError("invalid frozen formatting manifest schema")
    paths = set()
    for entry in document["entries"]:
        if not isinstance(entry, dict) or set(entry) != {
            "path",
            "sha256",
            "git_blob_sha1",
            "reason",
        }:
            raise ValueError("invalid frozen formatting entry fields")
        path = entry["path"]
        if (
            not isinstance(path, str)
            or not path.startswith("qualification/")
            or not path.endswith(".rs")
            or any(character in path for character in "\\\x00*?[]{}")
            or any(part in {"", ".", ".."} for part in path.split("/"))
            or Path(path).as_posix() != path
        ):
            raise ValueError(
                "frozen formatting entries must be exact relative qualification Rust paths"
            )
        if path in paths:
            raise ValueError(f"duplicate frozen formatting artifact: {path!r}")
        if (
            not isinstance(entry["sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is None
            or not isinstance(entry["git_blob_sha1"], str)
            or re.fullmatch(r"[0-9a-f]{40}", entry["git_blob_sha1"]) is None
            or not isinstance(entry["reason"], str)
            or not entry["reason"].strip()
        ):
            raise ValueError(f"invalid frozen formatting seal: {path!r}")
        root = REPO_ROOT.resolve()
        for parent in (root / path).parents:
            if not parent.is_relative_to(root):
                break
            if (parent / "Cargo.toml").exists():
                raise ValueError(
                    f"active Cargo source cannot be frozen from formatting: {path!r}"
                )
        data = _read_frozen_regular_file(path, limit=16 << 20)
        blob = hashlib.sha1(
            b"blob " + str(len(data)).encode("ascii") + b"\0" + data
        ).hexdigest()
        if (
            hashlib.sha256(data).hexdigest() != entry["sha256"]
            or blob != entry["git_blob_sha1"]
        ):
            raise ValueError(
                f"sealed artifact changed; preserve its original bytes: {path!r}"
            )
        paths.add(path)
    return frozenset(paths)


@dataclass(frozen=True)
class Command:
    args: tuple[str, ...]
    cwd: Path = REPO_ROOT


@dataclass(frozen=True)
class FormatterGroup:
    name: str
    commands: tuple[Command, ...]


@dataclass(frozen=True)
class FormatterResult:
    name: str
    output: str
    returncode: int


def just_formatter_group(*, check: bool) -> FormatterGroup:
    args = ["just", "--unstable", "--fmt"]
    if check:
        args.append("--check")
    return FormatterGroup("Just", (Command(tuple(args)),))


def rust_formatter_group(*, check: bool) -> FormatterGroup:
    args = ["cargo", "fmt", "--", "--config", "imports_granularity=Item"]
    if check:
        args.append("--check")
    command = Command(tuple(args), REPO_ROOT / "codex-rs")
    return FormatterGroup("Rust", (command,))


def buildifier_formatter_group(
    *, check: bool, paths: list[str] | None = None
) -> FormatterGroup:
    repository_files = (
        [os.fsencode(path) for path in paths]
        if paths is not None
        else subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=REPO_ROOT,
        ).split(b"\0")
    )
    buildifier_files: list[str] = []
    for encoded_path in repository_files:
        if not encoded_path:
            continue
        path = Path(os.fsdecode(encoded_path))
        name = path.name
        if (
            name in {"BUILD", "WORKSPACE", "MODULE.bazel"}
            or name.startswith(("BUILD.", "WORKSPACE."))
            or name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
            or ".bzl." in name
            or ".sky." in name
        ):
            buildifier_files.append(path.as_posix())
    buildifier_files.sort()

    # Invoke DotSlash explicitly because Windows does not honor shebangs.
    buildifier_args = [
        "dotslash",
        str(REPO_ROOT / "tools" / "buildifier"),
        "-mode=check" if check else "-mode=fix",
        "-lint=off",
        *buildifier_files,
    ]
    return FormatterGroup("Bazel/Starlark", (Command(tuple(buildifier_args)),))


def python_sdk_formatter_group(
    *, check: bool, paths: list[str] | None = None
) -> FormatterGroup:
    # Each `--project` retains its local dependency and Ruff configuration context.
    uv_run_args = [
        "uv",
        "run",
        "--frozen",
        "--project",
        "sdk/python",
        "--only-group",
        "format",
    ]
    format_args = [
        *uv_run_args,
        "ruff",
        "format",
    ]
    if check:
        format_args.append("--check")
        # `ruff check --diff` reports lint-driven rewrites without changing files.
        # It is the check-mode counterpart of `--fix --fix-only`, not a full lint gate.
        lint_args = ["ruff", "check", "--diff"]
    else:
        # Ruff's lint fixer and formatter are separate passes: the first applies
        # fixable lint rewrites, while the second formats source layout.
        lint_args = ["ruff", "check", "--fix", "--fix-only"]

    return FormatterGroup(
        "Python SDK",
        (
            Command(
                (
                    *uv_run_args,
                    *lint_args,
                    *(paths if paths is not None else ["sdk/python"]),
                )
            ),
            Command((*format_args, *(paths if paths is not None else ["sdk/python"]))),
        ),
    )


def python_scripts_formatter_group(
    *, check: bool, paths: list[str] | None = None
) -> FormatterGroup:
    # The SDK and internal scripts intentionally use separate project roots so
    # uv and Ruff retain each project's configuration context.
    args = [
        "uv",
        "run",
        "--frozen",
        "--project",
        "scripts",
        "ruff",
        "format",
    ]
    if check:
        args.append("--check")
    args.extend(paths if paths is not None else ["scripts", ".github"])
    return FormatterGroup("Python scripts", (Command(tuple(args)),))


def formatter_groups(*, check: bool) -> tuple[FormatterGroup, ...]:
    frozen_rust_artifacts()
    return (
        just_formatter_group(check=check),
        rust_formatter_group(check=check),
        buildifier_formatter_group(check=check),
        python_sdk_formatter_group(check=check),
        python_scripts_formatter_group(check=check),
    )


def run_formatter_group(group: FormatterGroup) -> FormatterResult:
    """Run one formatter group sequentially and return its buffered output."""
    commands: list[Command] = []
    for command in group.commands:
        prefix = command.args[:-1]
        if (
            group.name == "Rust"
            and prefix
            and prefix[0] == "rustfmt"
            and "--check" in prefix
            and prefix[-1] == "--"
            and commands
        ):
            previous = commands[-1]
            combined = (*previous.args, command.args[-1])
            # Keep configuration/toolchain context and leave room for quoting
            # within Windows command-line limits. Only checks may examine
            # more selected files after a formatting error.
            if (
                previous.cwd == command.cwd
                and previous.args[: len(prefix)] == prefix
                and Path(previous.args[-1]).parent == Path(command.args[-1]).parent
                and sum(2 * len(os.fsencode(arg)) + 3 for arg in combined) <= 16000
            ):
                commands[-1] = Command(combined, command.cwd)
                continue
        commands.append(command)

    for command in commands:
        try:
            process = subprocess.run(
                command.args,
                cwd=command.cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
        except OSError as error:
            output = f"$ {shlex.join(command.args)}\n{error}\n"
            return FormatterResult(group.name, output, 1)

        if process.returncode != 0:
            output = f"$ {shlex.join(command.args)}\n{process.stdout}"
            if process.stdout and not process.stdout.endswith("\n"):
                output += "\n"
            return FormatterResult(group.name, output, process.returncode)

    return FormatterResult(group.name, "", 0)


def changed_paths(base: str | None = None) -> list[str]:
    """Include staged, unstaged and untracked inputs; preserve literal filenames."""
    revision = "HEAD"
    if base is not None:
        revision = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}"],
            cwd=REPO_ROOT,
            text=True,
        ).strip()
    commands = [
        [
            "git",
            "diff",
            "--name-only",
            "--diff-filter=ACDMRT",
            "--no-renames",
            "-z",
            revision,
            "--",
        ],
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
    ]
    values = set()
    for command in commands:
        for raw in subprocess.check_output(command, cwd=REPO_ROOT).split(b"\0"):
            if not raw:
                continue
            value = os.fsdecode(raw)
            path = REPO_ROOT / value
            if not path.resolve().is_relative_to(REPO_ROOT.resolve()):
                raise ValueError(f"format input escapes repository: {value!r}")
            config_removed = not path.exists() and path.name in {
                "pyproject.toml",
                "ruff.toml",
                ".ruff.toml",
                "rustfmt.toml",
                ".rustfmt.toml",
            }
            if path.is_file() or config_removed:
                values.add(value)
    return sorted(values)


def rust_file_command(
    path: str, *, check: bool, editions: dict[Path, str] | None = None
) -> Command:
    manifest = next(
        (
            parent / "Cargo.toml"
            for parent in (REPO_ROOT / path).parents
            if (parent / "Cargo.toml").is_file() and parent.is_relative_to(REPO_ROOT)
        ),
        None,
    )
    edition = "2021"
    if manifest is not None and editions is not None and manifest in editions:
        edition = editions[manifest]
    elif manifest is not None and tomllib is None:
        metadata = json.loads(
            subprocess.check_output(
                [
                    "cargo",
                    "metadata",
                    "--no-deps",
                    "--format-version=1",
                    "--manifest-path",
                    str(manifest),
                ],
                cwd=REPO_ROOT,
                text=True,
            )
        )
        package = next(
            row
            for row in metadata["packages"]
            if Path(row["manifest_path"]) == manifest
        )
        edition = package["edition"]
    elif manifest is not None:
        package = tomllib.loads(manifest.read_text())["package"]
        edition = package.get("edition", "2015")
        if isinstance(edition, dict):
            if edition.get("workspace") is not True:
                raise ValueError(f"invalid inherited Rust edition in {manifest}")
            explicit = package.get("workspace")
            candidates = (
                [manifest.parent / explicit / "Cargo.toml"]
                if explicit is not None
                else [
                    parent / "Cargo.toml"
                    for parent in manifest.parents
                    if parent.is_relative_to(REPO_ROOT)
                ]
            )
            for candidate in candidates:
                if not candidate.resolve().is_relative_to(REPO_ROOT.resolve()):
                    raise ValueError("Rust workspace escapes repository")
                if not candidate.is_file():
                    continue
                document = tomllib.loads(candidate.read_text())
                if "workspace" in document:
                    edition = document["workspace"].get("package", {}).get("edition")
                    if not isinstance(edition, str):
                        raise ValueError(f"workspace edition missing in {candidate}")
                    break
            else:
                raise ValueError(f"owning Rust workspace missing for {manifest}")
    if manifest is not None and editions is not None:
        editions[manifest] = str(edition)
    args = [
        "rustfmt",
        "--edition",
        str(edition),
        "--config",
        "imports_granularity=Item,skip_children=true",
    ]
    if check:
        args.append("--check")
    source = (REPO_ROOT / path).resolve()
    if not source.is_relative_to(REPO_ROOT.resolve()):
        raise ValueError("Rust formatting source escapes repository")
    # rustup selects a pinned toolchain from the process working directory,
    # not the filename passed to rustfmt. Preserve the owning crate's context.
    directory = manifest.parent if manifest is not None else source.parent
    return Command((*args, "--", str(source)), directory)


def formatting_configuration_changed(path: str, base: str | None = None) -> bool:
    """Dependency metadata alone does not change Ruff rules or their scope."""
    if Path(path).name != "pyproject.toml" or tomllib is None:
        return True
    before = subprocess.run(
        ["git", "show", f"{base or 'HEAD'}:{path}"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
    )
    if before.returncode:
        return True
    try:
        previous_document = tomllib.loads(before.stdout)
        current_document = tomllib.loads((REPO_ROOT / path).read_text())
        previous = (
            previous_document.get("tool", {}).get("ruff", {}),
            previous_document.get("project", {}).get("requires-python"),
        )
        current = (
            current_document.get("tool", {}).get("ruff", {}),
            current_document.get("project", {}).get("requires-python"),
        )
    except (ValueError, OSError):
        return True
    return previous != current


def rust_configuration_scope(paths: list[str]) -> list[str]:
    """Expand changed Rust configuration to its subtree, never unrelated crates.

    Include tracked and untracked source, but never generated/ignored build
    output or deleted files. A removed configuration still changes its subtree.
    Explicit --all remains the Cargo-workspace formatting entry point.
    """
    roots = {
        Path(path).parent
        for path in paths
        if Path(path).name in {"rustfmt.toml", ".rustfmt.toml"}
    }
    selected = {path for path in paths if path.endswith(".rs")}
    if roots:
        inventory = subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=REPO_ROOT,
        )
        for raw in inventory.split(b"\0"):
            value = os.fsdecode(raw)
            source = Path(value)
            if source.suffix != ".rs" or not any(
                source.is_relative_to(root) for root in roots
            ):
                continue
            target = REPO_ROOT / source
            if not target.resolve().is_relative_to(REPO_ROOT.resolve()):
                raise ValueError(f"Rust format input escapes repository: {value!r}")
            if target.is_file():
                selected.add(value)
    return sorted(selected)


def scoped_formatter_groups(
    paths: list[str], *, check: bool, base: str | None = None
) -> tuple[FormatterGroup, ...]:
    frozen = frozen_rust_artifacts()
    groups = []
    if "justfile" in paths:
        groups.append(just_formatter_group(check=check))
    rust = [path for path in rust_configuration_scope(paths) if path not in frozen]
    if rust:
        # Share edition discovery within this batch; the next call rereads edits.
        editions: dict[Path, str] = {}
        groups.append(
            FormatterGroup(
                "Rust",
                tuple(
                    rust_file_command(path, check=check, editions=editions)
                    for path in rust
                ),
            )
        )
    build = [
        path
        for path in paths
        if Path(path).name in {"BUILD", "WORKSPACE", "MODULE.bazel"}
        or Path(path).name.startswith(("BUILD.", "WORKSPACE."))
        or path.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
        or ".bzl." in Path(path).name
        or ".sky." in Path(path).name
    ]
    if build:
        groups.append(buildifier_formatter_group(check=check, paths=build))
    for roots, factory in (
        (("sdk/python",), python_sdk_formatter_group),
        (("scripts", ".github"), python_scripts_formatter_group),
    ):
        selected = [
            "./" + path
            for path in paths
            if any(path.startswith(directory + "/") for directory in roots)
            and path.endswith((".py", ".pyi"))
        ]
        directories = set()
        for path in paths:
            config = Path(path)
            if config.name not in {"pyproject.toml", "ruff.toml", ".ruff.toml"}:
                continue
            if config.parent == Path("."):
                owners = roots
            elif any(path.startswith(directory + "/") for directory in roots):
                owners = (config.parent.as_posix(),)
            else:
                continue
            if formatting_configuration_changed(path, base):
                directories.update(owners)
        # A nested configuration affects its subtree, not unrelated toolchains.
        scopes = sorted(
            value
            for value in directories
            if not any(
                value != other and value.startswith(other + "/")
                for other in directories
            )
        )
        selected = [
            path
            for path in selected
            if not any(path[2:].startswith(scope + "/") for scope in scopes)
        ]
        if scopes or selected:
            groups.append(factory(check=check, paths=[*scopes, *selected]))
    return tuple(groups)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="check formatting without modifying files",
    )
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument(
        "--all", action="store_true", help="format/check the full repository"
    )
    scope.add_argument(
        "--base",
        help="include committed changes since this exact base, plus local edits",
    )
    args = parser.parse_args()
    try:
        groups = (
            formatter_groups(check=args.check)
            if args.all
            else scoped_formatter_groups(
                changed_paths(args.base), check=args.check, base=args.base
            )
        )
    except (ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"Cannot determine formatting scope: {error}\n")
    if not groups:
        print(
            "No changed files need formatting. Use --all for a full repository check."
        )
        return 0

    failures: list[str] = []
    with ThreadPoolExecutor(max_workers=len(groups)) as executor:
        futures = [executor.submit(run_formatter_group, group) for group in groups]
        for future in as_completed(futures):
            result = future.result()
            if result.returncode != 0:
                failures.append(result.name)
                print(f"==> {result.name} formatter failed", file=sys.stderr)
                print(result.output, end="", file=sys.stderr)

    if failures:
        print(f"Formatting failed: {', '.join(failures)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
