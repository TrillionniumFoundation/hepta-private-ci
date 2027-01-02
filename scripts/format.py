#!/usr/bin/env python3
"""Format repository sources or check that they are already formatted."""

import argparse
import hashlib
import os
import shlex
import stat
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


def is_buildifier_input(path: Path | str) -> bool:
    return is_bazel_source(path)


# These exact upstream bytes are syntax-highlighting test inputs, not Rust
# implementation. Some deliberately contain invalid syntax. The original Git
# blob IDs and commits are recorded in the vendor's HEPTA_VERBATIM_FIXTURES.json.
# Any change needs a new explicit review; neither a directory nor a glob is exempt.
VERBATIM_FIXTURE_PREFIX = "codex-rs/third_party/syntect-5.3.0-maintained-codec/testdata"
VERBATIM_FIXTURES = {
    f"{VERBATIM_FIXTURE_PREFIX}/Packages/Rust/syntax_test_rust.rs": (
        "12cc528a46e2681af786bd1a024b64517a616ab9191829f81aa548b18c14d9f3",
        37068,
    ),
    f"{VERBATIM_FIXTURE_PREFIX}/issue28.rs": (
        "2f660b2c5a8739bbe90545cb45f218fae6a7d2a902e044274042092aee605017",
        28,
    ),
    f"{VERBATIM_FIXTURE_PREFIX}/issue33.rs": (
        "579e35846711308d28bd6cb02476a0b1c96ae2aede50105e6bc8dbc0a80ced8f",
        215,
    ),
    f"{VERBATIM_FIXTURE_PREFIX}/parser.rs": (
        "8b21ecd498165716362abea58cc8904ba8b9b02c8983d45cb501194585a93ae6",
        243245,
    ),
    f"{VERBATIM_FIXTURE_PREFIX}/spacegray/fileicons-test/rust.rs": (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        0,
    ),
}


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


def verified_verbatim_fixture_paths() -> frozenset[str]:
    """Identify exact test-input bytes, rejecting drift before any formatter runs."""
    root = REPO_ROOT.resolve()
    prefix = Path(VERBATIM_FIXTURE_PREFIX)
    for relative, (expected_sha256, expected_size) in VERBATIM_FIXTURES.items():
        path = Path(relative)
        if (
            path.is_absolute()
            or ".." in path.parts
            or "\\" in relative
            or path.as_posix() != relative
            or not path.is_relative_to(prefix)
        ):
            raise ValueError(
                f"verbatim fixture path escapes its fixed prefix: {relative!r}"
            )
        source = root / path
        try:
            resolved = source.resolve(strict=True)
            if not resolved.is_relative_to(root / prefix) or any(
                parent.is_symlink()
                for parent in (source, *source.parents)
                if parent.is_relative_to(root)
            ):
                raise ValueError(
                    f"verbatim fixture path escapes or aliases: {relative!r}"
                )
            if not source.is_file() or source.stat().st_size != expected_size:
                raise ValueError(f"verbatim fixture bytes changed: {relative!r}")
            if hashlib.sha256(source.read_bytes()).hexdigest() != expected_sha256:
                raise ValueError(f"verbatim fixture bytes changed: {relative!r}")
        except OSError as error:
            raise ValueError(
                f"cannot verify verbatim fixture {relative!r}: {error}"
            ) from error
    return frozenset(VERBATIM_FIXTURES)


# This checkpoint records a partial, immutable view of an older Rust tree.
# Its Cargo manifests intentionally inherit metadata from a workspace that was
# not copied. Verify its reviewed manifest and exact source bytes; do not invent
# a workspace or rewrite historical evidence with today's rustfmt.
FROZEN_SOURCE_SNAPSHOTS = {
    "qualification/hcsn_implicit_control_20261208/CHECKPOINT_MANIFEST.json": (
        "4485f1680b898f8bcbf19c32256b6c423d989e4042e5275f403d1a0adfe4e561",
        154174,
        "repo_audit/main_src",
    ),
}


# The original research execution record binds this exact standalone Rust
# source. Preserve both the failed first attempt and the recorded final bytes;
# this is an integrity check, not a claim of new execution qualification.
FROZEN_EXECUTION_SOURCE_RECORDS = {
    "qualification/hcsn_continuous_flow_20261209/math/dual_contact/RUST_TEST.json": (
        "fe7a9187f7f404968107ebc0af6b17dcf08a2b591db72bead402f92442815ad5",
        737,
        "operator.rs",
        4887,
    ),
}


def _frozen_snapshot_bytes(
    relative: str, expected_sha256: str, expected_size: int
) -> bytes:
    root = REPO_ROOT.resolve()
    path = Path(relative)
    if (
        path.is_absolute()
        or ".." in path.parts
        or "\\" in relative
        or path.as_posix() != relative
    ):
        raise ValueError(f"frozen snapshot path is not canonical: {relative!r}")
    source = root / path
    try:
        resolved = source.resolve(strict=True)
        if not resolved.is_relative_to(root) or any(
            parent.is_symlink()
            for parent in (source, *source.parents)
            if parent.is_relative_to(root)
        ):
            raise ValueError(f"frozen snapshot path escapes or aliases: {relative!r}")
        if not source.is_file() or source.stat().st_size != expected_size:
            raise ValueError(f"frozen snapshot bytes changed: {relative!r}")
        data = source.read_bytes()
        if (
            len(data) != expected_size
            or hashlib.sha256(data).hexdigest() != expected_sha256
        ):
            raise ValueError(f"frozen snapshot bytes changed: {relative!r}")
        return data
    except OSError as error:
        raise ValueError(
            f"cannot verify frozen snapshot {relative!r}: {error}"
        ) from error


