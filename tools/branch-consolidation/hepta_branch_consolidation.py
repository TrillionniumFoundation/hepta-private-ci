#!/usr/bin/env python3
"""Inventory and safely retire merged refs; never merge unreviewed source."""

import argparse
from collections import deque
from contextvars import ContextVar
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REMOTE_URL = f"https://github.com/{REPOSITORY}.git"
SCHEMA = "hepta.branch-retirement.v4"
PROTECTION_PROFILE = "selection-and-hia-ancestry.v1"
DEFAULT_PROTECTION = Path(__file__).with_name("protected-branches.json")
_STRICT_GIT: ContextVar[bool] = ContextVar("strict_retirement_git", default=False)
SELECTION_SCHEMA = "hepta.branch-retirement-selection.v1"
MAX_REMOTE_HEADS = 20_000
MAX_BRANCHES = MAX_REMOTE_HEADS
DELETE_BATCH_SIZE = 100
DEFAULT_LONG_GIT_TIMEOUT_SECONDS = 7_200
SHA = re.compile(r"[0-9a-f]{40}\Z")


from hepta_branch_protection import (
    PROTECTION_SCHEMA,
    RefSafetyError,
    freeze_protection,
    protected_branches,
)


def git(
    root: Path,
    *args: str,
    check: bool = True,
    input_text: str | None = None,
    env: dict[str, str] | None = None,
    timeout_seconds: int = 300,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            *args,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="surrogateescape",
        timeout=timeout_seconds,
        input=input_text,
        env=(
            {**(os.environ if env is None else env), "GIT_NO_REPLACE_OBJECTS": "1"}
            if _STRICT_GIT.get()
            else env
        ),
    )
    if check and result.returncode:
        raise RefSafetyError(f"git {args[0]} failed: {result.stderr[-4000:]}")
    return result


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validated_remote_url(root: Path, *, expected_url: str | None = None) -> str:
    """Bind every expanded read/write destination to the selected repository."""
    fetch_urls = git(root, "remote", "get-url", "--all", "origin").stdout.splitlines()
    push_urls = git(
        root, "remote", "get-url", "--push", "--all", "origin"
    ).stdout.splitlines()
    allowed = {REMOTE_URL}
    if REMOTE_URL.startswith("https://github.com/"):
        allowed.add(REMOTE_URL.removesuffix(".git"))
    if (
        len(fetch_urls) != 1
        or len(push_urls) != 1
        or any(url not in allowed for url in fetch_urls + push_urls)
    ):
        raise RefSafetyError(
            "Origin requires one read URL and one push URL for the selected repository"
        )
    if expected_url is not None and fetch_urls[0] != expected_url:
        raise RefSafetyError("Remote changed after planning")
    return fetch_urls[0]


def ancestor(root: Path, older: str, newer: str) -> bool:
    result = git(root, "merge-base", "--is-ancestor", older, newer, check=False)
    if result.returncode not in (0, 1):
        raise RefSafetyError("Cannot determine commit ancestry")
    return result.returncode == 0


def remote_heads(root: Path, *, require_main: bool = True) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in git(root, "ls-remote", "--heads", "origin").stdout.splitlines():
        sha, ref = line.split("\t", 1)
        if not ref.startswith("refs/heads/") or not SHA.fullmatch(sha):
            raise RefSafetyError("Unexpected remote ref encoding")
        name = ref.removeprefix("refs/heads/")
        if name in result:
            raise RefSafetyError("Duplicate remote branch in inventory")
        result[name] = sha
    if (require_main and "main" not in result) or len(result) > min(
        MAX_REMOTE_HEADS, MAX_BRANCHES
    ):
        raise RefSafetyError("Missing main or excessive branch count")
    return result


def validate_selection(selection: Any) -> dict[str, Any]:
    if not isinstance(selection, dict) or selection.get("schema") != SELECTION_SCHEMA:
        raise RefSafetyError("An explicit branch selection manifest is required")
    if selection.get("repository") != REPOSITORY:
        raise RefSafetyError("Wrong selection repository")
    baseline = selection.get("classificationBase")
    if not isinstance(baseline, str) or not SHA.fullmatch(baseline):
        raise RefSafetyError("Selection requires a frozen classification base")
    for field in ("branches", "excludedBranches"):
        refs = selection.get(field)
        if not isinstance(refs, dict) or len(refs) > min(
            MAX_REMOTE_HEADS, MAX_BRANCHES
        ):
            raise RefSafetyError("Selection must contain bounded exact ref maps")
        if any(
            not isinstance(name, str)
            or not isinstance(sha, str)
            or not SHA.fullmatch(sha)
            for name, sha in refs.items()
        ):
            raise RefSafetyError("Selection contains an invalid branch or SHA")
    if set(selection["branches"]) & set(selection["excludedBranches"]):
        raise RefSafetyError("Selected and excluded branches overlap")
    if "main" in selection["branches"]:
        raise RefSafetyError("Main cannot be selected for retirement")
    return selection


def is_hia_path(path: str) -> bool:
    return any(
        "hia" in part.casefold() or part.casefold().endswith((".hepta", ".hia"))
        for part in path.split("/")
    )


def hia_protection(root: Path, name: str, sha: str, baseline: str) -> bool:
    if "hia" in name.casefold():
        return True
    # Keep the premerge classification base. Walking exclusive history catches
    # added-then-deleted paths and source changes hidden by a later merge.
    # Disabling rename detection retains source paths moved out of HIA directories.
    paths = git(
        root,
        "log",
        "--format=",
        "--name-only",
        "--no-renames",
        "-z",
        "--full-history",
        "--root",
        "--diff-merges=first-parent",
        sha,
        "--not",
        baseline,
        "--",
    ).stdout
    return any(is_hia_path(path) for path in paths.split("\0") if path)


