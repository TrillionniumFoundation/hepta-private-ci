#!/usr/bin/env python3
"""Select Cargo owners and reverse dependents from BOTH exact Git revisions.

No build script or network resolver runs while planning. All normal, build,
optional, renamed and target-specific dependencies are included conservatively.
Dev dependencies select their direct consumer's tests, but do not make that
consumer's downstream production crates depend on its test-only dependencies.
Unknown/shared inputs select the entire workspace. An absent or invalid base
never means 'no tests'. The plan is execution input, not a qualification receipt.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.util
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable

try:
    from scripts.hepta_ci_module_paths import literal_module_paths
except ModuleNotFoundError as error:
    if error.name != "scripts":
        raise
    from hepta_ci_module_paths import literal_module_paths


OID = re.compile(r"[0-9a-f]{40}\Z")
WORKSPACE = "codex-rs"
SHARED = {
    "Cargo.toml",
    "Cargo.lock",
    "rust-toolchain",
    "rust-toolchain.toml",
    "justfile",
    "build.rs",
    "MODULE.bazel",
    "MODULE.bazel.lock",
}


def git(root: Path, *args: str) -> bytes:
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout


class ExactTree:
    """Read immutable blobs through one Git process for one exact tree.

    Paths come from NUL-delimited ls-tree output. Only their validated object
    IDs enter the line-delimited batch protocol, so unusual filenames and blob
    payloads cannot become additional requests. No filters or worktree reads run.
    """

    def __init__(self, root: Path, revision: str):
        if not OID.fullmatch(revision):
            raise ValueError("revision must be an exact Git SHA")
        self.root = root
        self.revision = revision
        self.entries: dict[str, tuple[str, str]] = {}
        for record in git(root, "ls-tree", "-r", "-z", revision).split(b"\0"):
            if not record:
                continue
            header, raw_path = record.split(b"\t", 1)
            _mode, kind, object_id = header.decode("ascii").split()
            if not OID.fullmatch(object_id):
                raise ValueError("invalid exact-tree object identity")
            path = raw_path.decode("utf-8")
            if path in self.entries:
                raise ValueError("duplicate exact-tree path")
            self.entries[path] = (kind, object_id)
        self.process = None
        self.errors = None

    def __enter__(self):
        self.errors = tempfile.TemporaryFile()
        try:
            self.process = subprocess.Popen(
                [
                    "git",
                    "--no-replace-objects",
                    "-C",
                    str(self.root),
                    "cat-file",
                    "--batch",
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self.errors,
            )
        except BaseException:
            self.errors.close()
            raise
        return self

    def __exit__(self, error_type, _error, _traceback):
        try:
            try:
                self.process.stdin.close()
            except BrokenPipeError:
                pass
            self.process.stdout.close()
            returncode = self.process.wait()
            self.errors.seek(0)
            errors = self.errors.read()
        finally:
            self.errors.close()
        if error_type is None and returncode:
            raise subprocess.CalledProcessError(
                returncode, self.process.args, stderr=errors
            )

    def read(self, path: str) -> bytes:
        entry = self.entries.get(path)
        if entry is None or entry[0] != "blob":
            raise subprocess.CalledProcessError(
                1,
                ["git", "cat-file", f"{self.revision}:{path}"],
                stderr=b"exact-tree path is not an available blob",
            )
        if self.process is None:
            raise RuntimeError("exact-tree reader is not open")
        object_id = entry[1]
        try:
            self.process.stdin.write(object_id.encode("ascii") + b"\n")
            self.process.stdin.flush()
        except BrokenPipeError as error:
            raise subprocess.CalledProcessError(
                1, self.process.args, stderr=b"Git batch reader stopped"
            ) from error
        header = self.process.stdout.readline(128)
        match = re.fullmatch(rb"([0-9a-f]{40}) blob ([0-9]+)\n", header)
        if match is None or match[1].decode("ascii") != object_id:
            raise ValueError("Git batch response differs from the exact-tree blob")
        size = int(match[2])
        payload = self.process.stdout.read(size)
        if len(payload) != size or self.process.stdout.read(1) != b"\n":
            raise ValueError("incomplete Git batch blob")
        return payload


@dataclass(frozen=True)
class Graph:
    owners: dict[str, str]
    # (dependency, consumer, test-only): preserve dev-edge semantics.
    edges: frozenset[tuple[str, str, bool]]
    members: frozenset[str] | None = None
    conservative: bool = False
    # Exact non-Cargo inputs embedded by Rust macros in either revision.
    external_inputs: frozenset[tuple[str, str]] = frozenset()
    opaque_input_consumers: frozenset[str] = frozenset()

    @property
    def targets(self) -> set[str]:
        return set(self.owners.values()) if self.members is None else set(self.members)


def matches(path: str, pattern: str) -> bool:
    """Cargo-style path globs: '*' does not cross a directory separator."""
    parts, patterns = tuple(path.split("/")), tuple(pattern.split("/"))

    @lru_cache(maxsize=None)
    def match(i: int, j: int) -> bool:
        if j == len(patterns):
            return i == len(parts)
        if patterns[j] == "**":
            return match(i, j + 1) or (i < len(parts) and match(i + 1, j))
        return (
            i < len(parts)
            and fnmatch.fnmatchcase(parts[i], patterns[j])
            and match(i + 1, j + 1)
        )

    return match(0, 0)


# Match the same presentation-only paths used by the outer scope selector.
# Embedded inputs are accounted for FIRST, even when their suffix is .md.
PRESENTATION_INPUTS = frozenset(
    {
        "README.md",
        "CONTRIBUTING.md",
        "docs/modules/SOURCE_BINDINGS.json",
        "docs/modules/MODULE_DOCS.json",
    }
)
INCLUDE = re.compile(r"\b(?P<macro>include(?:_str|_bytes)?)\s*!\s*[({\[]")
INCLUDE_LITERAL = re.compile(
    r'(?:r(?P<hashes>#{0,16})"(?P<raw>.*?)"(?P=hashes)|"(?P<plain>(?:\\.|[^"\\])*)")',
    re.S,
)


OUTLINED_MODULE = re.compile(r"\bmod\s+(?:r#)?([A-Za-z_][A-Za-z0-9_]*)\s*;")


def module_source_inputs(path: str, text: str, tracked: set[str]):
    """Conservative source edges for Rust modules, not only include! macros.

    Top-level #[path] is relative to the physical source file. Inline modules
    and cfg_attr may change that directory; retain their consumer as opaque
    instead of guessing an active cfg or silently treating a module as prose.
    For ordinary outlined modules, consider both Rust directory conventions and
    root-module placement, retaining only paths in the exact Git tree. This is
    bounded discovery, not a replacement compiler or a proof of valid Rust.
    """
    targets = set()
    literals, opaque = literal_module_paths(text)
    directory = posixpath.dirname(path)
    for spelling in literals:
        literal = INCLUDE_LITERAL.fullmatch(spelling)
        if literal is None:
            opaque = True
            continue
        try:
            relative = (
                literal.group("raw")
                if literal.group("raw") is not None
                else json.loads('"' + literal.group("plain") + '"')
            )
        except (ValueError, TypeError):
            opaque = True
            continue
        if (
            not relative
            or "\\" in relative
            or posixpath.isabs(relative)
            or any(ord(char) < 32 for char in relative)
        ):
            opaque = True
            continue
        target = posixpath.normpath(posixpath.join(directory, relative))
        if target in {".", ".."} or target.startswith("../"):
            opaque = True
        elif target in tracked:
            targets.add(target)
        else:
            # A malformed/missing source must not acquire a prose-only pass.
            opaque = True
    stem = posixpath.splitext(posixpath.basename(path))[0]
    for module in OUTLINED_MODULE.finditer(text):
        name = module.group(1)
        for base in (directory, posixpath.join(directory, stem)):
            for suffix in (name + ".rs", name + "/mod.rs"):
                target = posixpath.normpath(posixpath.join(base, suffix))
                if target in tracked:
                    targets.add(target)
    return targets, opaque


def presentation_input(path: str) -> bool:
    return (
        path in PRESENTATION_INPUTS
        or (path.startswith("docs/") and path.endswith(".md"))
        or path.startswith("qualification/module-execution-dossiers/detail/")
        and path.endswith(".md")
    )


def cargo_source_inputs(manifests: dict[str, dict], owners: dict[str, str]):
    """Bind explicit Cargo source paths before classifying presentation inputs.

    Cargo targets and build scripts may live outside their package directory or
    use a non-.rs suffix. The manifest, not the filename, determines ownership.
    No target or build script is executed while discovering these dependencies.
    """
    inputs: set[tuple[str, str]] = set()

    def add(folder: str, relative: object) -> None:
        if (
            not isinstance(relative, str)
            or not relative
            or "\\" in relative
            or any(ord(char) < 32 for char in relative)
            or posixpath.isabs(relative)
        ):
            raise ValueError("invalid Cargo source path")
        target = posixpath.normpath(posixpath.join(folder, relative))
        if target in {".", ".."} or target.startswith("../"):
            raise ValueError("Cargo source path leaves the exact repository")
        inputs.add((target, owners[folder]))

    for folder, document in manifests.items():
        library = document.get("lib", {})
        if not isinstance(library, dict):
            raise ValueError("invalid Cargo library declaration")
        targets = [library]
        for kind in ("bin", "example", "test", "bench"):
            declarations = document.get(kind, [])
            if not isinstance(declarations, list):
                raise ValueError(f"invalid Cargo {kind} declarations")
            targets.extend(declarations)
        for target in targets:
            if not isinstance(target, dict):
                raise ValueError("invalid Cargo target declaration")
            if "path" in target:
                add(folder, target["path"])
        build = document["package"].get("build")
        if isinstance(build, str):
            add(folder, build)
        elif build is not None and type(build) is not bool:
            raise ValueError("invalid Cargo build-script declaration")
    return frozenset(inputs)


def embedded_inputs(
    root: Path,
    revision: str,
    owners: dict[str, str],
    source_inputs: frozenset[tuple[str, str]] = frozenset(),
    *,
    tree: ExactTree | None = None,
):
    """Read exact-tree includes without executing candidate build scripts.

    Literal includes give precise edges. Computed paths conservatively select
    their consumers for any input change. An include! target is Rust source
    regardless of its filename suffix and must be traversed recursively. Text
    and byte payloads are not parsed as Rust. Comments may over-select. Both old
    and new graphs retain removed edges. Cycles are bounded by (path, owner).
    """
    if tree is None:
        with ExactTree(root, revision) as reader:
            return embedded_inputs(root, revision, owners, source_inputs, tree=reader)
    tracked = set(tree.entries)
    result = subprocess.run(
        [
            "git",
            "--no-replace-objects",
            "-C",
            str(root),
            "grep",
            "-l",
            "-z",
            "-E",
            r"include(_str|_bytes)?|mod[[:space:]]|#[[:space:]]*\[",
            revision,
            "--",
            "*.rs",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode not in (0, 1):
        raise subprocess.CalledProcessError(
            result.returncode, result.args, result.stdout, result.stderr
        )
    # Explicit target paths are source entrypoints even when git grep's .rs
    # filter cannot find them or they are outside a conventional Cargo root.
    pending = list(source_inputs)
    prefix = revision + ":"
    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        value = record.decode("utf-8")
        if not value.startswith(prefix):
            raise ValueError("unexpected exact-tree grep identity")
        path = value[len(prefix) :]
        folder = posixpath.dirname(path)
        while folder and folder not in owners:
            folder = posixpath.dirname(folder)
        if folder:
            pending.append((path, owners[folder]))

    @lru_cache(maxsize=None)
    def references(path: str):
        try:
            text = tree.read(path).decode("utf-8")
        except (subprocess.CalledProcessError, UnicodeDecodeError):
            # A comment can mention a nonexistent fragment. Preserve unknown
            # input dependence instead of either breaking unrelated prose work
            # or silently deciding that this consumer has no dependencies.
            # Real missing/invalid source still fails its selected native build.
            return set(), set(), True
        targets, rust_sources, opaque = set(), set(), False
        for include in INCLUDE.finditer(text):
            start = re.compile(r"\s*").match(text, include.end()).end()
            literal = INCLUDE_LITERAL.match(text, start)
            if literal is None:
                opaque = True
                continue
            try:
                relative = (
                    literal.group("raw")
                    if literal.group("raw") is not None
                    else json.loads('"' + literal.group("plain") + '"')
                )
            except (ValueError, TypeError):
                opaque = True
                continue
            if "\\" in relative or "\0" in relative or posixpath.isabs(relative):
                opaque = True
                continue
            target = posixpath.normpath(
                posixpath.join(posixpath.dirname(path), relative)
            )
            if target == ".." or target.startswith("../"):
                opaque = True
            else:
                targets.add(target)
                if include.group("macro") == "include":
                    rust_sources.add(target)
        module_inputs, module_opaque = module_source_inputs(path, text, tracked)
        targets.update(module_inputs)
        rust_sources.update(module_inputs)
        return targets, rust_sources, opaque or module_opaque

    inputs, opaque, visited = set(source_inputs), set(), set()
    while pending:
        path, owner = pending.pop()
        if (path, owner) in visited:
            continue
        visited.add((path, owner))
        targets, rust_sources, unknown = references(path)
        if unknown:
            opaque.add(owner)
        inputs.update((target, owner) for target in targets)
        # Rust source fragments need not have a .rs suffix. Traverse include!
        # sources, never include_str!/include_bytes! payloads masquerading as code.
        pending.extend((target, owner) for target in rust_sources)
    return frozenset(inputs), frozenset(opaque)


def graph(root: Path, revision: str) -> Graph:
    with ExactTree(root, revision) as tree:
        return _graph(root, revision, tree)


def _graph(root: Path, revision: str, tree: ExactTree) -> Graph:
    paths = set(tree.entries)

    @lru_cache(maxsize=None)
    def load(path: str) -> dict:
        return tomllib.loads(tree.read(path).decode("utf-8"))

    root_manifest = load(f"{WORKSPACE}/Cargo.toml")
    workspace = root_manifest["workspace"]
    available = {posixpath.dirname(p) for p in paths if p.endswith("/Cargo.toml")}
    excluded = [
        posixpath.normpath(f"{WORKSPACE}/{p}") for p in workspace.get("exclude", [])
    ]
    members: set[str] = set()
    for member in workspace.get("members", []):
        pattern = posixpath.normpath(f"{WORKSPACE}/{member}")
        matched = {p for p in available if matches(p, pattern)}
        if not matched:
            raise ValueError(f"workspace member has no manifest: {member}")
        members.update(matched)
    members = {p for p in members if not any(matches(p, e) for e in excluded)}
    if "package" in root_manifest:
        members.add(WORKSPACE)
    inherited = workspace.get("dependencies", {})
    manifests: dict[str, dict] = {}
    local_edges: set[tuple[str, str, bool]] = set()
    patch_paths: dict[str, set[str]] = {}
    for table in root_manifest.get("patch", {}).values():
        for alias, declaration in table.items():
            if isinstance(declaration, dict) and "path" in declaration:
                name = declaration.get("package", alias)
                patch_paths.setdefault(name, set()).add(
                    posixpath.normpath(f"{WORKSPACE}/{declaration['path']}")
                )
    pending = list(members)
    # Cargo automatically includes reachable path dependencies inside the
    # workspace, including test-support crates absent from the explicit list.
    while pending:
        folder = pending.pop()
        if folder in manifests:
            continue
        doc = load(f"{folder}/Cargo.toml")
        manifests[folder] = doc
        for section in [doc, *doc.get("target", {}).values()]:
            for kind in ("dependencies", "build-dependencies", "dev-dependencies"):
                for alias, declaration in section.get(kind, {}).items():
                    if not isinstance(declaration, dict):
                        declaration = {"version": declaration}
                    dependency_root = folder
                    if declaration.get("workspace") is True:
                        if alias not in inherited:
                            raise ValueError(f"unknown workspace dependency {alias}")
                        declaration = inherited[alias]
                        dependency_root = WORKSPACE
                        if not isinstance(declaration, dict):
                            declaration = {"version": declaration}
                    name = declaration.get("package", alias)
                    direct = "path" in declaration
                    targets = (
                        {posixpath.normpath(f"{dependency_root}/{declaration['path']}")}
                        if direct
                        else patch_paths.get(name, set())
                    )
                    # Include every possible local patch, regardless of source
                    # or version eligibility. This may over-select, never omit
                    # a reverse consumer when the lock resolver chooses a patch.
                    for target in targets:
                        if target not in available:
                            raise ValueError(f"unresolved local dependency: {target}")
                        target_doc = load(f"{target}/Cargo.toml")
                        if name != target_doc["package"]["name"]:
                            raise ValueError(f"local dependency name mismatch: {alias}")
                        local_edges.add((target, folder, kind == "dev-dependencies"))
                        pending.append(target)
                        if (
                            direct
                            and target.startswith(WORKSPACE + "/")
                            and not any(matches(target, e) for e in excluded)
                            and "workspace" not in target_doc
                        ):
                            members.add(target)
    owners = {p: doc["package"]["name"] for p, doc in manifests.items()}
    if not owners or len(set(owners.values())) != len(owners):
        raise ValueError("empty workspace or duplicate package names")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", n) for n in owners.values()):
        raise ValueError("invalid Cargo package name")
    edges = frozenset((owners[d], owners[c], dev) for d, c, dev in local_edges)
    # Deprecated version-qualified replacements have different resolver
    # semantics. Keep the conservative escape hatch instead of guessing.
    conservative = bool(root_manifest.get("replace"))
    source_inputs = cargo_source_inputs(manifests, owners)
    inputs, opaque = embedded_inputs(root, revision, owners, source_inputs, tree=tree)
    # Build scripts are programs, not just include! declarations. They can read
    # an input under another Cargo owner's directory, even without an include
    # macro. Do not execute them or trust candidate-declared input lists while
    # planning. Until trusted dep-info can narrow the set, select these owners
    # (and their reverse consumers) for every nonempty exact-tree change set.
    # Cargo's automatic build.rs is disabled only by package.build = false.
    opaque |= frozenset(
        owners[folder]
        for folder, document in manifests.items()
        if document["package"].get("build") is not False
        and (
            document["package"].get("build") is not None
            or f"{folder}/build.rs" in paths
        )
    )
    return Graph(
        owners,
        edges,
        frozenset(owners[p] for p in members),
        conservative,
        inputs,
        opaque,
    )


def select_packages(paths: Iterable[str], before: Graph, after: Graph) -> dict:
    changed = set()
    reasons = set()
    has_changed_input = False
    input_owners: dict[str, set[str]] = {}
    for path, owner in before.external_inputs | after.external_inputs:
        input_owners.setdefault(path, set()).add(owner)
    # Resolve each revision independently: adding/removing a nested package
    # changes its parent's ownership even when the workspace manifest is unchanged.
    for path in paths:
        parts = path.split("/")
        if (
            not path
            or path.startswith("/")
            or ".." in parts
            or "\\" in path
            or "\0" in path
        ):
            raise ValueError(f"invalid repository path: {path!r}")
        has_changed_input = True
        if path in SHARED or path in {f"{WORKSPACE}/{p}" for p in SHARED}:
            reasons.add(f"shared build input: {path}")
            continue
        if path.startswith((".cargo/", f"{WORKSPACE}/.cargo/", ".github/", "scripts/")):
            reasons.add(f"shared CI input: {path}")
            continue
        consumers = input_owners.get(path, set())
        changed.update(consumers)
        if presentation_input(path):
            continue
        owned = bool(consumers)
        for mapping in (before.owners, after.owners):
            # Walking ancestors costs path depth, not a scan of every package
            # for every changed file. Only the deepest owner in each tree counts.
            folder = posixpath.dirname(path)
            while folder:
                if folder in mapping:
                    changed.add(mapping[folder])
                    owned = True
                    break
                folder = posixpath.dirname(folder)
        if not owned:
            reasons.add(f"unowned input: {path}")
            continue
        if path.endswith("/build.rs"):
            reasons.add(f"build script: {path}")
    # Opaque means the input path is unknown, not that its suffix must be .md.
    # A computed include may read another package's JSON, SQL or Rust fragment.
    # Union once after iterating paths to keep planning linear in changed paths
    # plus consumers, and leave an empty diff empty even for opaque readers.
    if has_changed_input:
        changed.update(before.opaque_input_consumers | after.opaque_input_consumers)
    current = after.targets
    if before.conservative or after.conservative:
        reasons.add("local registry override; full resolver fallback")
    if reasons:
        return {
            "packages": sorted(current),
            "full_workspace": True,
            "changed_packages": sorted(changed),
            "reasons": sorted(reasons),
        }
    # Build reverse adjacency once. Re-scanning every edge for every reached
    # package makes a long dependency chain quadratic in workspace size.
    # Keep dev and production edges distinct, including across both revisions.
    reverse: dict[str, list[tuple[str, bool]]] = {}
    for source, consumer, dev_only in before.edges | after.edges:
        reverse.setdefault(source, []).append((consumer, dev_only))
    affected = set(changed)
    pending = list(changed)
    tests = set()
    while pending:
        dependency = pending.pop()
        for consumer, dev_only in reverse.get(dependency, ()):
            tests.add(consumer)
            if not dev_only and consumer not in affected:
                affected.add(consumer)
                pending.append(consumer)
    return {
        "packages": sorted((affected | tests) & current),
        "full_workspace": False,
        "changed_packages": sorted(changed),
        "reasons": [],
    }


def plan(
    root: Path, base: str | None, tested: str, *, force_full: bool = False
) -> dict:
    after = graph(root, tested)
    if force_full:
        return {
            "packages": sorted(after.targets),
            "full_workspace": True,
            "changed_packages": [],
            "reasons": ["explicit full qualification"],
        }
    if not base or not OID.fullmatch(base) or base == "0" * 40:
        return {
            "packages": sorted(after.targets),
            "full_workspace": True,
            "changed_packages": [],
            "reasons": ["no exact base"],
        }
    try:
        before = graph(root, base)
        paths = git(
            root,
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--name-only",
            "--no-renames",
            "-z",
            base,
            tested,
            "--",
        )
    except (
        subprocess.CalledProcessError,
        ValueError,
        KeyError,
        tomllib.TOMLDecodeError,
    ):
        return {
            "packages": sorted(after.targets),
            "full_workspace": True,
            "changed_packages": [],
            "reasons": ["base graph unavailable; full fallback"],
        }
    return select_packages(
        (p.decode("utf-8") for p in paths.split(b"\0") if p), before, after
    )


def deterministic_shard(selected: dict, index: int, count: int) -> dict:
    """Partition the complete exact-graph set without dropping any native test."""
    if (
        type(index) is not int
        or type(count) is not int
        or not 1 <= count <= 4
        or not 0 <= index < count
    ):
        raise ValueError("invalid bounded Cargo impact shard")
    packages = selected["packages"]
    if packages != sorted(set(packages)):
        raise ValueError("noncanonical full Cargo impact package list")
    if selected["full_workspace"] and count != 1:
        raise ValueError("full workspace fallback cannot be silently sharded")
    parts = [packages[i::count] for i in range(count)]
    if sorted(p for part in parts for p in part) != packages:
        raise ValueError("Cargo impact shards lost or duplicated packages")
    return {
        "index": index,
        "count": count,
        "packages": parts[index],
        "full_selected_packages": len(packages),
        "coverage_digest": hashlib.sha256(
            json.dumps(packages, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
    }


def execution_shard(
    selected: dict, index: int, count: int, *, action: str = "test"
) -> dict:
    """Keep full Cargo resolution; partition only its Nextest test identifiers."""
    if not 1 <= count <= 4 or not 0 <= index < count:
        raise ValueError("expected 1-4 shards and a zero-based index")
    packages = selected["packages"]
    if packages != sorted(set(packages)):
        raise ValueError("Cargo impact packages must be unique and sorted")
    full_test_partition = selected["full_workspace"] and action == "test" and count > 1
    if selected["full_workspace"]:
        assigned = packages if full_test_partition or index == 0 else []
    else:
        assigned = packages[index::count]
    shard = {
        "index": index,
        "count": count,
        "packages": assigned,
        "full_selected_packages": len(packages),
        "coverage_digest": hashlib.sha256(
            json.dumps(packages, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
    }
    if full_test_partition:
        shard.update(
            partition_mode="nextest-hash",
            test_partition=f"hash:{index + 1}/{count}",
        )
    return shard


def execution_command(
    selected: dict, action: str, *, shard: dict | None = None,
    test_partition: str | None = None,
) -> list[str] | None:
    """Apply one exact-revision impact plan to each native check.

    An explicit bounded shard retains the original Source call contract. The
    full-workspace test fallback retains the complete Cargo graph and partitions
    only Nextest test identifiers. Non-test checks remain on their first shard.
    """
    if shard is not None:
        selected = {**selected, "packages": shard["packages"]}
        shard_partition = shard.get("test_partition")
        if test_partition is not None and shard_partition not in (None, test_partition):
            raise ValueError("conflicting explicit test partition")
        if test_partition is None:
            test_partition = shard_partition
    if test_partition is not None:
        match = re.fullmatch(r"hash:([1-4])/([2-4])", test_partition)
        if (
            action != "test"
            or not selected["full_workspace"]
            or match is None
            or int(match[1]) > int(match[2])
        ):
            raise ValueError("test partition requires a full-workspace test shard")
    if action == "plan" or not selected["packages"]:
        return None
    packages = []
    if not selected["full_workspace"]:
        for package in selected["packages"]:
            packages.extend(["-p", package])
    # hepta_ci_v8 resolves the production sandbox-enabled native artifact.
    # Match that ABI only when this shard actually selects the wrapper crate;
    # its optional default must remain unchanged for the release-pair canary.
    features = (
        ["--features", "codex-v8-poc/sandbox"]
        if "codex-v8-poc" in selected["packages"]
        else []
    )
    if action == "test":
        return [
            "just",
            "test",
            "--locked",
            *(["--workspace"] if selected["full_workspace"] else packages),
            *features,
            *(["--partition", test_partition] if test_partition is not None else []),
        ]
    if action == "fmt":
        return [
            "cargo",
            "fmt",
            *(["--all"] if selected["full_workspace"] else packages),
            "--",
            "--check",
        ]
    if action == "clippy":
        return [
            "cargo",
            "clippy",
            "--locked",
            *(["--workspace"] if selected["full_workspace"] else packages),
            "--all-targets",
            *features,
            "--",
            "-D",
            "warnings",
        ]
    raise ValueError("unknown native check")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base")
    parser.add_argument("--tested", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--run", action="store_true", help="execute the plan with just test --locked"
    )
    parser.add_argument(
        "--action", choices=["plan", "test", "fmt", "clippy"], default="plan"
    )
    parser.add_argument(
        "--full", action="store_true", help="explicitly qualify the entire workspace"
    )
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--github-output", type=Path)
    parser.add_argument(
        "--record-output",
        type=Path,
        help="record the selected native command with hepta_ci_exec",
    )
    args = parser.parse_args()
    if args.run and args.action != "plan":
        parser.error("--run is the compatibility alias for --action test")
    if args.record_output and not args.run and args.action == "plan":
        parser.error("--record-output requires a native execution action")
    if not OID.fullmatch(args.tested):
        parser.error("--tested must be an exact 40-character SHA")
    if git(args.root, "rev-parse", "HEAD").decode().strip() != args.tested:
        parser.error("checkout differs from --tested")
    git(args.root, "diff", "--no-ext-diff", "--quiet", "HEAD", "--")
    selected = plan(args.root, args.base, args.tested, force_full=args.full)
    action = "test" if args.run else args.action
    try:
        shard = (
            execution_shard(selected, args.shard_index, args.shard_count, action=action)
            if selected["full_workspace"]
            else deterministic_shard(selected, args.shard_index, args.shard_count)
        )
    except ValueError as error:
        parser.error(str(error))
    payload = {"tested_sha": args.tested, "base_sha": args.base, **selected}
    if args.shard_count > 1:
        payload["execution_shard"] = shard
    runtime = None
    binary_plan = []
    if action == "test" and shard["packages"]:
        spec = importlib.util.spec_from_file_location(
            "hepta_ci_runtime_binaries",
            Path(__file__).with_name("hepta_ci_runtime_binaries.py"),
        )
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        binary_plan = runtime.binary_plan(shard["packages"])
        if binary_plan:
            payload["test_binary_builds"] = runtime.build_commands(binary_plan)
    text = json.dumps(payload, sort_keys=True) + "\n"
    print(text, end="")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    if args.github_output:
        with args.github_output.open("a", encoding="utf-8") as stream:
            stream.write(f"has_packages={str(bool(selected['packages'])).lower()}\n")
            stream.write(f"full_workspace={str(selected['full_workspace']).lower()}\n")
    command = execution_command(
        {**selected, "packages": shard["packages"]}, action,
        test_partition=shard.get("test_partition"),
    )
    if command is not None:
        environment = None
        artifacts = []
        if binary_plan:
            preparation_failed = False
            try:
                artifacts = runtime.build_binaries(
                    args.root / WORKSPACE, binary_plan, args.record_output
                )
            except (OSError, subprocess.SubprocessError) as error:
                preparation_failed = True
                print(
                    json.dumps(
                        {
                            "kind": "runtime_binary_preparation",
                            "tested_sha": args.tested,
                            "status": "failed",
                            "error_type": type(error).__name__,
                            "error": str(error),
                            "exit_code": 2,
                        },
                        sort_keys=True,
                    ),
                    file=sys.stderr,
                    flush=True,
                )
                raise SystemExit(2) from error
            except BaseException as error:
                preparation_failed = not isinstance(
                    error, SystemExit
                ) or error.code not in (None, 0)
                raise
            finally:
                try:
                    git(args.root, "diff", "--no-ext-diff", "--quiet", "HEAD", "--")
                except (OSError, subprocess.SubprocessError) as error:
                    source_exit = (
                        error.returncode
                        if isinstance(error, subprocess.CalledProcessError)
                        else 2
                    )
                    print(
                        json.dumps(
                            {
                                "kind": "runtime_binary_source_check",
                                "tested_sha": args.tested,
                                "status": "failed",
                                "source_unchanged": False if source_exit == 1 else None,
                                "error_type": type(error).__name__,
                                "preparation_failed": preparation_failed,
                            },
                            sort_keys=True,
                        ),
                        file=sys.stderr,
                        flush=True,
                    )
                    # The source gate still stops the suite. A secondary check
                    # failure must not replace the original preparation failure.
                    if not preparation_failed:
                        raise SystemExit(
                            source_exit if source_exit >= 0 else 128 - source_exit
                        ) from error
            payload["runtime_binary_artifacts"] = artifacts
            git(args.root, "diff", "--no-ext-diff", "--quiet", "HEAD", "--")
            text = json.dumps(payload, sort_keys=True) + "\n"
            print(text, end="")
            if args.output:
                args.output.write_text(text, encoding="utf-8")
            environment = runtime.test_environment(
                artifacts, shard["packages"], os.environ
            )
        if action == "test":
            spec = importlib.util.spec_from_file_location(
                "hepta_ci_native_binaries",
                Path(__file__).with_name("hepta_ci_native_binaries.py"),
            )
            native = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(native)
            code = native.run_planned_tests(
                args.root,
                command,
                args.tested,
                args.output,
                args.record_output,
                runtime_artifacts=artifacts,
                runtime_plan=binary_plan,
                environment=environment,
            )
            git(args.root, "diff", "--no-ext-diff", "--quiet", "HEAD", "--")
            raise SystemExit(code)
        if args.record_output:
            command = [
                sys.executable,
                str(Path(__file__).with_name("hepta_ci_exec.py")),
                "--output",
                str(args.record_output.resolve()),
                "--",
                *command,
            ]
        result = subprocess.run(
            command, cwd=args.root / WORKSPACE, env=environment, check=False
        )
        git(args.root, "diff", "--no-ext-diff", "--quiet", "HEAD", "--")
        raise SystemExit(
            result.returncode if result.returncode >= 0 else 128 - result.returncode
        )


if __name__ == "__main__":
    main()
