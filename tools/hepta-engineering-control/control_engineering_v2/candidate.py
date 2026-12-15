"""Bounded, non-self-accepting candidate generation for Lane G.

Qualifying checks never receive the caller checkout or shared Git metadata.  The
controller materializes exact Git blobs into a metadata-free workspace, binds a
complete path/type/mode/content manifest, and executes the bound check set in a
fail-closed Linux Bubblewrap boundary.  Portable fixture execution is retained
for deterministic regression tests but can never produce ``sandbox_tested``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from threading import Timer
import time
import unicodedata

try:
    import resource as _resource
except ImportError:  # Windows
    _resource = None

from .control_plane import (
    EngineeringError,
    bounded_tuple,
    canonical_json,
    canonical_repo_path,
    path_is_within,
    semantic_digest,
)
from .git_security import git_environment, run_git_bytes

MAX_CANDIDATES = 32
MAX_CHANGED_FILES = 100
MAX_TEXT_DIFF_BYTES = 1_048_576
MAX_CHECKS = 64
MAX_COMMAND_ARGUMENT_BYTES = 8_192
MAX_COMMAND_BYTES = 65_536
MAX_COMMAND_ARGUMENTS = 256
MAX_CHECK_OUTPUT_BYTES = 1_048_576
MAX_GIT_OUTPUT_BYTES = 64 * 1_048_576
MAX_TREE_ENTRIES = 500_000
MAX_TREE_BYTES = 4 * 1024**3
# This is the non-learnable floor for autonomous candidate construction, not a
# restriction on ordinary owner-reviewed source changes. An envelope may narrow
# its authority further, but cannot nominate its own verifier or policy for edit.
CANDIDATE_IDENTITY_PROFILE = "hepta.engineering.candidate.v2"
MAX_SCOPE_PATHS = 256
PROTECTED_PREFIXES = (
    ".github",
    "AGENTS.md",
    "CODEOWNERS",
    "CALLERS.toml",
    "scripts",
    "tools/hepta-engineering-control",
    "codex-rs/hepta-contracts",
    "codex-rs/hepta-evidence",
    "docs/architecture",
    "docs/contracts",
    "docs/security",
    "docs/data/DATA_AUTHORITY.json",
    "docs/governance",
    "qualification",
)

# Candidate-owned code may never rewrite the oracle that judges the same candidate.
# These repository-shape rules are mandatory and cannot be removed by an envelope.
_ORACLE_SEGMENTS = frozenset(
    {
        "test",
        "tests",
        "__tests__",
        "fixtures",
        "goldens",
        "__snapshots__",
        "snapshots",
        "testdata",
    }
)
_ORACLE_FILE_PREFIXES = ("test_",)
# Autonomous candidates cannot rewrite manifests that select, disable, configure,
# or materially rebind the evaluator that will judge that same candidate.
# Dependency/build-manifest changes remain ordinary owner-reviewed work.
_ORACLE_EXACT_FILES = frozenset(
    {
        "cargo.toml",
        "cargo.lock",
        "pyproject.toml",
        "pytest.ini",
        "tox.ini",
        "noxfile.py",
        "conftest.py",
        "setup.cfg",
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "bun.lockb",
        "nextest.toml",
        "rust-toolchain",
        "rust-toolchain.toml",
    }
)
_ORACLE_CONFIG_PREFIXES = (
    "jest.config.",
    "vitest.config.",
    "playwright.config.",
)
_ORACLE_FILE_SUFFIXES = (
    "_test.py",
    "_tests.py",
    "_test.rs",
    "_tests.rs",
    "_test.go",
    "_spec.rb",
    "_test.cc",
    "_test.cpp",
    ".test.js",
    ".test.jsx",
    ".test.mjs",
    ".test.cjs",
    ".test.ts",
    ".test.tsx",
    ".spec.js",
    ".spec.jsx",
    ".spec.mjs",
    ".spec.cjs",
    ".spec.ts",
    ".spec.tsx",
    ".bats",
    ".feature",
    ".snap",
    ".snapshot",
    ".golden",
)
_INLINE_ORACLE_MARKERS = (
    "import unittest",
    "from unittest",
    "pytest.",
    "def test_",
    "class Test",
    "@Test",
    "func Test",
)
_INLINE_ORACLE_PATTERN = re.compile(
    r"#\s*\[\s*(?:test\b|cfg\s*\(\s*test\b|(?:tokio|async_std)\s*::\s*test\b)"
    r"|\b(?:describe|it|test|TEST_F)\s*\(",
    re.IGNORECASE,
)


def is_candidate_oracle_path(value: str) -> bool:
    path = canonical_repo_path(value)
    parts = path.split("/")
    name = parts[-1].casefold()
    if any(part.casefold() == ".cargo" for part in parts[:-1]):
        return True
    if any(part.casefold() in _ORACLE_SEGMENTS for part in parts[:-1]):
        return True
    if name in _ORACLE_EXACT_FILES or name.startswith(_ORACLE_CONFIG_PREFIXES):
        return True
    return name.startswith(_ORACLE_FILE_PREFIXES) or name.endswith(
        _ORACLE_FILE_SUFFIXES
    )


@dataclass(frozen=True)
class Mutation:
    operation: str
    path: str = ""
    expected_text: str = ""
    replacement_text: str = ""
    target_path: str = ""

    def normalized(self) -> "Mutation":
        if self.operation == "no_change":
            if any(
                (self.path, self.expected_text, self.replacement_text, self.target_path)
            ):
                raise EngineeringError("invalid_no_change")
            return self
        if self.operation not in {
            "add_file",
            "replace_text",
            "delete_file",
            "rename_file",
        }:
            raise EngineeringError("unsupported_mutation")
        path = canonical_repo_path(self.path)
        target_path = (
            canonical_repo_path(self.target_path)
            if self.operation == "rename_file"
            else ""
        )
        for value in (self.expected_text, self.replacement_text):
            if (
                not isinstance(value, str)
                or "\x00" in value
                or len(value.encode("utf-8")) > MAX_TEXT_DIFF_BYTES
            ):
                raise EngineeringError("invalid_mutation_text")
        if self.operation == "add_file" and (self.expected_text or self.target_path):
            raise EngineeringError("invalid_add_precondition")
        if self.operation == "delete_file" and (
            self.replacement_text or self.target_path
        ):
            raise EngineeringError("invalid_delete_replacement")
        if self.operation == "replace_text" and (
            not self.expected_text or self.target_path
        ):
            raise EngineeringError("empty_replace_precondition")
        if self.operation == "rename_file":
            if not target_path or target_path == path or self.replacement_text:
                raise EngineeringError("invalid_rename")
            if self.expected_text and (
                len(self.expected_text) != 64
                or any(
                    character not in "0123456789abcdef"
                    for character in self.expected_text
                )
            ):
                raise EngineeringError("invalid_rename_precondition")
        return Mutation(
            self.operation,
            path,
            self.expected_text,
            self.replacement_text,
            target_path,
        )


@dataclass(frozen=True)
class MutationSet:
    mutations: tuple[Mutation, ...]

    def normalized(self) -> "MutationSet":
        raw = bounded_tuple(
            self.mutations,
            MAX_CHANGED_FILES,
            "changed_file_limit",
        )
        if not raw or any(not isinstance(item, Mutation) for item in raw):
            raise EngineeringError("invalid_mutation_set")
        values = tuple(item.normalized() for item in raw)
        if any(item.operation == "no_change" for item in values):
            raise EngineeringError("invalid_mutation_set")
        paths: list[str] = []
        for item in values:
            paths.append(item.path)
            if item.operation == "rename_file":
                paths.append(item.target_path)
        if len(paths) != len(set(paths)):
            raise EngineeringError("mutation_path_conflict")
        if len(paths) > MAX_CHANGED_FILES:
            raise EngineeringError("changed_file_limit")
        return MutationSet(values)


@dataclass(frozen=True)
class CandidateEnvelope:
    envelope_id: str
    base_commit: str
    allowed_paths: tuple[str, ...]
    protected_paths: tuple[str, ...] = PROTECTED_PREFIXES
    maximum_candidates: int = MAX_CANDIDATES
    maximum_changed_files: int = MAX_CHANGED_FILES
    maximum_diff_bytes: int = MAX_TEXT_DIFF_BYTES
    wall_time_seconds: int = 300
    memory_bytes: int = 1_073_741_824
    processes: int = 64
    require_network_isolation: bool = True


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    envelope_id: str
    base_commit: str
    mutation: Mutation | MutationSet
    semantic_digest: str
    state: str
    changed_paths: tuple[str, ...]
    sandbox_receipt_digest: str | None
    runtime_authority: bool = False
    merge_authority: bool = False
    selection_authority: bool = False
    release_authority: bool = False


@dataclass(frozen=True)
class SandboxReceipt:
    candidate_id: str
    base_commit: str
    source_tree_before: str
    source_tree_after: str
    check_results: tuple[tuple[str, int], ...]
    credential_environment_count: int
    network_isolated: bool
    duration_millis: int
    passed: bool
    authority_delta: bool = False
    filesystem_isolated: bool = False
    isolation_adapter: str = ""
    check_set_digest: str = ""
    candidate_state_digest_before: str = ""
    candidate_state_digest_after: str = ""
    source_worktree_digest_before: str = ""
    source_worktree_digest_after: str = ""


ManifestEntry = tuple[str, int, int, str]
TreeManifest = dict[str, ManifestEntry]
GitTreeEntry = tuple[str, str, str, str]


def _resource_limiter(memory_bytes: int, processes: int, wall_time: int):
    # This callback runs before exec. Failure must prevent candidate entry,
    # never silently downgrade the requested resource envelope. These remain
    # per-process limits, not a substitute for the strong isolation boundary.
    def apply() -> None:
        if _resource is None:
            raise RuntimeError("resource limits are unavailable")
        limits = (
            ("RLIMIT_AS", memory_bytes, memory_bytes),
            ("RLIMIT_NPROC", processes, processes),
            ("RLIMIT_CPU", wall_time, wall_time + 1),
            (
                "RLIMIT_FSIZE",
                MAX_CHECK_OUTPUT_BYTES * 2,
                MAX_CHECK_OUTPUT_BYTES * 2,
            ),
            ("RLIMIT_NOFILE", 256, 256),
        )
        for name, requested_soft, requested_hard in limits:
            if not hasattr(_resource, name):
                raise RuntimeError(f"required resource limit is unavailable: {name}")
            resource_id = getattr(_resource, name)
            try:
                current_soft, current_hard = _resource.getrlimit(resource_id)
                infinity = getattr(_resource, "RLIM_INFINITY", -1)
                hard = requested_hard
                if current_hard != infinity:
                    hard = min(hard, current_hard)
                soft = min(requested_soft, hard)
                if current_soft != infinity and current_soft < soft:
                    soft = current_soft
                _resource.setrlimit(resource_id, (soft, hard))
            except (OSError, ValueError) as error:
                raise RuntimeError(f"cannot enforce resource limit: {name}") from error

    return apply


def _terminate_process(process: subprocess.Popen[bytes]) -> None:
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except (OSError, ProcessLookupError):
        pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _run_bounded(
    argv: Sequence[str],
    *,
    cwd: Path | None,
    environment: Mapping[str, str] | None,
    timeout: int,
    memory_bytes: int,
    processes: int,
) -> int:
    if not argv or any(
        not isinstance(item, str) or not item or "\x00" in item for item in argv
    ):
        raise EngineeringError("invalid_check")
    with (
        tempfile.TemporaryFile() as stdout_file,
        tempfile.TemporaryFile() as stderr_file,
    ):
        try:
            process = subprocess.Popen(
                list(argv),
                cwd=None if cwd is None else str(cwd),
                env=None if environment is None else dict(environment),
                stdin=subprocess.DEVNULL,
                stdout=stdout_file,
                stderr=stderr_file,
                start_new_session=True,
                preexec_fn=_resource_limiter(
                    memory_bytes, processes, max(1, math.ceil(timeout))
                )
                if os.name == "posix"
                else None,
            )
        except (OSError, subprocess.SubprocessError):
            # SubprocessError includes pre-exec resource admission failures.
            # No candidate instruction ran; keep this a failed check.
            return 127
        timed_out = False
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _terminate_process(process)
        stdout_file.flush()
        stderr_file.flush()
        output_overflow = (
            stdout_file.tell() > MAX_CHECK_OUTPUT_BYTES
            or stderr_file.tell() > MAX_CHECK_OUTPUT_BYTES
        )
        if timed_out:
            return 124
        if output_overflow:
            return 125
        return int(process.returncode)


def _git_environment() -> dict[str, str]:
    return git_environment()


def _remaining_seconds(deadline_ns: int | None) -> float:
    if deadline_ns is None:
        return math.inf
    remaining = (deadline_ns - time.monotonic_ns()) / 1_000_000_000
    if remaining <= 0:
        raise EngineeringError("sandbox_time_budget_exceeded")
    return remaining


def _git_bytes(
    root: Path,
    *args: str,
    allow_failure: bool = False,
    maximum_output: int = MAX_GIT_OUTPUT_BYTES,
    deadline_ns: int | None = None,
) -> bytes:
    try:
        result = run_git_bytes(
            root,
            *args,
            maximum_output_bytes=maximum_output,
            timeout_seconds=min(60, _remaining_seconds(deadline_ns)),
            allow_failure=allow_failure,
        )
    except EngineeringError:
        _remaining_seconds(deadline_ns)
        raise EngineeringError("git_operation_failed") from None
    _remaining_seconds(deadline_ns)
    return result


def _git(
    root: Path,
    *args: str,
    allow_failure: bool = False,
    deadline_ns: int | None = None,
) -> str:
    try:
        return (
            _git_bytes(
                root, *args, allow_failure=allow_failure, deadline_ns=deadline_ns
            )
            .decode("utf-8")
            .rstrip("\r\n")
        )
    except UnicodeDecodeError:
        raise EngineeringError("git_operation_failed") from None


def _valid_sha1(value: str) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 40
        and all(character in "0123456789abcdef" for character in value)
    )


def _validate_envelope(
    envelope: CandidateEnvelope,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if (
        not isinstance(envelope.envelope_id, str)
        or not envelope.envelope_id
        or "\x00" in envelope.envelope_id
        or len(envelope.envelope_id.encode("utf-8")) > 128
        or not _valid_sha1(envelope.base_commit)
    ):
        raise EngineeringError("invalid_git_identity")
    if (
        type(envelope.maximum_candidates) is not int
        or not 1 <= envelope.maximum_candidates <= MAX_CANDIDATES
    ):
        raise EngineeringError("invalid_candidate_limit")
    if (
        type(envelope.maximum_changed_files) is not int
        or not 1 <= envelope.maximum_changed_files <= MAX_CHANGED_FILES
    ):
        raise EngineeringError("invalid_file_limit")
    if (
        type(envelope.maximum_diff_bytes) is not int
        or not 1 <= envelope.maximum_diff_bytes <= MAX_TEXT_DIFF_BYTES
    ):
        raise EngineeringError("invalid_diff_limit")
    if (
        type(envelope.wall_time_seconds) is not int
        or not 1 <= envelope.wall_time_seconds <= 3600
        or type(envelope.memory_bytes) is not int
        or not 64 * 1024 * 1024 <= envelope.memory_bytes <= 32 * 1024**3
        or type(envelope.processes) is not int
        or not 1 <= envelope.processes <= 1024
        or type(envelope.require_network_isolation) is not bool
    ):
        raise EngineeringError("invalid_sandbox_budget")
    for paths in (envelope.allowed_paths, envelope.protected_paths):
        if not isinstance(paths, (tuple, list)) or len(paths) > MAX_SCOPE_PATHS:
            raise EngineeringError("invalid_path_scope")
    roots = tuple(
        sorted({canonical_repo_path(value) for value in envelope.allowed_paths})
    )
    protected = tuple(
        sorted(
            set(PROTECTED_PREFIXES)
            | {canonical_repo_path(value) for value in envelope.protected_paths}
        )
    )
    if not roots:
        raise EngineeringError("empty_allowed_paths")
    aliases: dict[str, str] = {}
    for value in (*roots, *protected):
        alias = unicodedata.normalize("NFC", value).casefold()
        previous = aliases.setdefault(alias, value)
        if previous != value:
            raise EngineeringError("invalid_path")
    return roots, protected


def _candidate_identity(
    envelope: CandidateEnvelope, mutation: Mutation | MutationSet
) -> tuple[str, str]:
    roots, protected = _validate_envelope(envelope)
    # Domain-separated V2 identities bind the entire effective envelope. An old
    # candidate cannot be replayed with wider scope, weaker isolation or a new
    # budget merely by retaining its envelope ID. Historical V1 receipts remain
    # history; they are not admitted for a fresh execution under this profile.
    policy = asdict(envelope)
    policy["allowed_paths"] = roots
    policy["protected_paths"] = protected
    digest = semantic_digest(
        {
            "profile": CANDIDATE_IDENTITY_PROFILE,
            "envelope": policy,
            "mutation": asdict(mutation),
        }
    )
    return digest[:32], digest


def _candidate_mutation_paths(mutation: Mutation | MutationSet) -> tuple[str, ...]:
    if isinstance(mutation, MutationSet):
        paths: list[str] = []
        for item in mutation.mutations:
            paths.append(item.path)
            if item.operation == "rename_file":
                paths.append(item.target_path)
        return tuple(sorted(paths))
    if mutation.operation == "no_change":
        return ()
    if mutation.operation == "rename_file":
        return tuple(sorted((mutation.path, mutation.target_path)))
    return (mutation.path,)


def _normalize_candidate_mutation(
    value: Mutation | MutationSet,
) -> Mutation | MutationSet:
    if isinstance(value, Mutation):
        return value.normalized()
    if isinstance(value, MutationSet):
        return value.normalized()
    raise EngineeringError("invalid_mutation")


def _contains_inline_oracle(value: str) -> bool:
    folded = value.casefold()
    return _INLINE_ORACLE_PATTERN.search(value) is not None or any(
        marker.casefold() in folded for marker in _INLINE_ORACLE_MARKERS
    )


def _read_mutation_text(target: Path) -> str:
    try:
        if target.stat().st_size > MAX_TEXT_DIFF_BYTES:
            raise EngineeringError("diff_limit_exceeded")
        with target.open("rb") as source:
            encoded = source.read(MAX_TEXT_DIFF_BYTES + 1)
    except OSError:
        raise EngineeringError("mutation_target_invalid") from None
    if len(encoded) > MAX_TEXT_DIFF_BYTES:
        raise EngineeringError("diff_limit_exceeded")
    return encoded.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _reject_inline_oracle_mutation(
    worktree: Path,
    mutation: Mutation | MutationSet,
) -> None:
    values = mutation.mutations if isinstance(mutation, MutationSet) else (mutation,)
    for item in values:
        if item.operation == "no_change":
            continue
        target = _safe_target(worktree, item.path)
        if target.is_file() and not target.is_symlink():
            try:
                existing = _read_mutation_text(target)
            except UnicodeDecodeError:
                existing = ""
            except OSError:
                raise EngineeringError("mutation_target_invalid") from None
            if existing and _contains_inline_oracle(existing):
                raise EngineeringError("candidate_oracle_path")
        if item.operation in {"add_file", "replace_text"} and _contains_inline_oracle(
            item.replacement_text
        ):
            raise EngineeringError("candidate_oracle_path")


def _validate_candidate_mutation_scope(
    mutation: Mutation | MutationSet,
    roots: tuple[str, ...],
    protected: tuple[str, ...],
) -> None:
    for path in _candidate_mutation_paths(mutation):
        if not path_is_within(path, roots):
            raise EngineeringError("path_outside_candidate_envelope")
        if path_is_within(path, protected):
            raise EngineeringError("protected_path")
        if is_candidate_oracle_path(path):
            raise EngineeringError("candidate_oracle_path")


def generate_candidates(
    envelope: CandidateEnvelope,
    mutations: Iterable[Mutation | MutationSet],
) -> tuple[Candidate, ...]:
    roots, protected = _validate_envelope(envelope)
    raw = bounded_tuple(
        mutations,
        envelope.maximum_candidates - 1,
        "candidate_limit_exceeded",
    )
    supplied = tuple(_normalize_candidate_mutation(value) for value in raw)
    result: list[Candidate] = []
    seen: set[str] = set()
    for mutation in (Mutation("no_change"), *supplied):
        _validate_candidate_mutation_scope(mutation, roots, protected)
        candidate_id, digest = _candidate_identity(envelope, mutation)
        if digest in seen:
            continue
        seen.add(digest)
        paths = _candidate_mutation_paths(mutation)
        if len(paths) > envelope.maximum_changed_files:
            raise EngineeringError("changed_file_limit")
        result.append(
            Candidate(
                candidate_id,
                envelope.envelope_id,
                envelope.base_commit,
                mutation,
                digest,
                "no_change" if not paths else "drafted",
                paths,
                None,
            )
        )
    if (
        not result
        or not isinstance(result[0].mutation, Mutation)
        or result[0].mutation.operation != "no_change"
    ):
        raise EngineeringError("no_change_missing")
    return tuple(result)


def _safe_target(worktree: Path, relative: str) -> Path:
    canonical = canonical_repo_path(relative)
    target = worktree.joinpath(*canonical.split("/"))
    current = worktree
    for part in canonical.split("/")[:-1]:
        current = current / part
        if current.is_symlink():
            raise EngineeringError("symlink_escape")
    try:
        target.resolve(strict=False).relative_to(worktree.resolve())
    except ValueError:
        raise EngineeringError("sandbox_path_escape") from None
    return target


def _apply_mutation(worktree: Path, mutation: Mutation) -> None:
    if mutation.operation == "no_change":
        return
    target = _safe_target(worktree, mutation.path)
    if mutation.operation == "add_file":
        if target.exists() or target.is_symlink():
            raise EngineeringError("add_target_exists")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                mutation.replacement_text,
                encoding="utf-8",
                newline="\n",
            )
        except OSError:
            raise EngineeringError("mutation_target_invalid") from None
        return
    if not target.is_file() or target.is_symlink():
        raise EngineeringError("mutation_target_invalid")
    if mutation.operation == "rename_file":
        if mutation.expected_text and _hash_file(target) != mutation.expected_text:
            raise EngineeringError("rename_precondition_failed")
        destination = _safe_target(worktree, mutation.target_path)
        if destination.exists() or destination.is_symlink():
            raise EngineeringError("rename_target_exists")
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            target.rename(destination)
        except OSError:
            raise EngineeringError("mutation_target_invalid") from None
        return
    try:
        text = _read_mutation_text(target)
    except UnicodeDecodeError:
        raise EngineeringError("binary_change_rejected") from None
    except OSError:
        raise EngineeringError("mutation_target_invalid") from None
    if mutation.operation == "replace_text":
        if text.count(mutation.expected_text) != 1:
            raise EngineeringError("replace_precondition_failed")
        try:
            target.write_text(
                text.replace(mutation.expected_text, mutation.replacement_text, 1),
                encoding="utf-8",
                newline="\n",
            )
        except OSError:
            raise EngineeringError("mutation_target_invalid") from None
    else:
        if (
            mutation.expected_text
            and hashlib.sha256(text.encode("utf-8")).hexdigest()
            != mutation.expected_text
        ):
            raise EngineeringError("delete_precondition_failed")
        try:
            target.unlink()
        except OSError:
            raise EngineeringError("mutation_target_invalid") from None


def _apply_candidate_mutation(worktree: Path, mutation: Mutation | MutationSet) -> None:
    if isinstance(mutation, MutationSet):
        for item in mutation.mutations:
            _apply_mutation(worktree, item)
        return
    _apply_mutation(worktree, mutation)


def _git_tree_entries(
    root: Path,
    base_commit: str,
    *,
    deadline_ns: int | None = None,
) -> tuple[GitTreeEntry, ...]:
    output = _git_bytes(
        root,
        "ls-tree",
        "-rz",
        "--full-tree",
        base_commit,
        deadline_ns=deadline_ns,
    )
    entries: list[GitTreeEntry] = []
    aliases: dict[str, str] = {}
    for record in output.split(b"\x00"):
        _remaining_seconds(deadline_ns)
        if not record:
            continue
        if len(entries) >= MAX_TREE_ENTRIES:
            raise EngineeringError("changed_file_limit")
        try:
            metadata, raw_path = record.split(b"\t", 1)
            mode_bytes, type_bytes, oid_bytes = metadata.split(b" ", 2)
            path = raw_path.decode("utf-8")
            mode = mode_bytes.decode("ascii")
            object_type = type_bytes.decode("ascii")
            oid = oid_bytes.decode("ascii")
        except (ValueError, UnicodeDecodeError):
            raise EngineeringError("git_operation_failed") from None
        canonical = canonical_repo_path(path)
        if canonical != path or not _valid_sha1(oid):
            raise EngineeringError("git_operation_failed")
        alias = unicodedata.normalize("NFC", canonical).casefold()
        previous = aliases.setdefault(alias, canonical)
        if previous != canonical:
            raise EngineeringError("invalid_path")
        if object_type != "blob" or mode not in {"100644", "100755", "120000"}:
            # Gitlinks, devices, FIFOs, and any future unknown tree modes are
            # not silently approximated inside a qualifying workspace.
            raise EngineeringError("unsupported_changed_entry")
        entries.append((mode, object_type, oid, canonical))
    if not entries:
        raise EngineeringError("git_operation_failed")
    return tuple(entries)


def _read_exact(stream, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining:
        chunk = stream.read(min(remaining, 1024 * 1024))
        if not chunk:
            raise EngineeringError("git_operation_failed")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _write_exact_blob(stream, target: Path, size: int) -> int:
    written = 0
    try:
        with target.open("xb") as destination:
            remaining = size
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise EngineeringError("git_operation_failed")
                destination.write(chunk)
                written += len(chunk)
                remaining -= len(chunk)
    except FileExistsError:
        raise EngineeringError("git_operation_failed") from None
    except OSError:
        raise EngineeringError("unsupported_changed_entry") from None
    return written


def _materialize_exact_tree(
    root: Path,
    base_commit: str,
    destination: Path,
    *,
    timeout_seconds: float = 60,
    deadline_ns: int | None = None,
) -> None:
    entries = _git_tree_entries(root, base_commit, deadline_ns=deadline_ns)
    _remaining_seconds(deadline_ns)
    try:
        destination.mkdir(parents=True, exist_ok=False)
    except OSError:
        raise EngineeringError("git_operation_failed") from None
    with tempfile.TemporaryFile() as stderr_file:
        try:
            process = subprocess.Popen(
                [
                    "git",
                    "-c",
                    "core.fsmonitor=false",
                    "-C",
                    str(root),
                    "cat-file",
                    "--batch",
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=stderr_file,
                env=_git_environment(),
                start_new_session=True,
            )
        except OSError:
            raise EngineeringError("git_operation_failed") from None
        if process.stdin is None or process.stdout is None:
            _terminate_process(process)
            raise EngineeringError("git_operation_failed")
        total_bytes = 0
        # The timeout on wait() alone cannot bound blocking pipe reads. A Git
        # helper that stalls before emitting its header must also be terminated.
        watchdog = Timer(timeout_seconds, _terminate_process, args=(process,))
        watchdog.daemon = True
        try:
            watchdog.interval = min(timeout_seconds, _remaining_seconds(deadline_ns))
            watchdog.start()
            for mode, _object_type, oid, relative in entries:
                _remaining_seconds(deadline_ns)
                process.stdin.write(oid.encode("ascii") + b"\n")
                process.stdin.flush()
                header = process.stdout.readline(MAX_GIT_OUTPUT_BYTES + 1)
                if not header or len(header) > MAX_GIT_OUTPUT_BYTES:
                    raise EngineeringError("git_operation_failed")
                try:
                    returned_oid, returned_type, size_bytes = header.rstrip(
                        b"\n"
                    ).split(b" ", 2)
                    size = int(size_bytes)
                except (ValueError, OverflowError):
                    raise EngineeringError("git_operation_failed") from None
                if (
                    returned_oid.decode("ascii", "strict") != oid
                    or returned_type != b"blob"
                    or size < 0
                    or total_bytes + size > MAX_TREE_BYTES
                ):
                    raise EngineeringError("git_operation_failed")
                target = _safe_target(destination, relative)
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                except OSError:
                    raise EngineeringError("unsupported_changed_entry") from None
                if mode == "120000":
                    if size > 4096:
                        raise EngineeringError("sandbox_path_escape")
                    content = _read_exact(process.stdout, size)
                    try:
                        link = content.decode("utf-8")
                    except UnicodeDecodeError:
                        raise EngineeringError("sandbox_path_escape") from None
                    if not link or "\x00" in link or os.path.isabs(link):
                        raise EngineeringError("sandbox_path_escape")
                    try:
                        (target.parent / link).resolve(strict=False).relative_to(
                            destination.resolve()
                        )
                    except ValueError:
                        raise EngineeringError("sandbox_path_escape") from None
                    try:
                        target.symlink_to(link)
                    except OSError:
                        raise EngineeringError("unsupported_changed_entry") from None
                else:
                    _write_exact_blob(process.stdout, target, size)
                    try:
                        target.chmod(0o755 if mode == "100755" else 0o644)
                    except OSError:
                        raise EngineeringError("unsupported_changed_entry") from None
                if process.stdout.read(1) != b"\n":
                    raise EngineeringError("git_operation_failed")
                total_bytes += size
            process.stdin.close()
            try:
                return_code = process.wait(
                    timeout=min(timeout_seconds, _remaining_seconds(deadline_ns))
                )
            except subprocess.TimeoutExpired:
                _terminate_process(process)
                raise EngineeringError("git_operation_failed") from None
            if return_code != 0:
                raise EngineeringError("git_operation_failed")
            _remaining_seconds(deadline_ns)
        except Exception:
            if process.poll() is None:
                _terminate_process(process)
            _remaining_seconds(deadline_ns)
            raise
        finally:
            watchdog.cancel()
            try:
                process.stdin.close()
            except OSError:
                pass
            try:
                process.stdout.close()
            except OSError:
                pass


def _hash_file(path: Path, *, deadline_ns: int | None = None) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source:
            while True:
                _remaining_seconds(deadline_ns)
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        raise EngineeringError("unsupported_changed_entry") from None
    return digest.hexdigest()


def _tree_manifest(root: Path, *, deadline_ns: int | None = None) -> TreeManifest:
    manifest: TreeManifest = {}
    stack = [root]
    total_bytes = 0
    aliases: dict[str, str] = {}
    while stack:
        directory = stack.pop()
        try:
            entries = sorted(os.scandir(directory), key=lambda item: item.name)
        except OSError:
            raise EngineeringError("unsupported_changed_entry") from None
        for entry in entries:
            _remaining_seconds(deadline_ns)
            path = Path(entry.path)
            try:
                relative = path.relative_to(root).as_posix()
            except ValueError:
                raise EngineeringError("sandbox_path_escape") from None
            canonical = canonical_repo_path(relative)
            alias = unicodedata.normalize("NFC", canonical).casefold()
            prior = aliases.setdefault(alias, canonical)
            if prior != canonical:
                raise EngineeringError("invalid_path")
            try:
                metadata = path.lstat()
            except OSError:
                raise EngineeringError("unsupported_changed_entry") from None
            mode = stat.S_IMODE(metadata.st_mode)
            if stat.S_ISLNK(metadata.st_mode):
                try:
                    link = os.readlink(path)
                    encoded = link.encode("utf-8")
                except (OSError, UnicodeEncodeError):
                    raise EngineeringError("unsupported_changed_entry") from None
                manifest[canonical] = (
                    "symlink",
                    mode,
                    len(encoded),
                    hashlib.sha256(encoded).hexdigest(),
                )
            elif stat.S_ISDIR(metadata.st_mode):
                manifest[canonical] = ("directory", mode, 0, "")
                stack.append(path)
            elif stat.S_ISREG(metadata.st_mode):
                total_bytes += metadata.st_size
                if total_bytes > MAX_TREE_BYTES:
                    raise EngineeringError("diff_limit_exceeded")
                manifest[canonical] = (
                    "file",
                    mode,
                    metadata.st_size,
                    _hash_file(path, deadline_ns=deadline_ns),
                )
            else:
                raise EngineeringError("unsupported_changed_entry")
            if len(manifest) > MAX_TREE_ENTRIES:
                raise EngineeringError("changed_file_limit")
    return manifest


def _manifest_digest(
    manifest: Mapping[str, ManifestEntry],
    *,
    deadline_ns: int | None = None,
) -> str:
    digest = hashlib.sha256()
    for path in sorted(manifest):
        _remaining_seconds(deadline_ns)
        kind, mode, size, content_digest = manifest[path]
        digest.update(
            canonical_json(
                {
                    "path": path,
                    "kind": kind,
                    "mode": mode,
                    "size": size,
                    "digest": content_digest,
                }
            )
        )
        digest.update(b"\n")
    return digest.hexdigest()


def _changed_paths(
    before: Mapping[str, ManifestEntry],
    after: Mapping[str, ManifestEntry],
) -> tuple[str, ...]:
    return tuple(
        sorted(
            path
            for path in set(before) | set(after)
            if before.get(path) != after.get(path)
        )
    )


def _validate_realized_candidate_footprint(
    before: Mapping[str, ManifestEntry],
    after: Mapping[str, ManifestEntry],
    declared_paths: tuple[str, ...],
) -> tuple[str, ...]:
    """Require exact declared object changes and only necessary new parent dirs.

    Git does not version directories, while the sandbox manifest intentionally
    does.  Adding or renaming a file into a new directory can therefore create
    directory entries that are not candidate objects themselves.  Permit only
    newly created directories that are strict ancestors of a declared object;
    every file/symlink change must still equal the declared candidate footprint.
    """
    changed = _changed_paths(before, after)
    object_changes: list[str] = []
    for path in changed:
        before_entry = before.get(path)
        after_entry = after.get(path)
        before_kind = None if before_entry is None else before_entry[0]
        after_kind = None if after_entry is None else after_entry[0]
        if before_kind == "directory" or after_kind == "directory":
            if (
                before_entry is not None
                or after_entry is None
                or after_kind != "directory"
                or not any(
                    declared != path and declared.startswith(path + "/")
                    for declared in declared_paths
                )
            ):
                raise EngineeringError("sandbox_path_escape")
            continue
        object_changes.append(path)
    realized = tuple(sorted(object_changes))
    if realized != declared_paths:
        raise EngineeringError("sandbox_path_escape")
    return realized


def _changed_byte_budget(
    before: Mapping[str, ManifestEntry],
    after: Mapping[str, ManifestEntry],
    paths: Sequence[str],
) -> int:
    total = 0
    for path in paths:
        total += len(path.encode("utf-8"))
        for manifest in (before, after):
            entry = manifest.get(path)
            if entry is not None:
                total += entry[2]
    return total


def _source_boundary_digest(root: Path, *, deadline_ns: int | None = None) -> str:
    status = _git_bytes(
        root,
        "status",
        "--porcelain=v2",
        "-z",
        "--untracked-files=all",
        "--ignored=matching",
        deadline_ns=deadline_ns,
    )
    if status:
        raise EngineeringError("source_tree_mutated")
    identity = _git_bytes(
        root, "rev-parse", "HEAD", "HEAD^{tree}", deadline_ns=deadline_ns
    )
    refs = _git_bytes(
        root,
        "for-each-ref",
        "--format=%(refname) %(objectname)",
        deadline_ns=deadline_ns,
    )
    return hashlib.sha256(identity + b"\x00" + status + b"\x00" + refs).hexdigest()


def _fixture_environment(home: Path, temporary: Path) -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "TMPDIR": str(temporary),
        "TEMP": str(temporary),
        "TMP": str(temporary),
        "XDG_CACHE_HOME": str(temporary / "cache"),
        "CARGO_HOME": str(temporary / "cargo-home"),
        "CARGO_TARGET_DIR": str(temporary / "cargo-target"),
        "LANG": "C",
        "LC_ALL": "C",
        "NO_PROXY": "*",
        "HTTP_PROXY": "http://127.0.0.1:9",
        "HTTPS_PROXY": "http://127.0.0.1:9",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
    }


def _bubblewrap_mount_arguments() -> list[str]:
    if not Path("/usr").is_dir():
        raise EngineeringError("network_isolation_unavailable")
    arguments = ["--ro-bind", "/usr", "/usr"]
    for raw in ("/bin", "/sbin", "/lib", "/lib64"):
        path = Path(raw)
        if path.is_symlink():
            arguments.extend(("--symlink", os.readlink(path), raw))
        elif path.exists():
            arguments.extend(("--ro-bind", raw, raw))
    return arguments


def _bubblewrap_command(
    bubblewrap: str,
    workspace: Path,
    argv: Sequence[str],
) -> list[str]:
    return [
        bubblewrap,
        "--die-with-parent",
        "--unshare-all",
        "--clearenv",
        *_bubblewrap_mount_arguments(),
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--dir",
        "/home",
        "--dir",
        "/home/sandbox",
        "--ro-bind",
        str(workspace),
        "/workspace",
        "--chdir",
        "/workspace",
        "--setenv",
        "PATH",
        "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "--setenv",
        "HOME",
        "/home/sandbox",
        "--setenv",
        "TMPDIR",
        "/tmp",
        "--setenv",
        "XDG_CACHE_HOME",
        "/tmp/cache",
        "--setenv",
        "CARGO_HOME",
        "/tmp/cargo-home",
        "--setenv",
        "CARGO_TARGET_DIR",
        "/tmp/cargo-target",
        "--setenv",
        "LANG",
        "C",
        "--setenv",
        "LC_ALL",
        "C",
        "--setenv",
        "PYTHONUTF8",
        "1",
        "--setenv",
        "PYTHONDONTWRITEBYTECODE",
        "1",
        "--",
        *argv,
    ]


def _admit_bubblewrap(
    workspace: Path,
    envelope: CandidateEnvelope,
    *,
    deadline_ns: int | None = None,
) -> str:
    if not sys.platform.startswith("linux") or os.name != "posix":
        raise EngineeringError("network_isolation_unavailable")
    bubblewrap = shutil.which("bwrap")
    interpreter = "/usr/bin/python3"
    if bubblewrap is None or not Path(interpreter).is_file():
        raise EngineeringError("network_isolation_unavailable")
    probe = (
        interpreter,
        "-I",
        "-c",
        "from pathlib import Path; "
        "assert not Path('/workspace/.git').exists(); "
        "assert not Path('/home/runner/work').exists(); "
        "p=Path('/workspace/.hepta-write-probe'); failed=False\n"
        "try: p.write_bytes(b'x')\n"
        "except OSError: failed=True\n"
        "assert failed",
    )
    code = _run_bounded(
        _bubblewrap_command(bubblewrap, workspace, probe),
        cwd=None,
        environment=None,
        timeout=min(30, envelope.wall_time_seconds, _remaining_seconds(deadline_ns)),
        memory_bytes=envelope.memory_bytes,
        processes=envelope.processes,
    )
    if code != 0:
        _remaining_seconds(deadline_ns)
        raise EngineeringError("network_isolation_unavailable")
    _remaining_seconds(deadline_ns)
    return bubblewrap


def _normalize_checks(checks: Iterable[Sequence[str]]) -> tuple[tuple[str, ...], ...]:
    raw_checks = bounded_tuple(checks, MAX_CHECKS, "check_limit_exceeded")
    if not raw_checks:
        raise EngineeringError("invalid_check")
    values: list[tuple[str, ...]] = []
    for check in raw_checks:
        if (
            isinstance(check, (str, bytes))
            or not isinstance(check, Sequence)
            or not check
            or len(check) > MAX_COMMAND_ARGUMENTS
            or any(
                not isinstance(item, str)
                or not item
                or "\x00" in item
                or len(item.encode("utf-8")) > MAX_COMMAND_ARGUMENT_BYTES
                for item in check
            )
        ):
            raise EngineeringError("invalid_check")
        if sum(len(item.encode("utf-8")) for item in check) > MAX_COMMAND_BYTES:
            raise EngineeringError("invalid_check")
        values.append(tuple(check))
    return tuple(values)


def sandbox_candidate(
    repository: str | Path,
    envelope: CandidateEnvelope,
    candidate: Candidate,
    checks: Iterable[Sequence[str]],
) -> tuple[Candidate, SandboxReceipt]:
    start = time.monotonic_ns()
    roots, protected = _validate_envelope(envelope)
    deadline_ns = start + envelope.wall_time_seconds * 1_000_000_000
    if (
        candidate.envelope_id != envelope.envelope_id
        or candidate.base_commit != envelope.base_commit
        or not isinstance(candidate.mutation, (Mutation, MutationSet))
    ):
        raise EngineeringError("candidate_envelope_mismatch")
    mutation = _normalize_candidate_mutation(candidate.mutation)
    expected_candidate_id, expected_candidate_digest = _candidate_identity(
        envelope, mutation
    )
    declared_paths = _candidate_mutation_paths(mutation)
    expected_state = "no_change" if not declared_paths else "drafted"
    if (
        candidate.candidate_id != expected_candidate_id
        or candidate.semantic_digest != expected_candidate_digest
        or candidate.changed_paths != declared_paths
        or candidate.state != expected_state
        or candidate.sandbox_receipt_digest is not None
        or any(
            (
                candidate.runtime_authority,
                candidate.merge_authority,
                candidate.selection_authority,
                candidate.release_authority,
            )
        )
    ):
        raise EngineeringError("candidate_envelope_mismatch")
    check_values = _normalize_checks(checks)
    check_set_digest = semantic_digest(check_values)
    try:
        _remaining_seconds(deadline_ns)
        root = Path(repository).resolve(strict=True)
    except OSError:
        raise EngineeringError("git_operation_failed") from None
    if _git(root, "rev-parse", "HEAD", deadline_ns=deadline_ns) != envelope.base_commit:
        raise EngineeringError("source_head_drift")
    source_tree = _git(
        root, "rev-parse", f"{envelope.base_commit}^{{tree}}", deadline_ns=deadline_ns
    )
    if not _valid_sha1(source_tree):
        raise EngineeringError("invalid_git_identity")
    source_boundary_before = _source_boundary_digest(root, deadline_ns=deadline_ns)
    with tempfile.TemporaryDirectory(prefix="hepta-lane-g-") as temporary_name:
        temporary = Path(temporary_name)
        workspace = temporary / "candidate"
        _materialize_exact_tree(
            root,
            envelope.base_commit,
            workspace,
            timeout_seconds=min(60, envelope.wall_time_seconds),
            deadline_ns=deadline_ns,
        )
        if (workspace / ".git").exists() or (workspace / ".git").is_symlink():
            raise EngineeringError("source_tree_mutated")
        base_manifest = _tree_manifest(workspace, deadline_ns=deadline_ns)
        _reject_inline_oracle_mutation(workspace, mutation)
        _apply_candidate_mutation(workspace, mutation)
        candidate_manifest = _tree_manifest(workspace, deadline_ns=deadline_ns)
        changed = _validate_realized_candidate_footprint(
            base_manifest,
            candidate_manifest,
            declared_paths,
        )
        if len(declared_paths) > envelope.maximum_changed_files:
            raise EngineeringError("changed_file_limit")
        if any(not path_is_within(path, roots) for path in changed):
            raise EngineeringError("sandbox_path_escape")
        if any(path_is_within(path, protected) for path in changed):
            raise EngineeringError("protected_path")
        if any(is_candidate_oracle_path(path) for path in changed):
            raise EngineeringError("candidate_oracle_path")
        if (
            _changed_byte_budget(base_manifest, candidate_manifest, changed)
            > envelope.maximum_diff_bytes
        ):
            raise EngineeringError("diff_limit_exceeded")
        state_before = _manifest_digest(candidate_manifest, deadline_ns=deadline_ns)
        sandbox_home = temporary / "home"
        sandbox_tmp = temporary / "tmp"
        sandbox_home.mkdir()
        sandbox_tmp.mkdir()
        bubblewrap: str | None = None
        filesystem_isolated = False
        network_isolated = False
        adapter = "fixture-only"
        if envelope.require_network_isolation:
            bubblewrap = _admit_bubblewrap(workspace, envelope, deadline_ns=deadline_ns)
            filesystem_isolated = True
            network_isolated = True
            adapter = "bubblewrap-unshare-all-ro-workspace-v2"
        environment = _fixture_environment(sandbox_home, sandbox_tmp)
        credential_count = sum(
            1
            for key in environment
            if any(
                token in key.upper()
                for token in ("TOKEN", "SECRET", "KEY", "PASSWORD", "CREDENTIAL")
            )
        )
        results: list[tuple[str, int]] = []
        for check in check_values:
            remaining = _remaining_seconds(deadline_ns)
            label = hashlib.sha256(canonical_json(check)).hexdigest()[:16]
            argv = (
                _bubblewrap_command(bubblewrap, workspace, check)
                if bubblewrap is not None
                else list(check)
            )
            code = _run_bounded(
                argv,
                cwd=None if bubblewrap is not None else workspace,
                environment=None if bubblewrap is not None else environment,
                timeout=remaining,
                memory_bytes=envelope.memory_bytes,
                processes=envelope.processes,
            )
            results.append((label, code))
            if (
                _source_boundary_digest(root, deadline_ns=deadline_ns)
                != source_boundary_before
            ):
                raise EngineeringError("source_tree_mutated")
            if _tree_manifest(workspace, deadline_ns=deadline_ns) != candidate_manifest:
                raise EngineeringError("source_tree_mutated")
            if code != 0:
                break
        source_boundary_after = _source_boundary_digest(root, deadline_ns=deadline_ns)
        if source_boundary_after != source_boundary_before:
            raise EngineeringError("source_tree_mutated")
        post_manifest = _tree_manifest(workspace, deadline_ns=deadline_ns)
        state_after = _manifest_digest(post_manifest, deadline_ns=deadline_ns)
        if post_manifest != candidate_manifest or state_after != state_before:
            raise EngineeringError("source_tree_mutated")
        post_changed = _validate_realized_candidate_footprint(
            base_manifest,
            post_manifest,
            declared_paths,
        )
        if post_changed != changed:
            raise EngineeringError("source_tree_mutated")
        if any(not path_is_within(path, roots) for path in post_changed):
            raise EngineeringError("sandbox_path_escape")
        if any(path_is_within(path, protected) for path in post_changed):
            raise EngineeringError("protected_path")
        if any(is_candidate_oracle_path(path) for path in post_changed):
            raise EngineeringError("candidate_oracle_path")
        source_after = _git(
            root,
            "rev-parse",
            f"{envelope.base_commit}^{{tree}}",
            deadline_ns=deadline_ns,
        )
        if source_after != source_tree:
            raise EngineeringError("source_tree_mutated")
        _remaining_seconds(deadline_ns)
    # TemporaryDirectory cleanup is part of the admitted boundary: it must
    # finish before elapsed duration, receipt provenance or success is returned.
    _remaining_seconds(deadline_ns)
    passed = len(results) == len(check_values) and all(code == 0 for _, code in results)
    receipt = SandboxReceipt(
        candidate.candidate_id,
        envelope.base_commit,
        source_tree,
        source_after,
        tuple(results),
        credential_count,
        network_isolated,
        (time.monotonic_ns() - start) // 1_000_000,
        passed,
        False,
        filesystem_isolated,
        adapter,
        check_set_digest,
        state_before,
        state_after,
        source_boundary_before,
        source_boundary_after,
    )
    receipt_digest = semantic_digest(asdict(receipt))
    if passed and filesystem_isolated and network_isolated:
        state = "sandbox_tested"
    elif passed:
        state = "fixture_tested"
    else:
        state = "rejected"
    tested = Candidate(
        candidate.candidate_id,
        envelope.envelope_id,
        envelope.base_commit,
        mutation,
        candidate.semantic_digest,
        state,
        changed,
        receipt_digest,
    )
    _remaining_seconds(deadline_ns)
    return tested, receipt