# These existing publication/source manifests preserve exact historical Rust.
# Their paths, sizes and bytes are reviewed individually; this is not a directory
# exemption. New files remain normal formatter inputs, and changed or missing
# recorded evidence fails before either formatting or check mode starts.
# Values are: manifest SHA256, bytes, source root, records key, filename key.
# A None filename key means that the original records are a path-keyed mapping.
FROZEN_RUST_SOURCE_CATALOGS = {
    "qualification/hcsn_continuous_flow_20261209/SOURCE_MANIFEST.json": (
        "572386c4e27b13cd538954baed98a51bd34823502df4a8cc8b912848b4fc3af1",
        275873,
        "qualification/hcsn_continuous_flow_20261209",
        "files",
        "path",
    ),
    "qualification/hcsn_reset_identification_20261204/fit53_encoder_contract/DELIVERY_MANIFEST.json": (
        "3cb0fc5b69ebc948fd7049a74a9294b57116ec88b30d7a21d39ed0c3215cb3f4",
        3342,
        "qualification/hcsn_reset_identification_20261204/fit53_encoder_contract",
        "files",
        "path",
    ),
    "qualification/hcsn_reset_identification_20261204/fit53_observability/DELIVERY_MANIFEST.json": (
        "291c2d3d54d03dae3c8a729151f7575f63e3b2d297d0a4bd08db5a59a921a30b",
        3181,
        "qualification/hcsn_reset_identification_20261204/fit53_observability",
        "files",
        "path",
    ),
    "qualification/pft-anchored-head-20261210/continuation/manifest.json": (
        "83baa50b9d1a6f77a0421a64b0d992c2fdd1ec103022cc960614dd7b5a6c4a55",
        15941,
        "qualification/pft-anchored-head-20261210/continuation",
        "files",
        None,
    ),
    "qualification/rust-consolidation/historical-diagnostics/7d321397fda8b06afda8f29d7ef71520995d5f12/manifest.json": (
        "845f67ba581f1864de4fffc1d50230f9bd4baac2cf0fc0a608e4e681ef310644",
        17676,
        "qualification/rust-consolidation/historical-diagnostics/7d321397fda8b06afda8f29d7ef71520995d5f12",
        "archived",
        "source_path",
    ),
    "qualification/wsp-ndu-cost-contract-20261204/bundle/MANIFEST.json": (
        "494fa8f3853bc59c19353b169862511528aa80ff696aa13363eb50c62e043ab9",
        25554,
        "qualification/wsp-ndu-cost-contract-20261204/bundle",
        "files",
        "path",
    ),
    "qualification/wsp_fit53_fixed64_reference_20261204/qualified_support/COMPILED_SOURCE_MANIFEST_V1.json": (
        "a293d5aca43aaeebfff5991d7986743d8b967d3bf062219042d6ea71dacb8f58",
        3879,
        "qualification/wsp_fit53_fixed64_reference_20261204/reader_source",
        "files",
        "path",
    ),
    "qualification/wsp_joint_q91_blind256_20261205/FILE_MANIFEST.json": (
        "6f646f5b7a40ea5c260a9101c8a178b810ad6af40745898dbc8f8a495913db1e",
        35968,
        "qualification/wsp_joint_q91_blind256_20261205",
        "files",
        "path",
    ),
    "qualification/wsp_ndu_cost_only_20261204/MANIFEST.json": (
        "f332dff60d425975581352d2fafcd4ad87edf3ae2490d5fa1bda8ec23f464749",
        8923,
        "qualification/wsp_ndu_cost_only_20261204",
        "files",
        None,
    ),
    "qualification/wsp_physics_factorial_train64_20261205/MANIFEST.json": (
        "7fca61074567894feb8dd8fccad6cf3534a01fc1b6bac0478b84f9e807aad520",
        47819,
        "qualification/wsp_physics_factorial_train64_20261205",
        "files",
        "path",
    ),
    "qualification/wsp_safe_q_blind256_20261205/FILE_MANIFEST.json": (
        "14f33770fddbc604b48b6db1f5813b8fe7beb205aac7df0dd29aa197e73cffef",
        15870,
        "qualification/wsp_safe_q_blind256_20261205",
        "files",
        "path",
    ),
    "qualification/wsp_structured_weight_research_20261203/CONTINUATION_MANIFEST.json": (
        "7b7509a949f33d7240f6f19755953f59e36162b92d21fe2fa3aed17c1c17a9bb",
        199874,
        "qualification/wsp_structured_weight_research_20261203",
        "files",
        "path",
    ),
}


def _verified_frozen_catalog_paths() -> set[str]:
    verified = set()
    for relative, (
        digest,
        size,
        source_root,
        records_key,
        filename_key,
    ) in FROZEN_RUST_SOURCE_CATALOGS.items():
        manifest = json.loads(_frozen_snapshot_bytes(relative, digest, size))
        prefix = Path(source_root)
        if not prefix.is_relative_to(Path("qualification")):
            raise ValueError(
                f"frozen source catalog escapes qualification: {relative!r}"
            )
        records = manifest[records_key]
        entries = (
            records.items()
            if filename_key is None
            else ((entry[filename_key], entry) for entry in records)
        )
        seen = set()
        for name, expected in entries:
            if not isinstance(name, str):
                raise ValueError(f"invalid frozen source name in {relative!r}")
            if not name.endswith(".rs"):
                continue
            path = (prefix / name).as_posix()
            if path in seen:
                raise ValueError(f"duplicate frozen source path: {path!r}")
            seen.add(path)
            _frozen_snapshot_bytes(path, expected["sha256"], expected["bytes"])
            verified.add(path)
        if not seen:
            raise ValueError(f"frozen source catalog contains no Rust: {relative!r}")
        verified.add(relative)
    return verified