def preservation_reason(
    root: Path,
    name: str,
    sha: str,
    preserved: set[str],
    *,
    root_entries: tuple[str, ...] | None = None,
    classification_base: str | None = None,
    history_protected: bool | None = None,
) -> str | None:
    """Keep HIA work even when its head has already been merged into main."""
    if name in preserved:
        return "explicit_preservation"
    if "hia" in name.casefold():
        return "hia_branch_name"
    entries = (
        root_entries
        if root_entries is not None
        else (
            git(root, "ls-tree", "-r", "-t", "--name-only", "-z", sha).stdout.split(
                "\0"
            )
        )
    )
    tree_protected = any(is_hia_path(entry) for entry in entries)
    if classification_base is None:
        return "hia_source_tree" if tree_protected else None
    if history_protected is None:
        history_protected = hia_protection(root, name, sha, classification_base)
    if history_protected:
        return "hia_source_tree" if tree_protected else "hia_source_history"
    # Only unchanged shared-baseline paths may be ignored. Explicit historical
    # exclusions and preserved names are checked before reaching this decision.
    return None


def frozen_head_trees(root: Path, heads: dict[str, str]) -> dict[str, str]:
    """Match the frozen refs and read their commit trees without per-ref processes."""
    local_refs = dict(
        line.split("\0", 1)
        for line in git(
            root,
            "for-each-ref",
            "--format=%(refname)%00%(objectname)",
            "refs/remotes/origin/",
        ).stdout.splitlines()
    )
    if any(
        local_refs.get(f"refs/remotes/origin/{name}") != sha
        for name, sha in heads.items()
    ):
        raise RefSafetyError("Remote changed during inventory; create a new plan")
    commits = sorted(set(heads.values()))
    trees = dict(
        line.split("\0", 1)
        for line in git(
            root,
            "log",
            "--no-walk=unsorted",
            "--format=%H%x00%T",
            "--stdin",
            input_text="\n".join(commits) + "\n",
        ).stdout.splitlines()
    )
    if set(trees) != set(commits) or any(len(tree) != 40 for tree in trees.values()):
        raise RefSafetyError("Cannot read every frozen head as a commit")
    return trees


def root_tree_entries(root: Path, trees: set[str]) -> dict[str, tuple[str, ...]]:
    """Read root names and one recursive HIA witness without flattening every path."""
    result = {}
    pending = deque(sorted(trees))
    scheduled = set(trees)
    parents: dict[str, list[tuple[str, str]]] = {}
    remaining = {}
    witnesses = {}
    while pending:
        batch = [pending.popleft() for _ in range(min(len(pending), 256))]
        process = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "cat-file",
                "--batch",
            ],
            input=("\n".join(batch) + "\n").encode("ascii"),
            capture_output=True,
            timeout=300,
            env=(
                {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}
                if _STRICT_GIT.get()
                else None
            ),
        )
        if process.returncode:
            raise RefSafetyError(f"Cannot read root trees: {process.stderr[-4000:]!r}")
        data = process.stdout
        offset = 0
        for tree in batch:
            line_end = data.find(b"\n", offset)
            header = data[offset:line_end].split(b" ") if line_end >= 0 else []
            if (
                len(header) != 3
                or header[:2] != [tree.encode("ascii"), b"tree"]
                or not header[2].isdigit()
            ):
                raise RefSafetyError("Unexpected root-tree batch response")
            body_start = line_end + 1
            body_end = body_start + int(header[2])
            if data[body_end : body_end + 1] != b"\n":
                raise RefSafetyError("Incomplete root-tree batch response")
            body = data[body_start:body_end]
            entries = []
            children = []
            position = 0
            while position < len(body):
                space = body.find(b" ", position)
                nul = body.find(b"\0", space + 1) if space >= 0 else -1
                if space <= position or nul <= space + 1 or nul + 21 > len(body):
                    raise RefSafetyError("Invalid root-tree entry")
                name = body[space + 1 : nul].decode("utf-8", "surrogateescape")
                entries.append(name)
                if body[position:space] in (b"40000", b"040000"):
                    children.append((name, body[nul + 1 : nul + 21].hex()))
                position = (
                    nul + 21
                )  # A SHA-1 tree entry ends with its 20-byte object ID.
            if tree in trees:
                result[tree] = tuple(entries)
            witness = next(
                (entry for entry in entries if is_hia_path(entry)),
                None,
            )
            if witness is not None:
                witnesses[tree] = witness
                children = []  # A matching directory already preserves its whole subtree.
            remaining[tree] = len(children)
            for name, child in children:
                parents.setdefault(child, []).append((tree, name))
                if child not in scheduled:
                    scheduled.add(child)
                    pending.append(child)
            offset = body_end + 1
        if offset != len(data):
            raise RefSafetyError("Unexpected data after root-tree batch")

    # Resolve shared subtrees once, then propagate at most one path to each parent.
    ready = deque(tree for tree, count in remaining.items() if count == 0)
    while ready:
        child = ready.popleft()
        for parent, name in parents.get(child, ()):
            if child in witnesses and parent not in witnesses:
                witnesses[parent] = f"{name}/{witnesses[child]}"
            remaining[parent] -= 1
            if remaining[parent] == 0:
                ready.append(parent)
    if any(remaining.values()):
        raise RefSafetyError("Cyclic replacement tree metadata cannot be classified")
    for tree, witness in witnesses.items():
        if tree in result and witness not in result[tree]:
            result[tree] += (witness,)
    return result


def remote_default(root: Path) -> str:
    for line in git(
        root, "ls-remote", "--symref", "origin", "HEAD"
    ).stdout.splitlines():
        if line.startswith("ref: refs/heads/") and line.endswith("\tHEAD"):
            return line.removeprefix("ref: refs/heads/").removesuffix("\tHEAD")
    raise RefSafetyError("Cannot identify the live remote default branch")


