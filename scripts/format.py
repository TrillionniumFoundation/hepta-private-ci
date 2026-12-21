#!/usr/bin/env python3
"""Format repository sources or check that they are already formatted."""

import argparse
import hashlib
import io
import os
import shlex
import subprocess
import sys
import json
import zipfile

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 uses Cargo for Rust edition metadata.
    tomllib = None
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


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


# The original HCSN checkpoint was moved, byte for byte, into a complete
# archive by 76bb27b90beeee9f3cbff6c42d9f2febf6826f9d. Preserve the original
# checkpoint identity above and verify the inventory, every transport piece,
# the complete archive, and its embedded checkpoint before accepting storage
# without the obsolete expanded workspace.
FROZEN_SOURCE_ARCHIVES = {
    "qualification/hcsn_implicit_control_20261208/CHECKPOINT_MANIFEST.json": {
        "inventory": "qualification/hcsn_implicit_control_20261208/ARCHIVE_MANIFEST.json",
        "inventory_sha256": "5e958ff5560ba74c097ea2ba3792345a8b4f0a86d86a05144019384e43237a15",
        "inventory_bytes": 220201,
        "parts_manifest": "qualification/hcsn_implicit_control_20261208/ORIGINAL_CHECKPOINT.zip.parts/manifest.json",
        "parts_sha256": "f08e3dc8f7aa130a3ef183c6867ebcc335917e249965a0de45b2fa52acec17b1",
        "parts_bytes": 4081,
        "archive_sha256": "945fd5cf83eda310f5adcd8970af0697385710175a038c365f53d838d0105e09",
        "archive_bytes": 12411780,
    },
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


def _frozen_archive_checkpoint(
    relative: str, expected_sha256: str, expected_size: int
) -> tuple[bytes, set[str]]:
    """Verify archived storage before reading its original checkpoint metadata."""
    binding = FROZEN_SOURCE_ARCHIVES[relative]
    inventory = binding["inventory"]
    _frozen_snapshot_bytes(
        inventory, binding["inventory_sha256"], binding["inventory_bytes"]
    )
    parts_path = binding["parts_manifest"]
    parts = json.loads(
        _frozen_snapshot_bytes(
            parts_path, binding["parts_sha256"], binding["parts_bytes"]
        )
    )
    if (
        parts["schema"] != "hepta.blob-parts.v1"
        or parts["artifact"]["sha256"] != binding["archive_sha256"]
        or parts["artifact"]["bytes"] != binding["archive_bytes"]
    ):
        raise ValueError(f"frozen archive binding changed: {relative!r}")
    verified = {inventory, parts_path}
    digest = hashlib.sha256()
    size = 0
    chunks = []
    for entry in parts["parts"]:
        path = (Path(parts_path).parent / entry["path"]).as_posix()
        if path in verified:
            raise ValueError(f"duplicate frozen archive input: {path!r}")
        data = _frozen_snapshot_bytes(path, entry["sha256"], entry["bytes"])
        verified.add(path)
        size += len(data)
        if size > binding["archive_bytes"]:
            raise ValueError(f"frozen archive size changed: {relative!r}")
        digest.update(data)
        chunks.append(data)
    if (
        size != binding["archive_bytes"]
        or digest.hexdigest() != binding["archive_sha256"]
    ):
        raise ValueError(f"frozen archive bytes changed: {relative!r}")
    try:
        with zipfile.ZipFile(io.BytesIO(b"".join(chunks))) as archive:
            entry = archive.getinfo(Path(relative).name)
            if entry.file_size != expected_size:
                raise ValueError(f"archived checkpoint size changed: {relative!r}")
            checkpoint = archive.read(entry)
    except (KeyError, zipfile.BadZipFile) as error:
        raise ValueError(f"cannot read archived checkpoint: {relative!r}") from error
    if (
        len(checkpoint) != expected_size
        or hashlib.sha256(checkpoint).hexdigest() != expected_sha256
    ):
        raise ValueError(f"archived checkpoint bytes changed: {relative!r}")
    return checkpoint, verified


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
        "384e17deb32d31a1acf7e330edc96acff68271a0997ac3e0501b3d01b5f38009",
        17170,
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
        source_manifest = REPO_ROOT / relative
        expanded = source_manifest.exists() or source_manifest.is_symlink()
        if relative in FROZEN_SOURCE_ARCHIVES:
            checkpoint, archive_paths = _frozen_archive_checkpoint(
                relative, digest, size
            )
            verified.update(archive_paths)
        else:
            checkpoint = _frozen_snapshot_bytes(relative, digest, size)
        if expanded:
            checkpoint = _frozen_snapshot_bytes(relative, digest, size)
            verified.add(relative)
        manifest = json.loads(checkpoint)
        if manifest["schema"] != "hcsn.research-checkpoint.v1":
            raise ValueError(f"unexpected frozen snapshot schema: {relative!r}")
        directory = Path(relative).parent
        for name, expected in manifest["files"].items():
            if not Path(name).is_relative_to(Path(prefix)):
                continue
            path = (directory / name).as_posix()
            if expected["storage"] != "browsable":
                if expected["storage"] not in manifest["bundles"]:
                    raise ValueError(f"unknown frozen snapshot storage: {path!r}")
            if expected["storage"] != "browsable" or not expanded:
                # Archived storage can retain the complete original checkpoint
                # without rebuilding its old workspace. Any restored source
                # still has to match its original bytes.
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


def is_starlark_path(path: str | Path) -> bool:
    name = Path(path).name
    return (
        name in {"BUILD", "BUILD.bazel", "WORKSPACE", "WORKSPACE.bazel", "MODULE.bazel"}
        or name.endswith((".BUILD.bazel", ".MODULE.bazel", ".bzl", ".sky"))
        or ".bzl." in name
        or ".sky." in name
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
    buildifier_files: list[str] = []
    for encoded_path in repository_files:
        if not encoded_path:
            continue
        path = Path(os.fsdecode(encoded_path))
        if is_starlark_path(path):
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
    source = (REPO_ROOT / path).resolve()
    if not source.is_relative_to(REPO_ROOT.resolve()):
        raise ValueError("Rust formatting source escapes repository")
    manifest = next(
        (
            parent / "Cargo.toml"
            for parent in (REPO_ROOT / path).parents
            if (parent / "Cargo.toml").is_file() and parent.is_relative_to(REPO_ROOT)
        ),
        None,
    )
    edition = "2021"
    standalone_config = None
    if manifest is None:
        standalone_config = next(
            (
                parent / name
                for parent in (REPO_ROOT / path).parents
                if parent.is_relative_to(REPO_ROOT)
                for name in (".rustfmt.toml", "rustfmt.toml")
                if (parent / name).is_file()
            ),
            None,
        )
        if standalone_config is not None:
            if not standalone_config.resolve().is_relative_to(REPO_ROOT.resolve()):
                raise ValueError("Rust formatter configuration escapes repository")
            if tomllib is None:
                raise ValueError(
                    "Python 3.11+ is required to read standalone Rust formatter configuration"
                )
            edition = tomllib.loads(standalone_config.read_text()).get(
                "edition", "2021"
            )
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
    if not isinstance(edition, str) or edition not in {"2015", "2018", "2021", "2024"}:
        raise ValueError(f"invalid Rust edition: {edition!r}")
    if manifest is not None and editions is not None:
        editions[manifest] = str(edition)
    args = ["rustfmt", "--edition", edition]
    if standalone_config is not None:
        args.extend(("--config-path", str(standalone_config)))
    args.extend(("--config", "imports_granularity=Item,skip_children=true"))
    if check:
        args.append("--check")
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
    return sorted(
        selected - verified_verbatim_fixture_paths() - verified_frozen_snapshot_paths()
    )


def scoped_formatter_groups(
    paths: list[str], *, check: bool, base: str | None = None
) -> tuple[FormatterGroup, ...]:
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
    build = [path for path in paths if is_starlark_path(path)]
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