def verified_frozen_snapshot_paths() -> frozenset[str]:
    """Keep exact historical source under its existing checkpoint integrity gate."""
    verified = _verified_frozen_catalog_paths()
    for relative, (
        digest,
        size,
        source,
        source_size,
    ) in FROZEN_EXECUTION_SOURCE_RECORDS.items():
        record = json.loads(_frozen_snapshot_bytes(relative, digest, size))
        path = (Path(relative).parent / source).as_posix()
        _frozen_snapshot_bytes(path, record["final_source_hash"], source_size)
        verified.update((relative, path))
    for relative, (digest, size, prefix) in FROZEN_SOURCE_SNAPSHOTS.items():
        manifest = json.loads(_frozen_snapshot_bytes(relative, digest, size))
        if manifest["schema"] != "hcsn.research-checkpoint.v1":
            raise ValueError(f"unexpected frozen snapshot schema: {relative!r}")
        verified.add(relative)
        directory = Path(relative).parent
        for name, expected in manifest["files"].items():
            if not Path(name).is_relative_to(Path(prefix)):
                continue
            path = (directory / name).as_posix()
            if expected["storage"] != "browsable":
                if expected["storage"] not in manifest["bundles"]:
                    raise ValueError(f"unknown frozen snapshot storage: {path!r}")
                # Numeric evidence and oversized source can remain bundled.
                # A restored source still has to match the same original bytes.
                source = REPO_ROOT / path
                if not source.exists() and not source.is_symlink():
                    continue
            _frozen_snapshot_bytes(path, expected["sha256"], expected["bytes"])
            verified.add(path)
    return frozenset(verified)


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


def is_bazel_source(path: Path | str) -> bool:
    """Select Starlark inputs while preserving records, logs and prose."""
    path = Path(path)
    name = path.name
    if path.suffix.lower() in {".json", ".log"}:
        return False
    return (
        name in {"BUILD", "WORKSPACE", "MODULE.bazel"}
        or name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
        or ".bzl." in name
        or ".sky." in name
        or (
            name.startswith(("BUILD.", "WORKSPACE."))
            and name.endswith((".bazel", ".bzl", ".sky", ".generated"))
        )
    )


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
    format_paths = {os.fsdecode(path) for path in repository_files if path}
    retained = retained_temporal_reference_paths(
        format_paths
    ) | retained_ndu_research_reference_paths(format_paths)
    buildifier_files: list[str] = []
    for encoded_path in repository_files:
        if not encoded_path:
            continue
        path = Path(os.fsdecode(encoded_path))
        if path.as_posix() not in retained and is_buildifier_input(path):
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
    verified_verbatim_fixture_paths()
    verified_frozen_snapshot_paths()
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


def format_managed_lookup_drivers(
    document: dict, directory: Path, names: set[str]
) -> None:
    """Admit v3 frozen originals while leaving its four authored drivers in scope."""
    drivers = document.get("driver_sources")
    if (
        not isinstance(drivers, list)
        or len(drivers) != len(names)
        or any(
            not isinstance(row, dict)
            or set(row) != {"path", "bytes", "sha256"}
            or not isinstance(row["path"], str)
            or type(row["bytes"]) is not int
            or row["bytes"] <= 0
            or not isinstance(row["sha256"], str)
            or len(row["sha256"]) != 64
            or any(character not in "0123456789abcdef" for character in row["sha256"])
            for row in drivers
        )
        or {row["path"] for row in drivers} != names
    ):
        raise ValueError("invalid retained Rust reference driver inventory")

    # V3 explicitly permits rebinding only the authored drivers' byte count and
    # SHA256 after normal formatting. Pin every other manifest field, including
    # exact original Git identities, historical evidence and derived fragments.
    immutable = {
        **document,
        "driver_sources": [{"path": row["path"]} for row in drivers],
    }
    canonical = json.dumps(
        immutable, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()
    if hashlib.sha256(canonical).hexdigest() != (
        "141a585edf21212684d771afe11d89ba6a617994aada4985d0ef731fc5e1618b"
    ):
        raise ValueError("retained Rust reference immutable authority differs")

    for row in drivers:
        source = REPO_ROOT / directory / row["path"]
        if (
            source.is_symlink()
            or not source.is_file()
            or not source.resolve().is_relative_to(REPO_ROOT.resolve())
        ):
            raise ValueError("invalid retained Rust reference driver path")

    frozen = [
        (Path(row["fixture"]), row)
        for row in document["retained_original_source_files"]
    ]
    gates = [(directory / row["path"], row) for row in document["files"]]
    for relative, row in [*frozen, *gates]:
        source = REPO_ROOT / relative
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or source.is_symlink()
            or not source.is_file()
            or not source.resolve().is_relative_to(REPO_ROOT.resolve())
        ):
            raise ValueError("invalid retained Rust reference source path")
        raw = source.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if (
            len(raw) != row["bytes"]
            or hashlib.sha256(raw).hexdigest() != row["sha256"]
            or ("git_blob" in row and blob != row["git_blob"])
        ):
            raise ValueError(f"retained Rust reference drift: {relative}")


