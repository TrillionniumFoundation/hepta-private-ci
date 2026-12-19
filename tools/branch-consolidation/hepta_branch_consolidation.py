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
from typing import Any

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REMOTE_URL = f"https://github.com/{REPOSITORY}.git"
SCHEMA = "hepta.branch-retirement.v2"
SELECTION_SCHEMA = "hepta.branch-retirement-selection.v1"
MAX_BRANCHES = 100_000
DELETE_BATCH_SIZE = 100
SHA = re.compile(r"[0-9a-f]{40}\Z")
HIA_PATH = re.compile(r"(?:^|[/_.-])hia(?:$|[/_.-])", re.IGNORECASE)


class RefSafetyError(RuntimeError):
    """The requested ref operation cannot be proved safe."""


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True,
        encoding="utf-8", errors="surrogateescape", timeout=300,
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
        result[ref.removeprefix("refs/heads/")] = sha
    if (require_main and "main" not in result) or len(result) > MAX_BRANCHES:
        raise RefSafetyError("Missing main or excessive branch count")
    return result


def remote_default(root: Path) -> str:
    for line in git(root, "ls-remote", "--symref", "origin", "HEAD").stdout.splitlines():
        if line.startswith("ref: refs/heads/") and line.endswith("\tHEAD"):
            return line.removeprefix("ref: refs/heads/").removesuffix("\tHEAD")
    raise RefSafetyError("Cannot identify the live remote default branch")


