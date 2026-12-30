#!/usr/bin/env python3
"""Inventory and safely retire merged refs; never merge unreviewed source."""
from __future__ import annotations

import argparse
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
SCHEMA = "hepta.branch-retirement.v2"
SELECTION_SCHEMA = "hepta.branch-retirement-selection.v1"
MAX_BRANCHES = 100_000
DELETE_BATCH_SIZE = 100
DEFAULT_GIT_TIMEOUT_SECONDS = 300
MAX_LONG_GIT_TIMEOUT_SECONDS = 7_200
SHA = re.compile(r"[0-9a-f]{40}\Z")
HIA_PATH = re.compile(r"(?:^|[/_.-])hia(?:$|[/_.-])", re.IGNORECASE)


class RefSafetyError(RuntimeError):
    """The requested ref operation cannot be proved safe."""


def validate_read_timeout(value: Any) -> int:
    if type(value) is not int or not 1 <= value <= MAX_LONG_GIT_TIMEOUT_SECONDS:
        raise RefSafetyError("Read-only Git timeout must be an integer from 1 to 7200 seconds")
    return value


def git(
    root: Path, *args: str, check: bool = True, input_text: str | None = None,
    env: dict[str, str] | None = None,
    timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> subprocess.CompletedProcess[str]:
    validate_read_timeout(timeout_seconds)
    if args[:1] == ("push",) and timeout_seconds != DEFAULT_GIT_TIMEOUT_SECONDS:
        raise RefSafetyError("Every push must retain its 300-second timeout")
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True,
        encoding="utf-8", errors="surrogateescape", timeout=timeout_seconds,
        input=input_text, env=env,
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
    push_urls = git(root, "remote", "get-url", "--push", "--all", "origin").stdout.splitlines()
    allowed = {REMOTE_URL}
    if REMOTE_URL.startswith("https://github.com/"):
        allowed.add(REMOTE_URL.removesuffix(".git"))
    if len(fetch_urls) != 1 or len(push_urls) != 1 or any(
        url not in allowed for url in fetch_urls + push_urls
    ):
        raise RefSafetyError("Origin requires one read URL and one push URL for the selected repository")
    if expected_url is not None and fetch_urls[0] != expected_url:
        raise RefSafetyError("Remote changed after planning")
    return fetch_urls[0]


def ancestor(
    root: Path, older: str, newer: str, *,
    long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> bool:
    result = git(root, "merge-base", "--is-ancestor", older, newer, check=False,
                 timeout_seconds=long_git_timeout_seconds)
    if result.returncode not in (0, 1):
        raise RefSafetyError("Cannot determine commit ancestry")
    return result.returncode == 0


def remote_heads(
    root: Path, *, require_main: bool = True,
    long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in git(root, "ls-remote", "--heads", "origin",
                    timeout_seconds=long_git_timeout_seconds).stdout.splitlines():
        sha, ref = line.split("\t", 1)
        if not ref.startswith("refs/heads/") or not SHA.fullmatch(sha):
            raise RefSafetyError("Unexpected remote ref encoding")
        result[ref.removeprefix("refs/heads/")] = sha
    if (require_main and "main" not in result) or len(result) > MAX_BRANCHES:
        raise RefSafetyError("Missing main or excessive branch count")
    return result


def remote_default(
    root: Path, *, long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> str:
    for line in git(root, "ls-remote", "--symref", "origin", "HEAD",
                    timeout_seconds=long_git_timeout_seconds).stdout.splitlines():
        if line.startswith("ref: refs/heads/") and line.endswith("\tHEAD"):
            return line.removeprefix("ref: refs/heads/").removesuffix("\tHEAD")
    raise RefSafetyError("Cannot identify the live remote default branch")


def fetch_heads(
    root: Path, *, long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> None:
    git(root, "fetch", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*",
        timeout_seconds=long_git_timeout_seconds)



def verify_independent_backup(
    root: Path, bundle: Path, heads: dict[str, str], *,
    long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Prove frozen refs and their complete object graph restore without the source."""
    validate_read_timeout(long_git_timeout_seconds)
    roots = "\n".join(sorted(set(heads.values()))) + "\n"
    source_env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    source_objects = set(git(
        root, "rev-list", "--objects", "--no-object-names", "--stdin",
        input_text=roots, env=source_env,
        timeout_seconds=long_git_timeout_seconds,
    ).stdout.splitlines())
    isolated_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    isolated_env.update({
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
        "GIT_ALLOW_PROTOCOL": "file", "GIT_TERMINAL_PROMPT": "0",
    })
    with tempfile.TemporaryDirectory(prefix="independent-restore-", dir=bundle.parent) as temporary:
        restored = Path(temporary)
        git(restored, "init", "--bare", "--template=", env=isolated_env)
        git(
            restored, "-c", "fetch.fsckObjects=true", "fetch", "--no-tags",
            "--no-write-fetch-head", str(bundle.resolve()), "+refs/*:refs/*", env=isolated_env,
            timeout_seconds=long_git_timeout_seconds,
        )
        if any((restored / "objects" / "info" / name).exists()
               for name in ("alternates", "http-alternates")):
            raise RefSafetyError("Independent backup restore contains object alternates")
        if list((restored / "objects" / "pack").glob("*.promisor")) or (
            git(restored, "rev-parse", "--is-shallow-repository", env=isolated_env).stdout.strip() != "false"
        ):
            raise RefSafetyError("Independent backup restore is partial or shallow")
        restored_refs = dict(
            line.split(" ", 1) for line in git(
                restored, "for-each-ref", "--format=%(refname) %(objectname)", env=isolated_env,
                timeout_seconds=long_git_timeout_seconds,
            ).stdout.splitlines()
        )
        if any(restored_refs.get(f"refs/remotes/origin/{name}") != sha for name, sha in heads.items()):
            raise RefSafetyError("Independent backup restore does not match every frozen head")
        git(restored, "update-ref", "--no-deref", "HEAD", heads["main"], env=isolated_env)
        git(
            restored, "fsck", "--full", "--strict", "--no-reflogs", env=isolated_env,
            timeout_seconds=long_git_timeout_seconds,
        )
        restored_objects = set(git(
            restored, "rev-list", "--objects", "--no-object-names", "--stdin",
            input_text=roots, env=isolated_env,
            timeout_seconds=long_git_timeout_seconds,
        ).stdout.splitlines())
        if restored_objects != source_objects:
            raise RefSafetyError("Independent backup restore has a different reachable object graph")
    return {
        "schema": "hepta.branch-backup-restoration.v1", "independent": True,
        "frozenHeadCount": len(heads),
        "frozenHeadsSha256": hashlib.sha256(
            json.dumps(heads, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "reachableObjectCount": len(source_objects),
        "reachableObjectsSha256": hashlib.sha256(
            ("\n".join(sorted(source_objects)) + "\n").encode("ascii")
        ).hexdigest(),
    }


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
        if not isinstance(refs, dict) or len(refs) > MAX_BRANCHES:
            raise RefSafetyError("Selection must contain bounded exact ref maps")
        if any(not isinstance(name, str) or not isinstance(sha, str)
               or not SHA.fullmatch(sha) for name, sha in refs.items()):
            raise RefSafetyError("Selection contains an invalid branch or SHA")
    if set(selection["branches"]) & set(selection["excludedBranches"]):
        raise RefSafetyError("Selected and excluded branches overlap")
    if "main" in selection["branches"]:
        raise RefSafetyError("Main cannot be selected for retirement")
    return selection


def hia_protection(
    root: Path, name: str, sha: str, baseline: str, *,
    long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> bool:
    if "hia" in name.casefold():
        return True
    # Keep the premerge base: comparing against current main after integration
    # would erase the evidence. History also catches added-then-deleted files.
    # Disable rename detection so moves out of HIA retain their source paths.
    paths = git(root, "log", "--format=", "--name-only", "--no-renames", "-z",
                "--full-history", "--root", "--diff-merges=first-parent", sha,
                "--not", baseline, "--", timeout_seconds=long_git_timeout_seconds).stdout
    return any(HIA_PATH.search(path) for path in paths.split("\0") if path)


def write_receipt(output: Path, receipt: dict[str, Any]) -> None:
    temporary = output / "receipt.json.tmp"
    temporary.write_text(json.dumps(receipt, indent=2) + "\n")
    temporary.replace(output / "receipt.json")


def verify_post_push_main(
    root: Path, previous_main: str, deletions: list[tuple[str, str]], heads: dict[str, str], *,
    long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> None:
    live_main = heads.get("main")
    if live_main is None:
        raise RefSafetyError("Main disappeared during deletion")
    if git(root, "cat-file", "-e", f"{live_main}^{{commit}}", check=False).returncode:
        # Fetch the observed commit, not a moving branch or a no-op push refspec.
        git(root, "fetch", "--no-tags", "origin", live_main,
            timeout_seconds=long_git_timeout_seconds)
    if not ancestor(root, previous_main, live_main,
                    long_git_timeout_seconds=long_git_timeout_seconds):
        raise RefSafetyError("Main history was replaced during deletion")
    for name, sha in deletions:
        if not ancestor(root, sha, live_main,
                        long_git_timeout_seconds=long_git_timeout_seconds):
            raise RefSafetyError(f"Deleted head is not retained by observed main: {name}")


def restore_original_heads(
    root: Path, deletions: list[tuple[str, str]], before: dict[str, str] | None,
    receipt: dict[str, Any], *, expected_remote_url: str,
    long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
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
                "original_head_present" if before[name] == sha else "concurrent_head_preserved"
            )
            continue
        try:
            validated_remote_url(root, expected_url=expected_remote_url)
            result = git(
                root, "push", "--porcelain", f"--force-with-lease=refs/heads/{name}:",
                "origin", f"{sha}:refs/heads/{name}", check=False,
                timeout_seconds=DEFAULT_GIT_TIMEOUT_SECONDS,
            )
            attempt["pushExitCode"] = result.returncode
            attempt["pushOutput"] = result.stdout + result.stderr
        except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
            attempt["error"] = str(error)
    after = None
    try:
        validated_remote_url(root, expected_url=expected_remote_url)
        after = remote_heads(root, require_main=False,
                             long_git_timeout_seconds=long_git_timeout_seconds)
    except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
        receipt["restorationObservationError"] = str(error)
    receipt["originalHeadsPresent"] = [
        name for name, sha in deletions if after is not None and after.get(name) == sha
    ]
    receipt["branchesRestored"] = [
        attempt["branch"] for attempt in attempts
        if attempt.get("pushExitCode") == 0
        and after is not None and after.get(attempt["branch"]) == attempt["expectedSha"]
    ]
    receipt["branchesUnrestored"] = [
        {
            "branch": name, "expectedSha": sha,
            "observedSha": None if after is None else after.get(name),
            "reason": "remote_state_unavailable" if after is None else (
                "ref_absent_after_restore" if name not in after else "concurrent_head_preserved"
            ),
        }
        for name, sha in deletions if after is None or after.get(name) != sha
    ]
    receipt["recoveryComplete"] = not receipt["branchesUnrestored"]
    return after


def plan_retirement(
    root: Path, output: Path, selection: Any = None, *, batch_inventory: bool = False,
    skip_unmerged_previews: bool = False,
    long_git_timeout_seconds: int = DEFAULT_GIT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    validate_read_timeout(long_git_timeout_seconds)
    if type(batch_inventory) is not bool:
        raise RefSafetyError("Batch inventory must be an explicit boolean")
    if type(skip_unmerged_previews) is not bool:
        raise RefSafetyError("Skipping informational previews must be an explicit boolean")
    selection = validate_selection(selection)
    remote_url = validated_remote_url(root)
    if git(root, "rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        raise RefSafetyError("Full backup requires complete history; shallow repositories are refused")
    output.mkdir(parents=True, exist_ok=False)
    fetch_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
    heads = remote_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
    default = remote_default(root, long_git_timeout_seconds=long_git_timeout_seconds)
    if any(heads.get(name) != sha for name, sha in selection["branches"].items()):
        raise RefSafetyError("Selected branch changed or is absent; reclassify it")
    batch_trees: dict[str, str] = {}
    main_ancestors: set[str] = set()
    if batch_inventory:
        tracking = {}
        for line in git(
            root, "for-each-ref",
            "--format=%(refname)%00%(objectname)%00%(objecttype)%00%(tree)",
            "refs/remotes/origin/", timeout_seconds=long_git_timeout_seconds,
        ).stdout.splitlines():
            fields = line.split("\0")
            if len(fields) != 4 or fields[0] in tracking:
                raise RefSafetyError("Unexpected tracking-ref inventory encoding")
            ref, oid, kind, tree = fields
            tracking[ref] = (oid, kind, tree)
        for name, sha in heads.items():
            entry = tracking.get(f"refs/remotes/origin/{name}")
            if entry is None or entry[0] != sha:
                raise RefSafetyError("Remote changed during inventory; create a new plan")
            if entry[1] != "commit" or not SHA.fullmatch(entry[2]):
                raise RefSafetyError("Remote heads must identify a commit and tree")
            batch_trees[name] = entry[2]
        main_ancestors = set(git(
            root, "rev-list", heads["main"], timeout_seconds=long_git_timeout_seconds,
        ).stdout.splitlines())
        if heads["main"] not in main_ancestors or any(not SHA.fullmatch(oid) for oid in main_ancestors):
            raise RefSafetyError("Cannot verify complete main ancestry")
    base_retained = selection["classificationBase"] in main_ancestors if batch_inventory else ancestor(
        root, selection["classificationBase"], heads["main"],
        long_git_timeout_seconds=long_git_timeout_seconds,
    )
    if not base_retained:
        raise RefSafetyError("Classification base is not retained by main")
    rows = []
    for name, sha in sorted(heads.items()):
        if batch_inventory:
            tree = batch_trees[name]
            included = sha in main_ancestors
        else:
            local_ref = f"refs/remotes/origin/{name}"
            if git(root, "rev-parse", local_ref,
                   timeout_seconds=long_git_timeout_seconds).stdout.strip() != sha:
                raise RefSafetyError("Remote changed during inventory; create a new plan")
            git(root, "cat-file", "-e", f"{sha}^{{commit}}",
                timeout_seconds=long_git_timeout_seconds)
            included = ancestor(root, sha, heads["main"],
                                 long_git_timeout_seconds=long_git_timeout_seconds)
            tree = git(root, "rev-parse", f"{sha}^{{tree}}",
                       timeout_seconds=long_git_timeout_seconds).stdout.strip()
        selected = selection["branches"].get(name) == sha
        protected = "hia" in name.casefold() or (selected and hia_protection(
            root, name, sha, selection["classificationBase"],
            long_git_timeout_seconds=long_git_timeout_seconds,
        ))
        row: dict[str, Any] = {
            "branch": name, "sha": sha,
            "tree": tree,
            "ancestorOfMain": included,
            "disposition": "keep_main" if name == "main" else (
                "keep_default" if name == default else (
                    "keep_hia" if protected else (
                        "keep_excluded" if name in selection["excludedBranches"] else (
                            "keep_unselected" if not selected else (
                                "eligible_merged" if included else "keep_unmerged"
                            )
                        )
                    )
                )
            ),
        }
        if row["disposition"] == "keep_unmerged":
            bases = git(root, "merge-base", "--all", heads["main"], sha, check=False,
                        timeout_seconds=long_git_timeout_seconds)
            if bases.returncode not in (0, 1):
                raise RefSafetyError("Cannot compute merge bases")
            row["mergeBases"] = bases.stdout.splitlines()
            if skip_unmerged_previews:
                row["unmergedPreviewStatus"] = "skipped_by_request"
            elif len(row["mergeBases"]) == 1:
                row["changedPaths"] = git(
                    root, "diff", "--name-only", "-z", row["mergeBases"][0], sha,
                    timeout_seconds=long_git_timeout_seconds,
                ).stdout.rstrip("\0").split("\0")
                preview = git(root, "merge-tree", "--write-tree", heads["main"], sha, check=False,
                              timeout_seconds=long_git_timeout_seconds)
                if preview.returncode not in (0, 1):
                    raise RefSafetyError("Cannot compute merge preview")
                row["mergePreviewClean"] = preview.returncode == 0
                row["mergePreview"] = preview.stdout
        rows.append(row)
    validated_remote_url(root, expected_url=remote_url)
    if (remote_heads(root, long_git_timeout_seconds=long_git_timeout_seconds) != heads
            or remote_default(root, long_git_timeout_seconds=long_git_timeout_seconds) != default):
        raise RefSafetyError("Remote changed before backup; no cleanup authorized")
    bundle = output / "all-branches.bundle"
    git(root, "bundle", "create", str(bundle.resolve()), "--all",
        timeout_seconds=long_git_timeout_seconds)
    git(root, "bundle", "verify", str(bundle.resolve()),
        timeout_seconds=long_git_timeout_seconds)
    bundled = {}
    for line in git(root, "bundle", "list-heads", str(bundle.resolve()),
                    timeout_seconds=long_git_timeout_seconds).stdout.splitlines():
        sha, ref = line.split(" ", 1)
        bundled[ref] = sha
    for name, sha in heads.items():
        if bundled.get(f"refs/remotes/origin/{name}") != sha:
            raise RefSafetyError("Backup does not contain every frozen branch")
    backup_verification = verify_independent_backup(
        root, bundle, heads, long_git_timeout_seconds=long_git_timeout_seconds,
    )
    validated_remote_url(root, expected_url=remote_url)
    plan = {
        "schema": SCHEMA, "repository": REPOSITORY,
        "remoteUrl": remote_url,
        "main": heads["main"], "defaultBranch": default, "branches": rows,
        "selection": selection, "batchInventory": batch_inventory,
        "skipUnmergedPreviews": skip_unmerged_previews,
        "longGitTimeoutSeconds": long_git_timeout_seconds,
        "bundleSha256": sha256(bundle), "backupVerified": True,
        "backupVerification": backup_verification,
        "allHeadsRetainedByMain": all(row["ancestorOfMain"] for row in rows),
        "sourceChangesMade": False, "branchesDeleted": [],
    }
    (output / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    (output / "SHA256SUMS").write_text(
        f"{sha256(bundle)}  all-branches.bundle\n{sha256(output / 'plan.json')}  plan.json\n"
    )
    return plan


def apply_retirement(
    root: Path, output: Path, expected_plan_sha256: str, *,
    long_git_timeout_seconds: int | None = None,
) -> dict[str, Any]:
    path = output / "plan.json"
    if sha256(path) != expected_plan_sha256:
        raise RefSafetyError("Plan digest mismatch")
    plan = json.loads(path.read_text())
    bundle = output / "all-branches.bundle"
    if plan.get("schema") != SCHEMA or plan.get("repository") != REPOSITORY:
        raise RefSafetyError("Wrong plan schema or repository")
    planned_timeout = validate_read_timeout(
        plan.get("longGitTimeoutSeconds", DEFAULT_GIT_TIMEOUT_SECONDS),
    )
    if long_git_timeout_seconds is not None and (
        validate_read_timeout(long_git_timeout_seconds) != planned_timeout
    ):
        raise RefSafetyError("Read-only Git timeout differs from the frozen plan")
    long_git_timeout_seconds = planned_timeout
    if type(plan.get("batchInventory", False)) is not bool:
        raise RefSafetyError("Invalid batch-inventory setting in the frozen plan")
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
        or type(verification.get("reachableObjectCount")) is not int
        or verification["reachableObjectCount"] <= 0
        or not isinstance(verification.get("reachableObjectsSha256"), str)
        or re.fullmatch(r"[0-9a-f]{64}", verification["reachableObjectsSha256"]) is None
    ):
        raise RefSafetyError("Independent backup restoration proof is absent or does not match the plan")
    validated_remote_url(root, expected_url=plan["remoteUrl"])
    git(root, "bundle", "verify", str(bundle.resolve()),
        timeout_seconds=long_git_timeout_seconds)
    fetch_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
    current = remote_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
    default = remote_default(root, long_git_timeout_seconds=long_git_timeout_seconds)
    if not ancestor(root, plan["main"], current["main"],
                    long_git_timeout_seconds=long_git_timeout_seconds):
        raise RefSafetyError("Main history was replaced; abort all deletions")
    if not ancestor(root, selection["classificationBase"], plan["main"],
                    long_git_timeout_seconds=long_git_timeout_seconds):
        raise RefSafetyError("Classification base is not retained by frozen main")
    deletions = []
    skipped = []
    for row in plan["branches"]:
        name, sha = row["branch"], row["sha"]
        if name in ("main", default):
            skipped.append({"branch": name, "reason": "main_or_live_default"})
        elif name in selection["excludedBranches"] or "hia" in name.casefold():
            skipped.append({"branch": name, "reason": "excluded_or_hia"})
        elif selection["branches"].get(name) != sha:
            skipped.append({"branch": name, "reason": "outside_frozen_selection"})
        elif row["disposition"] != "eligible_merged":
            skipped.append({"branch": name, "reason": "not_approved_in_frozen_plan"})
        elif current.get(name) != sha:
            skipped.append({"branch": name, "reason": "ref_changed_or_absent"})
        elif hia_protection(root, name, sha, selection["classificationBase"],
                            long_git_timeout_seconds=long_git_timeout_seconds):
            skipped.append({"branch": name, "reason": "hia_history"})
        elif not ancestor(root, sha, current["main"],
                          long_git_timeout_seconds=long_git_timeout_seconds):
            raise RefSafetyError("Candidate no longer retained by main")
        else:
            deletions.append((name, sha))
    receipt: dict[str, Any] = {
        "schema": "hepta.branch-retirement-receipt.v2", "planSha256": expected_plan_sha256,
        "longGitTimeoutSeconds": long_git_timeout_seconds,
        "pushTimeoutSeconds": DEFAULT_GIT_TIMEOUT_SECONDS,
        "main": current["main"], "defaultBranch": default,
        "requestedDeletions": [name for name, _ in deletions], "skipped": skipped,
        "branchesDeleted": [], "batches": [], "sourceChangesMade": False,
        "singleMainRefVerified": False,
    }
    after = current
    attempted: list[tuple[str, str]] = []
    previous_main = current["main"]
    write_receipt(output, receipt)
    try:
        for offset in range(0, len(deletions), DELETE_BATCH_SIZE):
            # Retain the last verified main across batches, including any safe
            # advance observed after planning or after an earlier deletion.
            after = None
            validated_remote_url(root, expected_url=plan["remoteUrl"])
            fetch_heads(root, long_git_timeout_seconds=long_git_timeout_seconds)
            current = remote_heads(root, require_main=False,
                                   long_git_timeout_seconds=long_git_timeout_seconds)
            after = current
            verify_post_push_main(root, previous_main, attempted, current,
                                  long_git_timeout_seconds=long_git_timeout_seconds)
            previous_main = current["main"]
            default = remote_default(root, long_git_timeout_seconds=long_git_timeout_seconds)
            batch = []
            for name, sha in deletions[offset:offset + DELETE_BATCH_SIZE]:
                if name == default or current.get(name) != sha:
                    skipped.append({"branch": name, "reason": "changed_before_batch"})
                elif not ancestor(root, sha, current["main"],
                                  long_git_timeout_seconds=long_git_timeout_seconds):
                    raise RefSafetyError("Candidate no longer retained by main")
                else:
                    batch.append((name, sha))
            if not batch:
                continue
            args = ["push", "--atomic", "--porcelain"]
            args += [f"--force-with-lease=refs/heads/{name}:{sha}" for name, sha in batch]
            args += ["origin"] + [f":refs/heads/{name}" for name, _ in batch]
            batch_receipt = {"requested": [name for name, _ in batch],
                             "main": current["main"], "defaultBranch": default,
                             "status": "pending", "deleted": [], "pushAttempted": False}
            receipt["batches"].append(batch_receipt)
            attempted.extend(batch)
            write_receipt(output, receipt)
            # A sent push can change refs even if its result cannot be recorded.
            # Recovery must not reuse the inventory observed before this push.
            after = None
            result = None
            try:
                validated_remote_url(root, expected_url=plan["remoteUrl"])
                batch_receipt["pushAttempted"] = True
                result = git(root, *args, check=False,
                             timeout_seconds=DEFAULT_GIT_TIMEOUT_SECONDS)
                receipt["pushExitCode"] = result.returncode
                receipt["pushOutput"] = result.stdout + result.stderr
                batch_receipt.update({"exitCode": result.returncode,
                                      "pushOutput": receipt["pushOutput"], "status": "sent"})
                if result.returncode:
                    receipt["error"] = "Atomic batch rejected; stopped remaining batches"
            except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
                sent = batch_receipt["pushAttempted"]
                batch_receipt.update({"status": "outcome_unknown" if sent else "not_sent",
                                      "error": str(error)})
                receipt["error"] = (
                    f"Deletion push outcome could not be confirmed: {error}" if sent else
                    f"Deletion push was not sent: {error}"
                )
            write_receipt(output, receipt)
            validated_remote_url(root, expected_url=plan["remoteUrl"])
            after = remote_heads(root, require_main=False,
                             long_git_timeout_seconds=long_git_timeout_seconds)
            receipt["observedMainAfterPush"] = after.get("main")
            removed = [name for name, _ in batch if name not in after]
            batch_receipt["absentAfter"] = removed
            if result is not None and result.returncode == 0:
                batch_receipt["deleted"] = removed
                receipt["branchesDeleted"].extend(removed)
            verify_post_push_main(root, previous_main, attempted, after,
                                  long_git_timeout_seconds=long_git_timeout_seconds)
            previous_main = after["main"]
            receipt["retentionVerifiedAfterPush"] = True
            batch_receipt["retentionVerifiedAfterPush"] = True
            batch_receipt["status"] = "verified" if result is not None else (
                "outcome_unknown" if batch_receipt["pushAttempted"] else "not_sent"
            )
            write_receipt(output, receipt)
            if receipt.get("error"):
                break
            if remote_default(root, long_git_timeout_seconds=long_git_timeout_seconds) != default:
                receipt["error"] = "Default changed during deletion; stopped remaining batches"
                break
    except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
        receipt["retentionVerifiedAfterPush"] = False
        receipt["mainVerificationError"] = str(error)
        receipt["error"] = "Post-push main retention verification failed; original-ref recovery attempted"
        receipt["branchesDeletedBeforeRecovery"] = (
            None if after is None else [name for name, _ in attempted if name not in after]
        )
        receipt["recoveryBundle"] = {
            "path": str(bundle.resolve()), "sha256": plan["bundleSha256"],
            "refPrefix": "refs/remotes/origin/",
        }
        try:
            write_receipt(output, receipt)
        except OSError as receipt_error:
            # Receipt storage failure must not prevent original-ref recovery.
            receipt["receiptWriteError"] = str(receipt_error)
        after = restore_original_heads(
            root, attempted, after, receipt, expected_remote_url=plan["remoteUrl"],
            long_git_timeout_seconds=long_git_timeout_seconds,
        )
        if receipt["branchesUnrestored"]:
            receipt["error"] += "; some original heads remain unrestored; use the verified bundle"
    receipt["deletionStateKnown"] = after is not None
    receipt["branchesDeleted"] = [
        name for name in receipt["branchesDeleted"] if after is not None and name not in after
    ]
    receipt["branchesAbsentAfter"] = (
        None if after is None else [name for name, _ in attempted if name not in after]
    )
    receipt["remainingHeads"] = after
    if not receipt.get("error") and after is not None and list(after) == ["main"]:
        try:
            receipt["singleMainRefVerified"] = remote_default(
                root, long_git_timeout_seconds=long_git_timeout_seconds,
            ) == "main"
        except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
            receipt["error"] = f"Cannot verify the final default branch: {error}"
    try:
        write_receipt(output, receipt)
    except OSError as receipt_error:
        error = receipt.get("error", "Retirement receipt could not be persisted")
        raise RefSafetyError(f"{error}; final receipt write failed: {receipt_error}") from receipt_error
    if receipt.get("error"):
        raise RefSafetyError(receipt["error"])
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "apply"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-plan-sha256")
    parser.add_argument("--selection", type=Path)
    parser.add_argument("--batch-inventory", action="store_true",
                        help="plan only: batch ref/tree and full main-ancestry inventory")
    parser.add_argument("--skip-unmerged-previews", action="store_true",
                        help="plan only: omit informational changed paths and merge previews")
    parser.add_argument("--long-git-timeout-seconds", type=int,
                        help="read-only Git budget, 1..7200 seconds; plan default 300; "
                             "apply uses the frozen plan and any explicit value must match")
    args = parser.parse_args()
    if args.batch_inventory and args.action != "plan":
        raise RefSafetyError("--batch-inventory is only valid for planning")
    if args.skip_unmerged_previews and args.action != "plan":
        raise RefSafetyError("--skip-unmerged-previews is only valid when planning")
    if args.long_git_timeout_seconds is not None:
        validate_read_timeout(args.long_git_timeout_seconds)
    validated_remote_url(args.root)
    if args.action == "plan":
        if args.selection is None:
            raise RefSafetyError("--selection is required before planning any retirement")
        result = plan_retirement(
            args.root, args.output, json.loads(args.selection.read_text()),
            batch_inventory=args.batch_inventory,
            skip_unmerged_previews=args.skip_unmerged_previews,
            long_git_timeout_seconds=(DEFAULT_GIT_TIMEOUT_SECONDS
                                      if args.long_git_timeout_seconds is None
                                      else args.long_git_timeout_seconds),
        )
        print(json.dumps({"branches": len(result["branches"]), "main": result["main"]}))
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
                stream.write(f"plan_sha256={sha256(args.output / 'plan.json')}\n")
    else:
        if not args.expected_plan_sha256:
            raise RefSafetyError("An independently retained plan digest is required")
        result = apply_retirement(
            args.root, args.output, args.expected_plan_sha256,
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