def retained_rust_reference_paths(paths: set[str]) -> set[str]:
    """Keep byte-pinned lookup oracles unchanged, without exempting their directory."""
    directory = Path("hia/tests/fixtures/tabular_grid_lookup")
    names = {
        "fixture.rs",
        "lookup_common.rs",
        "original_lookup.rs",
        "original_types.rs",
    }
    selected = paths & {(directory / name).as_posix() for name in names}
    if not selected:
        return set()

    manifest = REPO_ROOT / directory / "original-reference.json"
    try:
        document = json.loads(manifest.read_bytes())
        if isinstance(document, dict) and document.get("schema") == (
            "codex.hia.tabular-grid.original-rust-reference.v3"
        ):
            format_managed_lookup_drivers(document, directory, names)
            return set()
        if (
            not isinstance(document, dict)
            or document.get("schema")
            != "codex.hia.tabular-grid.original-rust-reference.v1"
            or not isinstance(document.get("files"), list)
        ):
            raise ValueError("invalid retained Rust reference manifest")
        rows = {}
        for row in document["files"]:
            if not isinstance(row, dict) or not isinstance(row.get("path"), str):
                raise ValueError("invalid retained Rust reference entry")
            name = row["path"]
            if Path(name).suffix != ".rs":
                continue
            if name not in names or name in rows:
                raise ValueError("unexpected retained Rust reference entry")
            rows[name] = row
        if set(rows) != names:
            raise ValueError("incomplete retained Rust reference manifest")
        for path in sorted(selected):
            source = REPO_ROOT / path
            if not source.resolve().is_relative_to(REPO_ROOT.resolve()):
                raise ValueError(f"Rust format input escapes repository: {path!r}")
            data = source.read_bytes()
            row = rows[source.name]
            if (
                type(row.get("bytes")) is not int
                or len(data) != row["bytes"]
                or hashlib.sha256(data).hexdigest() != row.get("sha256")
            ):
                raise ValueError(f"retained Rust reference drift: {path}")
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read retained Rust reference: {manifest}") from error
    return selected


def retained_intuition_rust_reference_paths(paths: set[str]) -> set[str]:
    """Preserve the six pinned originals; authored framing stays format input."""
    directory = Path("hia/tests/fixtures/intuition_calibrated")
    originals = {
        "calibrated": "codex-rs/hepta-intuition/src/calibrated.rs",
        "intuition_lib": "codex-rs/hepta-intuition/src/lib.rs",
        "types_bounded": "codex-rs/hepta-types/src/bounded.rs",
        "types_digest": "codex-rs/hepta-types/src/digest.rs",
        "types_fixed": "codex-rs/hepta-types/src/fixed.rs",
        "types_identity": "codex-rs/hepta-types/src/identity.rs",
    }
    expected = {key: (directory / f"{key}_original.rs").as_posix() for key in originals}
    selected = paths & set(expected.values())
    if not selected:
        return set()

    manifest = REPO_ROOT / directory / "manifest.json"
    try:
        document = json.loads(manifest.read_bytes())
        if (
            not isinstance(document, dict)
            or document.get("schema") != "codex.hia.intuition-calibrated-original.v1"
            or document.get("revision") != "c9aecced79779485e57883d3e967137e7a887612"
            or not isinstance(document.get("files"), dict)
            or set(document["files"]) != set(originals)
        ):
            raise ValueError("invalid retained Intuition Rust reference manifest")
        for key, path in expected.items():
            row = document["files"][key]
            if (
                not isinstance(row, dict)
                or row.get("path") != path
                or row.get("original_path") != originals[key]
            ):
                raise ValueError("unexpected retained Intuition Rust reference entry")
            source = REPO_ROOT / path
            if not source.resolve().is_relative_to(REPO_ROOT.resolve()):
                raise ValueError(f"Rust format input escapes repository: {path!r}")
            data = source.read_bytes()
            git_blob = hashlib.sha1(
                b"blob " + str(len(data)).encode("ascii") + b"\0" + data
            ).hexdigest()
            if (
                type(row.get("bytes")) is not int
                or len(data) != row["bytes"]
                or hashlib.sha256(data).hexdigest() != row.get("sha256")
                or git_blob != row.get("git_blob")
            ):
                raise ValueError(f"retained Intuition Rust reference drift: {path}")
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"cannot read retained Intuition Rust reference: {manifest}"
        ) from error
    return selected