def fetch_heads(
    root: Path,
    *,
    long_git_timeout_seconds: int = DEFAULT_LONG_GIT_TIMEOUT_SECONDS,
) -> None:
    git(
        root,
        "fetch",
        "--no-tags",
        "origin",
        "+refs/heads/*:refs/remotes/origin/*",
        timeout_seconds=long_git_timeout_seconds,
    )


def verify_independent_backup(
    root: Path,
    bundle: Path,
    heads: dict[str, str],
    *,
    long_git_timeout_seconds: int = DEFAULT_LONG_GIT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Prove frozen refs and their complete object graph restore without the source."""
    roots = "\n".join(sorted(set(heads.values()))) + "\n"
    source_env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    source_objects = set(
        git(
            root,
            "rev-list",
            "--objects",
            "--no-object-names",
            "--stdin",
            input_text=roots,
            env=source_env,
            timeout_seconds=long_git_timeout_seconds,
        ).stdout.splitlines()
    )
    isolated_env = {
        key: value for key, value in os.environ.items() if not key.startswith("GIT_")
    }
    isolated_env.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    with tempfile.TemporaryDirectory(
        prefix="independent-restore-", dir=bundle.parent
    ) as temporary:
        restored = Path(temporary)
        git(restored, "init", "--bare", "--template=", env=isolated_env)
        git(
            restored,
            "-c",
            "fetch.fsckObjects=true",
            "fetch",
            "--no-tags",
            "--no-write-fetch-head",
            str(bundle.resolve()),
            "+refs/*:refs/*",
            env=isolated_env,
            timeout_seconds=long_git_timeout_seconds,
        )
        if any(
            (restored / "objects" / "info" / name).exists()
            for name in ("alternates", "http-alternates")
        ):
            raise RefSafetyError(
                "Independent backup restore contains object alternates"
            )
        if list((restored / "objects" / "pack").glob("*.promisor")) or (
            git(
                restored, "rev-parse", "--is-shallow-repository", env=isolated_env
            ).stdout.strip()
            != "false"
        ):
            raise RefSafetyError("Independent backup restore is partial or shallow")
        restored_refs = dict(
            line.split(" ", 1)
            for line in git(
                restored,
                "for-each-ref",
                "--format=%(refname) %(objectname)",
                env=isolated_env,
            ).stdout.splitlines()
        )
        if any(
            restored_refs.get(f"refs/remotes/origin/{name}") != sha
            for name, sha in heads.items()
        ):
            raise RefSafetyError(
                "Independent backup restore does not match every frozen head"
            )
        git(
            restored,
            "update-ref",
            "--no-deref",
            "HEAD",
            heads["main"],
            env=isolated_env,
        )
        git(
            restored,
            "fsck",
            "--full",
            "--strict",
            "--no-reflogs",
            env=isolated_env,
            timeout_seconds=long_git_timeout_seconds,
        )
        restored_objects = set(
            git(
                restored,
                "rev-list",
                "--objects",
                "--no-object-names",
                "--stdin",
                input_text=roots,
                env=isolated_env,
                timeout_seconds=long_git_timeout_seconds,
            ).stdout.splitlines()
        )
        if restored_objects != source_objects:
            raise RefSafetyError(
                "Independent backup restore has a different reachable object graph"
            )
    return {
        "schema": "hepta.branch-backup-restoration.v1",
        "independent": True,
        "frozenHeadCount": len(heads),
        "frozenHeadsSha256": hashlib.sha256(
            json.dumps(heads, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "reachableObjectCount": len(source_objects),
        "reachableObjectsSha256": hashlib.sha256(
            ("\n".join(sorted(source_objects)) + "\n").encode("ascii")
        ).hexdigest(),
    }


def absent_protected_heads(
    expected: dict[str, str],
    observed: dict[str, str],
    protection: dict[str, Any] | None,
) -> dict[str, str]:
    if protection is None:
        return {}
    pinned = {**protection["protectedHeads"], **protection["protectedBaseHeads"]}
    return {
        name: sha
        for name, sha in expected.items()
        if name != "main" and name not in observed and pinned.get(name) == sha
    }


def inventory_changes(
    expected: dict[str, str],
    observed: dict[str, str],
    *,
    protected_absences: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Require stable ordinary refs; an absent pinned protected name never releases its history."""
    expected = {name: sha for name, sha in expected.items() if name != "main"}
    observed = {name: sha for name, sha in observed.items() if name != "main"}
    return {
        "added": {name: sha for name, sha in observed.items() if name not in expected},
        "removed": {
            name: sha
            for name, sha in expected.items()
            if name not in observed and (protected_absences or {}).get(name) != sha
        },
        "changed": {
            name: {"expected": expected[name], "observed": observed[name]}
            for name in expected.keys() & observed.keys()
            if expected[name] != observed[name]
        },
    }


def write_attempt_journal(output: Path, name: str, attempt: dict[str, Any]) -> None:
    """Publish one exclusive, durable pre-mutation observation, never overwrite or replay it."""
    try:
        with (output / name).open("x", encoding="utf-8") as stream:
            json.dump(attempt, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "posix":
            directory_fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    except FileExistsError as error:
        raise RefSafetyError(
            "Another application attempt already owns this plan"
        ) from error


def observe_protection(
    root: Path,
    heads: dict[str, str],
    protection: dict[str, Any] | None,
) -> tuple[dict[str, list[str]], dict[str, Any] | None]:
    if protection is None:
        return {}, None
    protected = protected_branches(root, heads, protection)
    return protected, freeze_protection(heads, protection, protected)


def plan_retirement(
    root: Path,
    output: Path,
    selection: Any = None,
    *,
    preserve_branches: tuple[str, ...] = (),
    skip_unmerged_previews: bool = False,
    skip_unmerged_analysis: bool = False,
    batch_inventory: bool = False,
    protection_manifest: dict[str, Any] | None = None,
    long_git_timeout_seconds: int = DEFAULT_LONG_GIT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    token = _STRICT_GIT.set(True)
    try:
        selection = validate_selection(selection)
        remote_url = validated_remote_url(root)
        if git(root, "rev-parse", "--is-shallow-repository").stdout.strip() != "false":
            raise RefSafetyError(
                "Full backup requires complete history; shallow repositories are refused"
            )
        output.mkdir(parents=True, exist_ok=False)
        fetch_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
        heads = remote_heads(root)
        default = remote_default(root)
        protected, frozen_protection = observe_protection(
            root, heads, protection_manifest
        )
        preserved = set(preserve_branches)
        unknown = preserved.difference(heads)
        if unknown:
            raise RefSafetyError(
                f"Preserved branches are absent from the inventory: {sorted(unknown)}"
            )
        trees = frozen_head_trees(root, heads)
        main_ancestors = set(
            git(
                root,
                "rev-list",
                heads["main"],
                timeout_seconds=long_git_timeout_seconds,
            ).stdout.splitlines()
        )
        if selection["classificationBase"] not in main_ancestors:
            raise RefSafetyError("Classification base is not retained by main")
        if any(heads.get(name) != sha for name, sha in selection["branches"].items()):
            raise RefSafetyError("Selected branch changed or is absent; reclassify it")
        entries = root_tree_entries(
            root,
            {
                trees[sha]
                for name, sha in heads.items()
                if name not in preserved and "hia" not in name.casefold()
            },
        )
        rows = []
        history_protection: dict[str, bool] = {}
        for name, sha in sorted(heads.items()):
            included = sha in main_ancestors
            selected = selection["branches"].get(name) == sha
            excluded = name in selection["excludedBranches"]
            if selected and name not in preserved and "hia" not in name.casefold():
                if sha not in history_protection:
                    history_protection[sha] = hia_protection(
                        root,
                        name,
                        sha,
                        selection["classificationBase"],
                    )
            keep = preservation_reason(
                root,
                name,
                sha,
                preserved,
                root_entries=entries.get(trees[sha]),
                classification_base=selection["classificationBase"]
                if selected
                else None,
                history_protected=history_protection.get(sha),
            )
            if excluded:
                keep = "explicit_exclusion"
            row: dict[str, Any] = {
                "branch": name,
                "sha": sha,
                "tree": trees[sha],
                "ancestorOfMain": included,
                "disposition": "keep_main"
                if name == "main"
                else (
                    "keep_default"
                    if name == default
                    else (
                        "keep_excluded"
                        if excluded
                        else (
                            "keep_preserved"
                            if keep
                            else (
                                "keep_unselected"
                                if not selected
                                else (
                                    "eligible_merged" if included else "keep_unmerged"
                                )
                            )
                        )
                    )
                ),
            }
            if protection_manifest is not None:
                row["protectionReasons"] = protected.get(name, [])
                if name in protected and name not in ("main", default) and not excluded:
                    row["disposition"] = "keep_protected"
                    keep = keep or "protected_ancestry"
            if keep:
                row["preservationReason"] = keep
            if not included and skip_unmerged_analysis:
                row["unmergedAnalysisStatus"] = "skipped_by_request"
                row["unmergedPreviewStatus"] = "skipped_with_analysis"
            elif not included:
                bases = git(
                    root, "merge-base", "--all", heads["main"], sha, check=False
                )
                if bases.returncode not in (0, 1):
                    raise RefSafetyError("Cannot compute merge bases")
                row["mergeBases"] = bases.stdout.splitlines()
                if skip_unmerged_previews:
                    row["unmergedPreviewStatus"] = "skipped_by_request"
                elif len(row["mergeBases"]) == 1:
                    row["changedPaths"] = (
                        git(
                            root,
                            "diff",
                            "--name-only",
                            "-z",
                            row["mergeBases"][0],
                            sha,
                        )
                        .stdout.rstrip("\0")
                        .split("\0")
                    )
                    preview = git(
                        root,
                        "merge-tree",
                        "--write-tree",
                        heads["main"],
                        sha,
                        check=False,
                    )
                    if preview.returncode not in (0, 1):
                        raise RefSafetyError("Cannot compute merge preview")
                    row["mergePreviewClean"] = preview.returncode == 0
                    row["mergePreview"] = preview.stdout
            rows.append(row)
        if remote_heads(root) != heads or remote_default(root) != default:
            raise RefSafetyError("Remote changed before backup; no cleanup authorized")
        bundle = output / "all-branches.bundle"
        git(
            root,
            "bundle",
            "create",
            str(bundle.resolve()),
            "--all",
            timeout_seconds=long_git_timeout_seconds,
        )
        git(
            root,
            "bundle",
            "verify",
            str(bundle.resolve()),
            timeout_seconds=long_git_timeout_seconds,
        )
        bundled = {}
        for line in git(
            root, "bundle", "list-heads", str(bundle.resolve())
        ).stdout.splitlines():
            sha, ref = line.split(" ", 1)
            bundled[ref] = sha
        for name, sha in heads.items():
            if bundled.get(f"refs/remotes/origin/{name}") != sha:
                raise RefSafetyError("Backup does not contain every frozen branch")
        backup_verification = verify_independent_backup(
            root,
            bundle,
            heads,
            long_git_timeout_seconds=long_git_timeout_seconds,
        )
        plan = {
            "schema": SCHEMA,
            "repository": REPOSITORY,
            "remoteUrl": remote_url,
            "main": heads["main"],
            "defaultBranch": default,
            "branches": rows,
            "selection": selection,
            "preserveBranches": sorted(preserved),
            "skipUnmergedPreviews": skip_unmerged_previews,
            "skipUnmergedAnalysis": skip_unmerged_analysis,
            "batchInventory": batch_inventory,
            "inventoryMode": "batched",
            "longGitTimeoutSeconds": long_git_timeout_seconds,
            "bundleSha256": sha256(bundle),
            "backupVerified": True,
            "backupVerification": backup_verification,
            "allHeadsRetainedByMain": all(row["ancestorOfMain"] for row in rows),
            "sourceChangesMade": False,
            "branchesDeleted": [],
        }
        if protection_manifest is not None:
            plan["protectionProfile"] = PROTECTION_PROFILE
            plan["protectionManifest"] = frozen_protection
            plan["allUnprotectedHeadsRetainedByMain"] = all(
                row["ancestorOfMain"] for row in rows if not row["protectionReasons"]
            )
        (output / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
        (output / "SHA256SUMS").write_text(
            f"{sha256(bundle)}  all-branches.bundle\n{sha256(output / 'plan.json')}  plan.json\n"
        )
        return plan

    finally:
        _STRICT_GIT.reset(token)


def write_receipt(output: Path, receipt: dict[str, Any]) -> None:
    temporary = output / "receipt.json.tmp"
    temporary.write_text(json.dumps(receipt, indent=2) + "\n")
    temporary.replace(output / "receipt.json")


def verify_post_push_main(
    root: Path,
    previous_main: str,
    deletions: list[tuple[str, str]],
    heads: dict[str, str],
) -> None:
    live_main = heads.get("main")
    if live_main is None:
        raise RefSafetyError("Main disappeared during deletion")
    if git(root, "cat-file", "-e", f"{live_main}^{{commit}}", check=False).returncode:
        # Fetch the observed commit, not a moving branch or a no-op push refspec.
        git(root, "fetch", "--no-tags", "origin", live_main)
    if not ancestor(root, previous_main, live_main):
        raise RefSafetyError("Main history was replaced during deletion")
    for name, sha in deletions:
        if not ancestor(root, sha, live_main):
            raise RefSafetyError(
                f"Deleted head is not retained by observed main: {name}"
            )


def restore_original_heads(
    root: Path,
    deletions: list[tuple[str, str]],
    before: dict[str, str] | None,
    receipt: dict[str, Any],
    *,
    expected_remote_url: str,
) -> dict[str, str] | None:
    """Recover absent original refs without replacing any concurrently recreated ref."""
    attempts: list[dict[str, Any]] = []
    receipt["restorationAttempts"] = attempts
    for name, sha in deletions:
        attempt: dict[str, Any] = {"branch": name, "expectedSha": sha}
        attempts.append(attempt)
        if before is not None and name in before:
            attempt["observedSha"] = before[name]
            attempt["skipped"] = (
                "original_head_present"
                if before[name] == sha
                else "concurrent_head_preserved"
            )
            continue
        try:
            validated_remote_url(root, expected_url=expected_remote_url)
            result = git(
                root,
                "push",
                "--porcelain",
                f"--force-with-lease=refs/heads/{name}:",
                "origin",
                f"{sha}:refs/heads/{name}",
                check=False,
            )
            attempt["pushExitCode"] = result.returncode
            attempt["pushOutput"] = result.stdout + result.stderr
        except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
            attempt["error"] = str(error)
    after = None
    try:
        after = remote_heads(root, require_main=False)
    except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
        receipt["restorationObservationError"] = str(error)
    receipt["originalHeadsPresent"] = [
        name for name, sha in deletions if after is not None and after.get(name) == sha
    ]
    receipt["branchesRestored"] = [
        attempt["branch"]
        for attempt in attempts
        if attempt.get("pushExitCode") == 0
        and after is not None
        and after.get(attempt["branch"]) == attempt["expectedSha"]
    ]
    receipt["branchesUnrestored"] = [
        {
            "branch": name,
            "expectedSha": sha,
            "observedSha": None if after is None else after.get(name),
            "reason": "remote_state_unavailable"
            if after is None
            else (
                "ref_absent_after_restore"
                if name not in after
                else "concurrent_head_preserved"
            ),
        }
        for name, sha in deletions
        if after is None or after.get(name) != sha
    ]
    receipt["recoveryComplete"] = not receipt["branchesUnrestored"]
    return after


def apply_retirement(
    root: Path,
    output: Path,
    expected_plan_sha256: str,
    *,
    long_git_timeout_seconds: int = DEFAULT_LONG_GIT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    token = _STRICT_GIT.set(True)
    try:
        path = output / "plan.json"
        if sha256(path) != expected_plan_sha256:
            raise RefSafetyError("Plan digest mismatch")
        attempt_path = output / "attempt.json"
        if os.path.lexists(attempt_path):
            raise RefSafetyError(
                "Plan already attempted; reconcile its journal and create a fresh plan"
            )
        plan = json.loads(path.read_text())
        profile = plan.get("protectionProfile")
        protection = plan.get("protectionManifest")
        if profile is None:
            if protection is not None:
                raise RefSafetyError(
                    "Protection manifest requires its explicit profile"
                )
        elif profile != PROTECTION_PROFILE or not isinstance(protection, dict):
            raise RefSafetyError(
                "Unknown protection profile or frozen protection manifest missing"
            )
        bundle = output / "all-branches.bundle"
        if plan.get("schema") != SCHEMA or plan.get("repository") != REPOSITORY:
            raise RefSafetyError("Wrong plan schema or repository")
        selection = validate_selection(plan.get("selection"))
        if not plan.get("backupVerified") or sha256(bundle) != plan["bundleSha256"]:
            raise RefSafetyError("Backup missing or changed")
        verification = plan.get("backupVerification", {})
        frozen_heads = {row["branch"]: row["sha"] for row in plan["branches"]}
        frozen_digest = hashlib.sha256(
            json.dumps(frozen_heads, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if not isinstance(verification, dict) or (
            verification.get("schema") != "hepta.branch-backup-restoration.v1"
            or verification.get("independent") is not True
            or verification.get("frozenHeadCount") != len(frozen_heads)
            or verification.get("frozenHeadsSha256") != frozen_digest
        ):
            raise RefSafetyError(
                "Independent backup restoration proof is absent or does not match the plan"
            )
        validated_remote_url(root, expected_url=plan["remoteUrl"])
        git(
            root,
            "bundle",
            "verify",
            str(bundle.resolve()),
            timeout_seconds=long_git_timeout_seconds,
        )
        fetch_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
        current = remote_heads(root)
        default = remote_default(root)
        protected, observed_protection = observe_protection(root, current, protection)
        protected_absences = absent_protected_heads(frozen_heads, current, protection)
        initial_changes = inventory_changes(
            frozen_heads, current, protected_absences=protected_absences
        )
        preserved = set(plan.get("preserveBranches", []))
        if not ancestor(root, plan["main"], current["main"]):
            raise RefSafetyError("Main history was replaced; abort all deletions")
        if not ancestor(root, selection["classificationBase"], plan["main"]):
            raise RefSafetyError("Classification base is not retained by frozen main")
        deletions = []
        skipped = []
        for row in plan["branches"]:
            name, sha = row["branch"], row["sha"]
            if name in ("main", default):
                skipped.append({"branch": name, "reason": "main_or_live_default"})
            elif name in protected:
                skipped.append({"branch": name, "reason": "protected_branch"})
            elif (
                name in selection["excludedBranches"]
                or name in preserved
                or "hia" in name.casefold()
            ):
                skipped.append({"branch": name, "reason": "preserved_branch"})
            elif selection["branches"].get(name) != sha:
                skipped.append({"branch": name, "reason": "outside_frozen_selection"})
            elif row["disposition"] != "eligible_merged":
                skipped.append(
                    {"branch": name, "reason": "not_approved_in_frozen_plan"}
                )
            elif current.get(name) != sha:
                skipped.append({"branch": name, "reason": "ref_changed_or_absent"})
            elif preservation_reason(
                root,
                name,
                sha,
                preserved,
                classification_base=selection["classificationBase"],
            ):
                skipped.append({"branch": name, "reason": "preserved_branch"})
            elif not ancestor(root, sha, current["main"]):
                raise RefSafetyError("Candidate no longer retained by main")
            else:
                deletions.append((name, sha))
        if any(initial_changes.values()):
            skipped.extend(
                {
                    "branch": name,
                    "reason": "inventory_changed_reclassification_required",
                }
                for name, _ in deletions
            )
            deletions = []
        preservation_baseline = dict(current)
        expected_inventory = dict(current)
        receipt: dict[str, Any] = {
            "schema": "hepta.branch-retirement-receipt.v4",
            "planSha256": expected_plan_sha256,
            "main": current["main"],
            "defaultBranch": default,
            "longGitTimeoutSeconds": long_git_timeout_seconds,
            "requestedDeletions": [name for name, _ in deletions],
            "skipped": skipped,
            "branchesDeleted": [],
            "batches": [],
            "pushAttempted": False,
            "sourceChangesMade": False,
            "singleMainRefVerified": False,
        }
        receipt["inventoryChangesBeforeApply"] = initial_changes
        receipt["retainedProtectedAbsences"] = protected_absences
        receipt["stoppedForInventoryChange"] = any(initial_changes.values())
        receipt["attemptJournal"] = attempt_path.name
        if protection is not None:
            receipt["protectedBranches"] = protected
            receipt["protectionManifest"] = observed_protection
        attempt = {
            "schema": "hepta.branch-retirement-attempt.v1",
            "planSha256": expected_plan_sha256,
            "main": current["main"],
            "defaultBranch": default,
            "selection": selection,
            "inventoryChanges": initial_changes,
            "retainedProtectedAbsences": protected_absences,
            "observedHiaHeads": {
                name: sha for name, sha in current.items() if "hia" in name.casefold()
            },
            "requestedDeletions": [
                {"branch": name, "sha": sha} for name, sha in deletions
            ],
        }
        if protection is not None:
            attempt["protectionManifest"] = observed_protection
        write_attempt_journal(output, attempt_path.name, attempt)
        after = current
        attempted: list[tuple[str, str]] = []
        previous_main = current["main"]
        write_receipt(output, receipt)
        try:
            for offset in range(0, len(deletions), DELETE_BATCH_SIZE):
                # Retain the last verified main across batches, including any safe
                # advance observed after planning or after an earlier deletion.
                after = None
                fetch_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
                current = remote_heads(root, require_main=False)
                after = current
                verify_post_push_main(root, previous_main, attempted, current)
                previous_main = current["main"]
                default = remote_default(root)
                protected, observed_protection = observe_protection(
                    root, current, observed_protection
                )
                protected_absences = absent_protected_heads(
                    expected_inventory, current, observed_protection
                )
                changes = inventory_changes(
                    expected_inventory, current, protected_absences=protected_absences
                )
                observation = {
                    "schema": "hepta.branch-retirement-batch-observation.v1",
                    "planSha256": expected_plan_sha256,
                    "batchOffset": offset,
                    "main": current["main"],
                    "defaultBranch": default,
                    "inventoryChanges": changes,
                    "retainedProtectedAbsences": protected_absences,
                    "observedHiaHeads": {
                        name: sha
                        for name, sha in current.items()
                        if "hia" in name.casefold()
                    },
                }
                if protection is not None:
                    observation["protectionManifest"] = observed_protection
                    receipt["protectedBranches"] = protected
                    receipt["protectionManifest"] = observed_protection
                write_attempt_journal(
                    output, f"attempt-batch-{offset:08d}.json", observation
                )
                if any(changes.values()):
                    receipt["stoppedForInventoryChange"] = True
                    receipt["inventoryChangesBeforeBatch"] = changes
                    break
                batch = []
                for name, sha in deletions[offset : offset + DELETE_BATCH_SIZE]:
                    if name in protected or "hia" in name.casefold():
                        skipped.append(
                            {"branch": name, "reason": "protected_before_batch"}
                        )
                    elif name == default or current.get(name) != sha:
                        skipped.append(
                            {"branch": name, "reason": "changed_before_batch"}
                        )
                    elif not ancestor(root, sha, current["main"]):
                        raise RefSafetyError("Candidate no longer retained by main")
                    else:
                        batch.append((name, sha))
                if not batch:
                    continue
                args = ["push", "--atomic", "--porcelain"]
                args += [
                    f"--force-with-lease=refs/heads/{name}:{sha}" for name, sha in batch
                ]
                args += ["origin"] + [f":refs/heads/{name}" for name, _ in batch]
                batch_receipt = {
                    "requested": [name for name, _ in batch],
                    "main": current["main"],
                    "defaultBranch": default,
                    "status": "pending",
                    "pushAttempted": False,
                    "deleted": [],
                }
                receipt["batches"].append(batch_receipt)
                write_receipt(output, receipt)
                result = None
                try:
                    validated_remote_url(root, expected_url=plan["remoteUrl"])
                    batch_receipt["pushAttempted"] = True
                    receipt["pushAttempted"] = True
                    attempted.extend(batch)
                    write_receipt(output, receipt)
                    # The push may change refs even if recording its result fails.
                    # Recovery must never reuse the inventory from before this push.
                    after = None
                    result = git(root, *args, check=False)
                    receipt["pushExitCode"] = result.returncode
                    receipt["pushOutput"] = result.stdout + result.stderr
                    batch_receipt.update(
                        {
                            "exitCode": result.returncode,
                            "pushOutput": receipt["pushOutput"],
                            "status": "sent",
                        }
                    )
                    if result.returncode:
                        receipt["error"] = (
                            "Atomic deletion rejected; stopped remaining batches without changing protections"
                        )
                except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
                    state = (
                        "outcome could not be confirmed"
                        if batch_receipt["pushAttempted"]
                        else "was not sent"
                    )
                    batch_receipt.update(
                        {
                            "status": "outcome_unknown"
                            if batch_receipt["pushAttempted"]
                            else "not_sent",
                            "error": str(error),
                        }
                    )
                    receipt["error"] = f"Deletion push {state}: {error}"
                write_receipt(output, receipt)
                after = None
                after = remote_heads(root, require_main=False)
                receipt["observedMainAfterPush"] = after.get("main")
                removed = [name for name, _ in batch if name not in after]
                batch_receipt["absentAfter"] = removed
                if result is not None and result.returncode == 0:
                    batch_receipt["deleted"] = removed
                    receipt["branchesDeleted"].extend(removed)
                verify_post_push_main(root, previous_main, attempted, after)
                previous_main = after["main"]
                if result is not None and result.returncode == 0:
                    expected_after = {
                        name: sha
                        for name, sha in expected_inventory.items()
                        if name not in dict(batch)
                    }
                    protected_absences_after = absent_protected_heads(
                        expected_after, after, observed_protection
                    )
                    changes_after = inventory_changes(
                        expected_after,
                        after,
                        protected_absences=protected_absences_after,
                    )
                    if any(changes_after.values()):
                        protected, observed_protection = observe_protection(
                            root, after, observed_protection
                        )
                        observation_after = {
                            "schema": "hepta.branch-retirement-post-push-observation.v1",
                            "planSha256": expected_plan_sha256,
                            "main": after["main"],
                            "inventoryChanges": changes_after,
                            "retainedProtectedAbsences": protected_absences_after,
                            "observedHiaHeads": {
                                name: sha
                                for name, sha in after.items()
                                if "hia" in name.casefold()
                            },
                        }
                        if protection is not None:
                            observation_after["protectionManifest"] = (
                                observed_protection
                            )
                            receipt["protectedBranches"] = protected
                            receipt["protectionManifest"] = observed_protection
                        write_attempt_journal(
                            output,
                            f"attempt-after-{offset:08d}.json",
                            observation_after,
                        )
                        receipt["stoppedForInventoryChange"] = True
                        receipt["inventoryChangesAfterPush"] = changes_after
                        raise RefSafetyError(
                            "Remote inventory changed during deletion; restore attempted original heads"
                        )
                    expected_inventory = dict(after)
                receipt["retentionVerifiedAfterPush"] = True
                batch_receipt["retentionVerifiedAfterPush"] = True
                if result is not None:
                    batch_receipt["status"] = (
                        "verified" if result.returncode == 0 else "rejected"
                    )
                write_receipt(output, receipt)
                if receipt.get("error"):
                    break
                if remote_default(root) != default:
                    receipt["error"] = (
                        "Default changed during deletion; stopped remaining batches"
                    )
                    break
        except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
            receipt["retentionVerifiedAfterPush"] = False
            receipt["mainVerificationError"] = str(error)
            receipt["error"] = (
                "Post-push main retention verification failed; original-ref recovery attempted"
            )
            receipt["branchesDeletedBeforeRecovery"] = (
                None
                if after is None
                else [name for name, _ in attempted if name not in after]
            )
            receipt["recoveryBundle"] = {
                "path": str(bundle.resolve()),
                "sha256": plan["bundleSha256"],
                "refPrefix": "refs/remotes/origin/",
            }
            try:
                write_receipt(output, receipt)
            except OSError as receipt_error:
                # Receipt storage failure must not prevent original-ref recovery.
                receipt["receiptWriteError"] = str(receipt_error)
            after = restore_original_heads(
                root,
                attempted,
                after,
                receipt,
                expected_remote_url=plan["remoteUrl"],
            )
            if receipt["branchesUnrestored"]:
                receipt["error"] += (
                    "; some original heads remain unrestored; use the verified bundle"
                )
        receipt["deletionStateKnown"] = after is not None
        receipt["branchesDeleted"] = [
            name
            for name in receipt["branchesDeleted"]
            if after is not None and name not in after
        ]
        receipt["branchesAbsentAfter"] = (
            None
            if after is None
            else [name for name, _ in attempted if name not in after]
        )
        receipt["remainingHeads"] = after
        receipt["preservedHeadsUnchanged"] = after is not None and all(
            after.get(row["branch"]) == preservation_baseline.get(row["branch"])
            for row in plan["branches"]
            if row.get("preservationReason")
            or row["branch"] in preserved
            or row["branch"] in selection["excludedBranches"]
            or "hia" in row["branch"].casefold()
        )
        if not receipt.get("error") and after is not None and list(after) == ["main"]:
            try:
                receipt["singleMainRefVerified"] = remote_default(root) == "main"
            except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
                receipt["error"] = f"Cannot verify the final default branch: {error}"
        if protection is not None:
            # Unknown or newly moved refs never prove convergence.
            protected_names = set(observed_protection["protectedHeads"]) | set(
                observed_protection["protectedBaseHeads"]
            )
            protected_names.update(
                name
                for name in protected
                if after is not None and after.get(name) == current.get(name)
            )
            receipt["remainingUnprotectedHeads"] = (
                None
                if after is None
                else {
                    name: sha
                    for name, sha in after.items()
                    if name == "main" or name not in protected_names
                }
            )
            receipt["singleRustMainRefVerified"] = (
                not receipt.get("error")
                and not receipt["stoppedForInventoryChange"]
                and receipt["remainingUnprotectedHeads"] is not None
                and list(receipt["remainingUnprotectedHeads"]) == ["main"]
                and remote_default(root) == "main"
            )
        try:
            write_receipt(output, receipt)
        except OSError as receipt_error:
            error = receipt.get("error", "Retirement receipt could not be persisted")
            raise RefSafetyError(
                f"{error}; final receipt write failed: {receipt_error}"
            ) from receipt_error
        if receipt.get("error"):
            raise RefSafetyError(receipt["error"])
        return receipt

    finally:
        _STRICT_GIT.reset(token)


def positive_timeout_seconds(value: str) -> int:
    seconds = int(value)
    if seconds <= 0:
        raise argparse.ArgumentTypeError("Timeout must be a positive number of seconds")
    return seconds


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "apply"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-plan-sha256")
    parser.add_argument("--selection", type=Path)
    parser.add_argument(
        "--protected-manifest",
        type=Path,
        nargs="?",
        const=DEFAULT_PROTECTION,
        help="Additional ancestry policy for planning; requires --selection and is digest-bound at apply",
    )
    parser.add_argument(
        "--long-git-timeout-seconds",
        type=positive_timeout_seconds,
        default=DEFAULT_LONG_GIT_TIMEOUT_SECONDS,
        help=(
            "Per-command timeout for full fetch, bundle creation/verification, independent "
            "restore, strict fsck and object enumeration (default: %(default)s seconds); "
            "expiry still aborts the operation"
        ),
    )
    parser.add_argument(
        "--preserve-branch",
        action="append",
        default=[],
        help="Additional exact branch to preserve; historical exclusions always take priority",
    )
    parser.add_argument(
        "--skip-unmerged-previews",
        action="store_true",
        help="When planning, skip unmerged path diffs and merge-tree previews; retain all safety checks",
    )
    parser.add_argument(
        "--skip-unmerged-analysis",
        action="store_true",
        help=(
            "When planning, skip unmerged merge-base discovery and source previews; "
            "retain ancestry, preservation, frozen-ref and full backup checks"
        ),
    )
    parser.add_argument(
        "--batch-inventory",
        action="store_true",
        help=(
            "Compatibility option for planning; frozen refs and complete main ancestry "
            "are always read in batches, with all preservation, remote and backup checks"
        ),
    )
    args = parser.parse_args()
    if args.action != "plan" and args.protected_manifest is not None:
        raise RefSafetyError("--protected-manifest is only valid when planning")
    if args.action != "plan" and args.skip_unmerged_previews:
        raise RefSafetyError("--skip-unmerged-previews is only valid when planning")
    if args.action != "plan" and args.skip_unmerged_analysis:
        raise RefSafetyError("--skip-unmerged-analysis is only valid when planning")
    if args.action != "plan" and args.batch_inventory:
        raise RefSafetyError("--batch-inventory is only valid when planning")
    validated_remote_url(args.root)
    if args.action == "plan":
        if args.selection is None:
            raise RefSafetyError(
                "--selection is required before planning any retirement"
            )
        result = plan_retirement(
            args.root,
            args.output,
            json.loads(args.selection.read_text()),
            preserve_branches=tuple(args.preserve_branch),
            skip_unmerged_previews=args.skip_unmerged_previews,
            skip_unmerged_analysis=args.skip_unmerged_analysis,
            batch_inventory=args.batch_inventory,
            protection_manifest=(
                None
                if args.protected_manifest is None
                else json.loads(args.protected_manifest.read_text())
            ),
            long_git_timeout_seconds=args.long_git_timeout_seconds,
        )
        print(json.dumps({"branches": len(result["branches"]), "main": result["main"]}))
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
                stream.write(f"plan_sha256={sha256(args.output / 'plan.json')}\n")
    else:
        if not args.expected_plan_sha256:
            raise RefSafetyError("An independently retained plan digest is required")
        if args.preserve_branch:
            raise RefSafetyError(
                "Additional preservation rules must be frozen when creating the plan"
            )
        result = apply_retirement(
            args.root,
            args.output,
            args.expected_plan_sha256,
            long_git_timeout_seconds=args.long_git_timeout_seconds,
        )
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RefSafetyError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Consolidation stopped: {error}", file=sys.stderr)
        raise SystemExit(1)