def fetch_heads(root: Path) -> None:
    git(root, "fetch", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*")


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


def hia_protection(root: Path, name: str, sha: str, baseline: str) -> bool:
    if "hia" in name.casefold():
        return True
    # Keep the premerge base: comparing against current main after integration
    # would erase the evidence. History also catches added-then-deleted files.
    # Disable rename detection so moves out of HIA retain their source paths.
    paths = git(root, "log", "--format=", "--name-only", "--no-renames", "-z",
                "--full-history", "--root", "--diff-merges=first-parent", sha,
                "--not", baseline, "--").stdout
    return any(HIA_PATH.search(path) for path in paths.split("\0") if path)


def write_receipt(output: Path, receipt: dict[str, Any]) -> None:
    temporary = output / "receipt.json.tmp"
    temporary.write_text(json.dumps(receipt, indent=2) + "\n")
    temporary.replace(output / "receipt.json")


def verify_post_push_main(
    root: Path, previous_main: str, deletions: list[tuple[str, str]], heads: dict[str, str],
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
            raise RefSafetyError(f"Deleted head is not retained by observed main: {name}")


def restore_original_heads(
    root: Path, deletions: list[tuple[str, str]], before: dict[str, str] | None,
    receipt: dict[str, Any],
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
            result = git(
                root, "push", "--porcelain", f"--force-with-lease=refs/heads/{name}:",
                "origin", f"{sha}:refs/heads/{name}", check=False,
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


def plan_retirement(root: Path, output: Path, selection: Any = None) -> dict[str, Any]:
    selection = validate_selection(selection)
    output.mkdir(parents=True, exist_ok=False)
    fetch_heads(root)
    heads = remote_heads(root)
    default = remote_default(root)
    if not ancestor(root, selection["classificationBase"], heads["main"]):
        raise RefSafetyError("Classification base is not retained by main")
    if any(heads.get(name) != sha for name, sha in selection["branches"].items()):
        raise RefSafetyError("Selected branch changed or is absent; reclassify it")
    rows = []
    for name, sha in sorted(heads.items()):
        local_ref = f"refs/remotes/origin/{name}"
        if git(root, "rev-parse", local_ref).stdout.strip() != sha:
            raise RefSafetyError("Remote changed during inventory; create a new plan")
        git(root, "cat-file", "-e", f"{sha}^{{commit}}")
        included = ancestor(root, sha, heads["main"])
        selected = selection["branches"].get(name) == sha
        protected = "hia" in name.casefold() or (selected and hia_protection(
            root, name, sha, selection["classificationBase"],
        ))
        row: dict[str, Any] = {
            "branch": name, "sha": sha,
            "tree": git(root, "rev-parse", f"{sha}^{{tree}}").stdout.strip(),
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
            bases = git(root, "merge-base", "--all", heads["main"], sha, check=False)
            if bases.returncode not in (0, 1):
                raise RefSafetyError("Cannot compute merge bases")
            row["mergeBases"] = bases.stdout.splitlines()
            if len(row["mergeBases"]) == 1:
                row["changedPaths"] = git(
                    root, "diff", "--name-only", "-z", row["mergeBases"][0], sha,
                ).stdout.rstrip("\0").split("\0")
                preview = git(root, "merge-tree", "--write-tree", heads["main"], sha, check=False)
                if preview.returncode not in (0, 1):
                    raise RefSafetyError("Cannot compute merge preview")
                row["mergePreviewClean"] = preview.returncode == 0
                row["mergePreview"] = preview.stdout
        rows.append(row)
    if remote_heads(root) != heads or remote_default(root) != default:
        raise RefSafetyError("Remote changed before backup; no cleanup authorized")
    bundle = output / "all-branches.bundle"
    git(root, "bundle", "create", str(bundle.resolve()), "--all")
    git(root, "bundle", "verify", str(bundle.resolve()))
    bundled = {}
    for line in git(root, "bundle", "list-heads", str(bundle.resolve())).stdout.splitlines():
        sha, ref = line.split(" ", 1)
        bundled[ref] = sha
    for name, sha in heads.items():
        if bundled.get(f"refs/remotes/origin/{name}") != sha:
            raise RefSafetyError("Backup does not contain every frozen branch")
    plan = {
        "schema": SCHEMA, "repository": REPOSITORY,
        "remoteUrl": git(root, "remote", "get-url", "origin").stdout.strip(),
        "main": heads["main"], "defaultBranch": default, "branches": rows,
        "selection": selection,
        "bundleSha256": sha256(bundle), "backupVerified": True,
        "allHeadsRetainedByMain": all(row["ancestorOfMain"] for row in rows),
        "sourceChangesMade": False, "branchesDeleted": [],
    }
    (output / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    (output / "SHA256SUMS").write_text(
        f"{sha256(bundle)}  all-branches.bundle\n{sha256(output / 'plan.json')}  plan.json\n"
    )
    return plan


def apply_retirement(root: Path, output: Path, expected_plan_sha256: str) -> dict[str, Any]:
    path = output / "plan.json"
    if sha256(path) != expected_plan_sha256:
        raise RefSafetyError("Plan digest mismatch")
    plan = json.loads(path.read_text())
    bundle = output / "all-branches.bundle"
    if plan.get("schema") != SCHEMA or plan.get("repository") != REPOSITORY:
        raise RefSafetyError("Wrong plan schema or repository")
    selection = validate_selection(plan.get("selection"))
    if not plan.get("backupVerified") or sha256(bundle) != plan["bundleSha256"]:
        raise RefSafetyError("Backup missing or changed")
    if git(root, "remote", "get-url", "origin").stdout.strip() != plan["remoteUrl"]:
        raise RefSafetyError("Remote changed after planning")
    git(root, "bundle", "verify", str(bundle.resolve()))
    fetch_heads(root)
    current = remote_heads(root)
    default = remote_default(root)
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
        elif name in selection["excludedBranches"] or "hia" in name.casefold():
            skipped.append({"branch": name, "reason": "excluded_or_hia"})
        elif selection["branches"].get(name) != sha:
            skipped.append({"branch": name, "reason": "outside_frozen_selection"})
        elif row["disposition"] != "eligible_merged":
            skipped.append({"branch": name, "reason": "not_approved_in_frozen_plan"})
        elif current.get(name) != sha:
            skipped.append({"branch": name, "reason": "ref_changed_or_absent"})
        elif hia_protection(root, name, sha, selection["classificationBase"]):
            skipped.append({"branch": name, "reason": "hia_history"})
        elif not ancestor(root, sha, current["main"]):
            raise RefSafetyError("Candidate no longer retained by main")
        else:
            deletions.append((name, sha))
    receipt: dict[str, Any] = {
        "schema": "hepta.branch-retirement-receipt.v2", "planSha256": expected_plan_sha256,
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
            fetch_heads(root)
            current = remote_heads(root, require_main=False)
            after = current
            verify_post_push_main(root, previous_main, attempted, current)
            previous_main = current["main"]
            default = remote_default(root)
            batch = []
            for name, sha in deletions[offset:offset + DELETE_BATCH_SIZE]:
                if name == default or current.get(name) != sha:
                    skipped.append({"branch": name, "reason": "changed_before_batch"})
                elif not ancestor(root, sha, current["main"]):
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
                             "status": "pending", "deleted": []}
            receipt["batches"].append(batch_receipt)
            attempted.extend(batch)
            write_receipt(output, receipt)
            # A sent push can change refs even if its result cannot be recorded.
            # Recovery must not reuse the inventory observed before this push.
            after = None
            result = None
            try:
                result = git(root, *args, check=False)
                receipt["pushExitCode"] = result.returncode
                receipt["pushOutput"] = result.stdout + result.stderr
                batch_receipt.update({"exitCode": result.returncode,
                                      "pushOutput": receipt["pushOutput"], "status": "sent"})
                if result.returncode:
                    receipt["error"] = "Atomic batch rejected; stopped remaining batches"
            except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
                batch_receipt.update({"status": "outcome_unknown", "error": str(error)})
                receipt["error"] = f"Deletion push outcome could not be confirmed: {error}"
            write_receipt(output, receipt)
            after = remote_heads(root, require_main=False)
            receipt["observedMainAfterPush"] = after.get("main")
            removed = [name for name, _ in batch if name not in after]
            batch_receipt["absentAfter"] = removed
            if result is not None and result.returncode == 0:
                batch_receipt["deleted"] = removed
                receipt["branchesDeleted"].extend(removed)
            verify_post_push_main(root, previous_main, attempted, after)
            previous_main = after["main"]
            receipt["retentionVerifiedAfterPush"] = True
            batch_receipt["retentionVerifiedAfterPush"] = True
            batch_receipt["status"] = "verified" if result is not None else "outcome_unknown"
            write_receipt(output, receipt)
            if receipt.get("error"):
                break
            if remote_default(root) != default:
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
        after = restore_original_heads(root, attempted, after, receipt)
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
            receipt["singleMainRefVerified"] = remote_default(root) == "main"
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
    args = parser.parse_args()
    if git(args.root, "remote", "get-url", "origin").stdout.strip() not in (REMOTE_URL, REMOTE_URL.removesuffix(".git")):
        raise RefSafetyError("CLI is restricted to the user-selected repository")
    if args.action == "plan":
        if args.selection is None:
            raise RefSafetyError("--selection is required before planning any retirement")
        result = plan_retirement(args.root, args.output, json.loads(args.selection.read_text()))
        print(json.dumps({"branches": len(result["branches"]), "main": result["main"]}))
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
                stream.write(f"plan_sha256={sha256(args.output / 'plan.json')}\n")
    else:
        if not args.expected_plan_sha256:
            raise RefSafetyError("An independently retained plan digest is required")
        result = apply_retirement(args.root, args.output, args.expected_plan_sha256)
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RefSafetyError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Consolidation stopped: {error}", file=sys.stderr)
        raise SystemExit(1)