def retained_temporal_reference_paths(paths: set[str]) -> set[str]:
    """Admit the complete pinned original before preserving its selected bytes."""
    directory = Path("hia/tests/fixtures/neuron_temporal_trace")
    originals = directory / "originals"
    if not any(Path(path).is_relative_to(originals) for path in paths):
        return set()

    manifest = REPO_ROOT / directory / "manifest.json"
    try:
        raw = manifest.read_bytes()
        if (
            hashlib.sha256(raw).hexdigest()
            != "5f0ce80bbe23d139ebc4b7084b90e33859a8fed97e5e601de070b74549dda69f"
        ):
            raise ValueError("retained Temporal reference manifest changed")
        document = json.loads(raw)
        if (
            document.get("schema") != "codex.hia.neuron-temporal-trace-original.v1"
            or document.get("revision") != "f7d5b6812f6352d71eb7e9fb9420356a25bba6ca"
            or document.get("tree") != "8aa7c99c9796573bbdc9956a82708999cf3f8d33"
            or document.get("file_count") != 303
            or not isinstance(document.get("files"), dict)
            or len(document["files"]) != 303
        ):
            raise ValueError("invalid retained Temporal reference manifest")
        retained = set()
        for relative, row in document["files"].items():
            original = Path(relative)
            if original.is_absolute() or ".." in original.parts:
                raise ValueError("invalid retained Temporal reference path")
            expected = (originals / original).as_posix()
            fields = {"bytes", "fixture_path", "git_blob", "git_mode", "sha256"}
            if not relative.startswith("codex-rs/third_party/getrandom-0.2.17/"):
                fields |= {"source_path", "mode"}
            if (
                set(row) != fields
                or row.get("source_path", relative) != relative
                or row.get("fixture_path") != expected
            ):
                raise ValueError("unexpected retained Temporal reference entry")
            source = REPO_ROOT / expected
            if (
                source.is_symlink()
                or any(
                    parent.is_symlink()
                    for parent in source.parents
                    if parent.is_relative_to(REPO_ROOT)
                )
                or not source.resolve().is_relative_to(REPO_ROOT.resolve())
            ):
                raise ValueError(f"retained Temporal reference symlink: {expected}")
            before = source.stat()
            if (
                not stat.S_ISREG(before.st_mode)
                or before.st_nlink != 1
                or row.get("git_mode") not in ("100644", "100755")
                or stat.S_IMODE(before.st_mode) != (int(row["git_mode"], 8) & 0o777)
                or ("mode" in row and row["mode"] != stat.S_IMODE(before.st_mode))
            ):
                raise ValueError(f"retained Temporal reference mode: {expected}")
            data = source.read_bytes()
            after = source.stat()
            fields = (
                "st_dev",
                "st_ino",
                "st_mode",
                "st_nlink",
                "st_size",
                "st_mtime_ns",
                "st_ctime_ns",
            )
            if any(getattr(before, name) != getattr(after, name) for name in fields):
                raise ValueError(
                    f"retained Temporal reference changed while read: {expected}"
                )
            git_blob = hashlib.sha1(
                b"blob " + str(len(data)).encode("ascii") + b"\0" + data
            ).hexdigest()
            if (
                type(row.get("bytes")) is not int
                or len(data) != row["bytes"]
                or hashlib.sha256(data).hexdigest() != row.get("sha256")
                or git_blob != row.get("git_blob")
            ):
                raise ValueError(f"retained Temporal reference drift: {expected}")
            retained.add(expected)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"cannot read retained Temporal reference: {manifest}"
        ) from error
    return paths & retained


def retained_ndu_research_reference_paths(paths: set[str]) -> set[str]:
    """Preserve registered historical inputs after validating their complete freezes."""
    root = Path("research/ndu_portfolio_continuation_20261229")
    old_names = {
        "basis/runtime/research_count_confidence_tests.rs",
        "basis/runtime/research_time_uniform_confidence.rs",
        "basis/runtime/research_time_uniform_confidence_tests.rs",
        "source/research_drift_ledger.rs",
        "source/research_drift_ledger_tests.rs",
    }
    freezes = (
        (
            "controlled_drift_ledger_v1",
            "SOURCE_FREEZE_V1.json",
            "payload_count",
            "hepta.controlled-drift-ledger.source-freeze.v1",
            "6f50987dab9f754eae9a131b68be80a1e97d8c25c67d300b3e607c6d7a0b4103",
            24,
            old_names,
        ),
        (
            "restart_family_source_v1",
            "SOURCE_FREEZE_V1.json",
            "payload_count",
            "hepta.restart-family.source-freeze.v1",
            "55bbd720448140232b9bc08fe86046bd1229ccf84cdc5be2c0783756ebdd485d",
            29,
            {"basis/old_ledger/" + name for name in old_names}
            | {
                "source/research_restart_family.rs",
                "source/research_restart_family_ops.rs",
                "source/research_restart_family_tests.rs",
                "source/research_restart_family_boundaries_tests.rs",
            },
        ),
        (
            "calibrated_history_d2_source_v1",
            "SOURCE_FREEZE_V1.json",
            "payload_count",
            "hepta.research.calibrated-history.source-freeze.v1",
            "3f2e5736d5aa25e9d470ef5127549819c8a4edf90d2ad374a04fd6e43a3edc35",
            36,
            {
                "basis/main/moment_ndu.rs",
                "basis/main/moment_ndu_enclosure.rs",
                "basis/main/moment_ndu_interval.rs",
                "basis/main/moment_ndu_range_v2.rs",
                "basis/main/research_moment_graph.rs",
                "basis/main/research_moment_graph_input.rs",
                "basis/main/research_moment_history_types.rs",
                "basis/main/work_control.rs",
                "basis/occupancy/after/lib.rs",
                "basis/occupancy/after/research_moment_graph.rs",
                "basis/occupancy/after/research_weighted_occupancy.rs",
                "basis/occupancy/after/research_weighted_occupancy_binding.rs",
                "basis/occupancy/after/research_weighted_occupancy_core.rs",
                "basis/occupancy/basis/BUILD.bazel",
                "basis/occupancy/basis/stochastic_finite_ndu.rs",
                "basis/occupancy/basis/types_digest.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_calibrated_history.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_calibrated_history_enumerate.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_calibrated_history_input.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_calibrated_history_numeric.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_calibrated_history_test_fixtures.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_calibrated_history_tests.rs",
            },
        ),
        (
            "weighted_occupancy_kernel_source_v1",
            "FREEZE_V1.json",
            "member_count_excluding_this_freeze",
            "hepta.occupancy.d2.source-freeze.v1",
            "609278dcb875fb9eaf5703af65498de8bf6453b390c2eeb9e2c1d11cec07618f",
            31,
            {
                "after/lib.rs",
                "after/research_moment_graph.rs",
                "after/research_weighted_occupancy.rs",
                "after/research_weighted_occupancy_binding.rs",
                "after/research_weighted_occupancy_core.rs",
                "after/research_weighted_occupancy_tests.rs",
                "basis/BUILD.bazel",
                "basis/moment_ndu.rs",
                "basis/neuron_cell_kernel.rs",
                "basis/neuron_cell_types.rs",
                "basis/neuron_inference_control.rs",
                "basis/research_moment_graph_input.rs",
                "basis/research_moment_history_types.rs",
                "basis/stochastic_finite_ndu.rs",
                "basis/types_digest.rs",
                "basis/work_control.rs",
                "before/lib.rs",
                "before/research_moment_graph.rs",
            },
        ),
        (
            "hia_process_record_observe_source_v1",
            "ROOT_PUBLICATION_HANDOFF_V1.json",
            "payload_files",
            "hepta.process-record-observe.root-source-preparation-handoff.v1",
            "76f2810e3cb8f8f31976ffa391bbbe8d47cf3e6e8ff8a7aeb9b3d4fe60a9e797",
            34,
            {
                "integrated/after/src/mcp/runtime/jobs.rs",
                "integrated/after/src/mcp/runtime/jobs_inventory_source.rs",
                "integrated/after/src/mcp/server.rs",
                "integrated/after/src/mcp/server_tests.rs",
                "integrated/before/src/mcp/runtime/jobs.rs",
                "integrated/before/src/mcp/runtime/jobs_inventory_source.rs",
                "integrated/before/src/mcp/server.rs",
                "integrated/before/src/mcp/server_tests.rs",
                "source_packet/source/src/mcp/runtime/jobs_record_observe.rs",
                "source_packet/source/src/mcp/runtime/jobs_record_observe_tests.rs",
                "source_packet/source/src/mcp/server_process_record_observe_tests.rs",
            },
        ),
        (
            "terminal_kernel_coherence_source_v1",
            "PUBLICATION_HANDOFF_V1.json",
            "payload_count",
            "hepta.source.publication_handoff.v1",
            "3f3b0ff5616171f1265b1bd8fd476089817e5fb341f221f8dcec22c31484744d",
            24,
            {
                "after/codex-rs/hepta-bellman-operator/src/lib.rs",
                "before/codex-rs/hepta-bellman-operator/src/lib.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_terminal_kernel.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_terminal_kernel_check.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_terminal_kernel_driver.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_terminal_kernel_test_fixtures.rs",
                "overlay/codex-rs/hepta-bellman-operator/src/research_terminal_kernel_tests.rs",
            },
        ),
        (
            "time_uniform_confidence_actual_v1",
            "PUBLICATION_INDEX_V1.json",
            "files_excluding_this_index",
            "hepta.frozen-actual-publication-index.v1",
            "5e1f37bd1900e1ee1e5edc84602037917184cbe9dd88e3cb85d658816fc8e857",
            114,
            {
                "format_originals/formatted/codex-rs/hepta-bellman-operator/src/lib.rs",
                "format_originals/formatted/codex-rs/hepta-bellman-operator/src/research_count_confidence.rs",
                "format_originals/formatted/codex-rs/hepta-bellman-operator/src/research_count_confidence_tests.rs",
                "format_originals/formatted/codex-rs/hepta-bellman-operator/src/research_time_uniform_confidence.rs",
                "format_originals/formatted/codex-rs/hepta-bellman-operator/src/research_time_uniform_confidence_tests.rs",
                "frozen_source_v2/basis/fixed_n/source/research_count_confidence.rs",
                "frozen_source_v2/basis/fixed_n/source/research_count_confidence_tests.rs",
                "frozen_source_v2/source/research_time_uniform_confidence.rs",
                "frozen_source_v2/source/research_time_uniform_confidence_tests.rs",
            },
        ),
    )
    retained = set()
    for directory, manifest_name, count_field, schema, digest, count, names in freezes:
        directory = root / directory
        selected = paths & {(directory / name).as_posix() for name in names}
        if not selected:
            continue
        manifest = REPO_ROOT / directory / manifest_name
        try:
            raw = manifest.read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f"retained NDU research manifest changed: {manifest}")
            document = json.loads(raw)
            if (
                document.get("schema") != schema
                or document.get(count_field) != count
                or len(document.get("files", ())) != count
            ):
                raise ValueError("invalid retained NDU research freeze")
            rows = {row["path"]: row for row in document["files"]}
            if len(rows) != count or not names <= rows.keys():
                raise ValueError("incomplete retained NDU research inventory")
            # Validate every original payload, including unselected dependencies
            # and review inputs. Rebinding the manifest cannot authorize drift.
            for relative, row in rows.items():
                original = Path(relative)
                source = REPO_ROOT / directory / original
                if (
                    original.is_absolute()
                    or ".." in original.parts
                    or source.is_symlink()
                    or any(
                        parent.is_symlink()
                        for parent in source.parents
                        if parent.is_relative_to(REPO_ROOT)
                    )
                    or not source.resolve().is_relative_to(REPO_ROOT.resolve())
                ):
                    raise ValueError(f"retained NDU research symlink/path: {source}")
                before = source.stat()
                if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                    raise ValueError(f"retained NDU research file kind: {source}")
                data = source.read_bytes()
                after = source.stat()
                fields = (
                    "st_dev",
                    "st_ino",
                    "st_mode",
                    "st_nlink",
                    "st_size",
                    "st_mtime_ns",
                    "st_ctime_ns",
                )
                if any(
                    getattr(before, field) != getattr(after, field) for field in fields
                ):
                    raise ValueError(
                        f"retained NDU research changed while read: {source}"
                    )
                blob = hashlib.sha1(
                    b"blob " + str(len(data)).encode("ascii") + b"\0" + data
                ).hexdigest()
                if (
                    type(row.get("bytes")) is not int
                    or len(data) != row["bytes"]
                    or hashlib.sha256(data).hexdigest() != row.get("sha256")
                    or ("git_blob" in row and blob != row["git_blob"])
                ):
                    raise ValueError(f"retained NDU research drift: {source}")
            retained.update(selected)
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(
                f"cannot read retained NDU research: {manifest}"
            ) from error
    return retained


def retained_recorded_replay_reference_paths(paths: set[str]) -> set[str]:
    """Keep only declared historical replay inputs after validating every payload."""
    q32 = Path(
        "research/ndu_portfolio_continuation_20261229/"
        "ordinary_leaf_q32_actual_v1/actual_originals/q32_bridge/source"
    )
    runtime = Path("tools/hcsn/hia_feedback_field_20261230_r11/runtime_recovery")
    formatted_names = {
        "src/mcp/runtime/jobs.rs",
        "src/mcp/runtime/jobs_inventory_source.rs",
        "src/mcp/runtime/jobs_record_observe.rs",
        "src/mcp/runtime/jobs_record_observe_tests.rs",
        "src/mcp/server.rs",
        "src/mcp/server_tests.rs",
        "src/mcp/server_process_record_observe_tests.rs",
    }
    hex_names = {
        "src/mcp/runtime/jobs_record_observe.rs",
        "src/mcp/runtime/jobs_record_observe_tests.rs",
    }
    cell_review = Path("research/cell_system_review_20261231")
    mixed = cell_review / "mixed_kernel_r1"
    targeted = cell_review / "native_readiness_targeted_3p2_r1"
    mixed_names = {
        "source/cell_mixed.rs",
        "source/cell_phase_belief_journal_tests.rs",
        "source/cell_phase_mixed_journal_tests.rs",
        "source/cell_phase_mixed_recovery_tests.rs",
        "source/cell_program_journal_tests.rs",
        "source/cell_program_mixed_journal_tests.rs",
        "source/cell_temporal_v2_mixed_tests.rs",
        "source/cell_typed_readback_tests.rs",
    }
    catalogs = (
        (
            q32,
            q32 / "SOURCE_FREEZE_V1.json",
            7446,
            "7185ea15f60a9a6b16729459a77efe8b7cdbae47d4ac73c10061a891599f82df",
            "hepta.p256-mp1-q32.source-freeze.v1",
            "members",
            21,
            {
                "basis/rust/research_ndu_portfolio_before_runtime_fmt.rs",
                "basis/rust/wsp_fixed.rs",
            },
        ),
        (
            runtime / "formatted_source",
            runtime / "FORMATTED_SOURCE_MANIFEST.json",
            4272,
            "3b7f18950ee28eadd45d618f73a156e18c25eaabf82bc287e9bfe325d93184e1",
            "hepta.hcsn.observer.formatted-source-manifest.v1",
            "formatted",
            7,
            formatted_names,
        ),
        (
            runtime,
            runtime / "HEXFIX_REVISION.json",
            2116,
            "f57f998250057165149fcca454aebdb9313563244d48f498ec0f67958244ba7d",
            "hepta.hcsn.observer.hex-compatibility-revision.v1",
            "hex",
            5,
            {"hexfix_source/" + name for name in hex_names} | {"hex_format_check.rs"},
        ),
        (
            runtime / "qualification_pocket4_a2ddeab4_failed",
            runtime / "qualification_pocket4_a2ddeab4_failed/PUBLICATION_MANIFEST.json",
            7083,
            "1525ff057212fe5e29afbeaaa81782cfce7c04724361965e1938f5041407267d",
            "hepta.hcsn.observer.hexfix-failure-publication.v1",
            "public",
            15,
            {"hex_format_check.rs"},
        ),
        (
            mixed,
            mixed / "FORMATTED_SOURCE_CANDIDATE.json",
            4960,
            "a32841e0eaa59af68237dc9b0979a0e1bd1d5c4a6087f10d2d29a8aa0ba4f728",
            "hepta.cell-mixed.formatted-source-candidate.v1",
            "mixed_review",
            8,
            mixed_names,
        ),
        (
            targeted,
            targeted / "TARGETED_3P2_R1_FIXTURE_SOURCE_MANIFEST.json",
            1006,
            "785252ab8a530b97a5e807d35598978b2d02afb92240667f1d701f7a708ab694",
            "hepta.native-readiness.targeted-3p2.fixture-source.v1",
            "targeted_fixture",
            3,
            {
                "shared_terminal_runtime_test_support.before.rs",
                "shared_terminal_runtime_test_support.candidate.rs",
            },
        ),
    )

    def signature(info):
        return (
            info.st_dev,
            info.st_ino,
            info.st_mode,
            info.st_uid,
            info.st_gid,
            info.st_nlink,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
        )

    def read(relative: Path, size: int) -> bytes:
        source = REPO_ROOT / relative
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or "\\" in relative.as_posix()
            or source.is_symlink()
            or any(
                parent.is_symlink()
                for parent in source.parents
                if parent.is_relative_to(REPO_ROOT)
            )
            or not source.resolve().is_relative_to(REPO_ROOT.resolve())
        ):
            raise ValueError(f"recorded replay symlink/path: {source}")
        before = source.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError(f"recorded replay file kind: {source}")
        if type(size) is not int or before.st_size != size:
            raise ValueError(f"recorded replay drift: {source}")
        flags = os.O_RDONLY
        for name in ("O_CLOEXEC", "O_NOFOLLOW", "O_NONBLOCK"):
            flags |= getattr(os, name, 0)
        with os.fdopen(os.open(source, flags), "rb") as stream:
            if signature(os.fstat(stream.fileno())) != signature(before):
                raise ValueError(f"recorded replay changed before reading: {source}")
            data = stream.read(size + 1)
            after = os.fstat(stream.fileno())
        if signature(after) != signature(before) or signature(
            source.lstat()
        ) != signature(before):
            raise ValueError(f"recorded replay changed while reading: {source}")
        if len(data) != size:
            raise ValueError(f"recorded replay drift: {source}")
        return data

    retained = set()
    for directory, manifest, size, pin, schema, layout, count, names in catalogs:
        selected = paths & {(directory / name).as_posix() for name in names}
        if not selected:
            continue
        try:
            raw = read(manifest, size)
            if hashlib.sha256(raw).hexdigest() != pin:
                raise ValueError(f"recorded replay manifest changed: {manifest}")
            document = json.loads(raw)
            if document.get("schema") != schema:
                raise ValueError(f"invalid recorded replay manifest: {manifest}")
            if layout == "members":
                members = document["members"]
                rows = {row["path"]: row for row in members}
                if document["members_count"] != count or len(members) != count:
                    raise ValueError("incomplete recorded replay members")
            elif layout == "formatted":
                rows = document["files"]
                if (
                    set(rows) != formatted_names
                    or document["source_identity_recheck"]["source_files"] != rows
                ):
                    raise ValueError("incomplete recorded formatted source")
            elif layout == "hex":
                changes = document["changes"]
                if set(changes) != hex_names:
                    raise ValueError("incomplete recorded hex revision")
                rows = {
                    "hexfix_source/" + name: row["after"]
                    for name, row in changes.items()
                }
                rows.update(
                    ("formatted_source/" + name, row["before"])
                    for name, row in changes.items()
                )
                rows["hex_format_check.rs"] = document["standard_library_format_check"]
            elif layout == "mixed_review":
                members = document["files"]
                rows = {
                    Path(row["publication_path"]).relative_to(directory).as_posix(): row
                    for row in members
                }
                if (
                    len(members) != count
                    or set(rows) != mixed_names
                    or document["source_qualification"][
                        "candidate_rust_compilation_completed"
                    ]
                    is not False
                    or document["source_qualification"]["clippy_completed"] is not False
                ):
                    raise ValueError("incomplete recorded mixed review source")
            elif layout == "targeted_fixture":
                if (
                    document["path"]
                    != "codex-rs/hepta-agentd/src/shared_terminal_runtime_test_support.rs"
                    or document["current_main_qualification"] is not False
                    or document["production_change"] is not False
                ):
                    raise ValueError("invalid recorded targeted fixture source")
                rows = {
                    "shared_terminal_runtime_test_support.before.rs": document[
                        "before"
                    ],
                    "shared_terminal_runtime_test_support.candidate.rs": document[
                        "candidate"
                    ],
                    "READINESS_FIX_R0.patch": document["patch"],
                }
            else:
                rows = document["public_member_hashes"]
            if len(rows) != count or not names <= rows.keys():
                raise ValueError("incomplete recorded replay inventory")
            for relative, row in rows.items():
                data = read(directory / relative, row["bytes"])
                blob = hashlib.sha1(
                    b"blob " + str(len(data)).encode("ascii") + b"\0" + data
                ).hexdigest()
                if (
                    hashlib.sha256(data).hexdigest() != row["sha256"]
                    or blob != row["git_blob"]
                ):
                    raise ValueError(f"recorded replay drift: {directory / relative}")
            retained.update(selected)
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ValueError(f"cannot read recorded replay: {manifest}") from error
    return retained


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
    return sorted(
        selected
        - retained_rust_reference_paths(selected)
        - retained_intuition_rust_reference_paths(selected)
        - retained_temporal_reference_paths(selected)
        - retained_ndu_research_reference_paths(selected)
        - retained_recorded_replay_reference_paths(selected)
        - verified_verbatim_fixture_paths()
        - verified_frozen_snapshot_paths()
    )


def scoped_formatter_groups(
    paths: list[str], *, check: bool, base: str | None = None
) -> tuple[FormatterGroup, ...]:
    retained = retained_temporal_reference_paths(set(paths))
    paths = [path for path in paths if path not in retained]
    groups = []
    if "justfile" in paths:
        groups.append(just_formatter_group(check=check))
    rust = rust_configuration_scope(paths)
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
    build = [path for path in paths if is_buildifier_input(path)]
    frozen_builds = retained_ndu_research_reference_paths(set(build))
    build = [path for path in build if path not in frozen_builds]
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
