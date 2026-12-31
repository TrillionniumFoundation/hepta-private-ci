#!/usr/bin/env python3
"""Inventory and safely retire merged refs; never merge unreviewed source."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from hepta_source_inspection import (
    SourceIndex, alias_groups, preservation_reason, repository_path, retirement_disposition,
)
from hepta_pr_observation import observe_pull_requests, pull_request_references

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REMOTE_URL = f"https://github.com/{REPOSITORY}.git"
SCHEMA = "hepta.branch-retirement.v1"
MAX_REMOTE_HEADS = 20_000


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
        if not ref.startswith("refs/heads/") or len(sha) != 40:
            raise RefSafetyError("Unexpected remote ref encoding")
        result[ref.removeprefix("refs/heads/")] = sha
    if (require_main and "main" not in result) or len(result) > MAX_REMOTE_HEADS:
        raise RefSafetyError("Missing main or excessive branch count")
    return result


def remote_default(root: Path) -> str:
    for line in git(root, "ls-remote", "--symref", "origin", "HEAD").stdout.splitlines():
        if line.startswith("ref: refs/heads/") and line.endswith("\tHEAD"):
            return line.removeprefix("ref: refs/heads/").removesuffix("\tHEAD")
    raise RefSafetyError("Cannot identify the live remote default branch")


def fetch_heads(root: Path) -> None:
    git(root, "fetch", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*")


def plan_retirement(
    root: Path, output: Path, *, preserve_branches: tuple[str, ...] = (),
    preserve_paths: tuple[str, ...] = (),
) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    fetch_heads(root)
    heads = remote_heads(root)
    default = remote_default(root)
    preserved = set(preserve_branches)
    pull_requests = observe_pull_requests(REPOSITORY)
    pr_references = pull_request_references(pull_requests, REPOSITORY)
    unknown = preserved.difference(heads)
    if unknown:
        raise RefSafetyError(f"Preserved branches are absent from the inventory: {sorted(unknown)}")
    with SourceIndex(root) as index:
        protected_paths = tuple(sorted(
            {repository_path(path) for path in preserve_paths}
            | index.dependency_paths(heads.values())
        ))
        rows = []
        for name, sha in sorted(heads.items()):
            local_ref = f"refs/remotes/origin/{name}"
            if git(root, "rev-parse", local_ref).stdout.strip() != sha:
                raise RefSafetyError("Remote changed during inventory; create a new plan")
            git(root, "cat-file", "-e", f"{sha}^{{commit}}")
            included = ancestor(root, sha, heads["main"])
            keep = preservation_reason(
                root, name, sha, preserved, source_index=index,
                main=heads["main"], protected_paths=protected_paths,
            )
            row: dict[str, Any] = {
                "branch": name, "sha": sha,
                "tree": index.tree(sha),
                "ancestorOfMain": included,
                "disposition": retirement_disposition(name, default, included, keep, name in pr_references),
                "pullRequests": pr_references.get(name, []),
            }
            if keep:
                row["preservationReason"] = keep
            if not included:
                bases = git(root, "merge-base", "--all", heads["main"], sha, check=False)
                if bases.returncode not in (0, 1):
                    raise RefSafetyError("Cannot compute merge bases")
                row["mergeBases"] = bases.stdout.splitlines()
                if len(row["mergeBases"]) == 1:
                    row["changedPaths"] = git(
                        root, "diff", "--name-only", "-z", row["mergeBases"][0], sha,
                    ).stdout.split("\0")[:-1]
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
        "aliases": alias_groups(rows), "openPullRequests": pull_requests,
        "preserveBranches": sorted(preserved), "preservePaths": list(protected_paths),
        "bundleSha256": sha256(bundle), "backupVerified": True,
        "allHeadsRetainedByMain": all(row["ancestorOfMain"] for row in rows),
        "sourceChangesMade": False, "branchesDeleted": [],
    }
    (output / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    (output / "SHA256SUMS").write_text(
        f"{sha256(bundle)}  all-branches.bundle\n{sha256(output / 'plan.json')}  plan.json\n"
    )
    return plan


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


def apply_retirement(root: Path, output: Path, expected_plan_sha256: str) -> dict[str, Any]:
    path = output / "plan.json"
    if sha256(path) != expected_plan_sha256:
        raise RefSafetyError("Plan digest mismatch")
    plan = json.loads(path.read_text())
    bundle = output / "all-branches.bundle"
    if plan.get("schema") != SCHEMA or plan.get("repository") != REPOSITORY:
        raise RefSafetyError("Wrong plan schema or repository")
    if not plan.get("backupVerified") or sha256(bundle) != plan["bundleSha256"]:
        raise RefSafetyError("Backup missing or changed")
    if git(root, "remote", "get-url", "origin").stdout.strip() != plan["remoteUrl"]:
        raise RefSafetyError("Remote changed after planning")
    git(root, "bundle", "verify", str(bundle.resolve()))
    fetch_heads(root)
    current = remote_heads(root)
    default = remote_default(root)
    pr_references = pull_request_references(observe_pull_requests(REPOSITORY), REPOSITORY)
    preserved = set(plan.get("preserveBranches", []))
    if not ancestor(root, plan["main"], current["main"]):
        raise RefSafetyError("Main history was replaced; abort all deletions")
    deletions = []
    skipped = []
    with SourceIndex(root) as index:
        protected_paths = tuple(sorted(
            {repository_path(path) for path in plan.get("preservePaths", [])}
            | index.dependency_paths(current.values())
        ))
        for row in plan["branches"]:
            name, sha = row["branch"], row["sha"]
            if name in ("main", default):
                skipped.append({"branch": name, "reason": "main_or_live_default"})
            elif preservation_reason(
                root, name, sha, preserved, source_index=index,
                main=current["main"], protected_paths=protected_paths,
            ):
                skipped.append({"branch": name, "reason": "preserved_branch"})
            elif name in pr_references:
                skipped.append({"branch": name, "reason": "open_pull_request_reference"})
            elif row["disposition"] != "eligible_merged":
                skipped.append({"branch": name, "reason": "not_approved_in_frozen_plan"})
            elif current.get(name) != sha:
                skipped.append({"branch": name, "reason": "ref_changed_or_absent"})
            elif not ancestor(root, sha, current["main"]):
                raise RefSafetyError("Candidate no longer retained by main")
            else:
                deletions.append((name, sha))
    receipt: dict[str, Any] = {
        "schema": "hepta.branch-retirement-receipt.v1", "planSha256": expected_plan_sha256,
        "main": current["main"], "defaultBranch": default,
        "requestedDeletions": [name for name, _ in deletions], "skipped": skipped,
        "branchesDeleted": [], "sourceChangesMade": False, "singleMainRefVerified": False,
    }
    if deletions:
        latest_prs = pull_request_references(observe_pull_requests(REPOSITORY), REPOSITORY)
        if any(name in latest_prs for name, _ in deletions):
            raise RefSafetyError("A candidate gained an open pull-request reference; no deletion attempted")
        args = ["push", "--atomic", "--porcelain"]
        args += [f"--force-with-lease=refs/heads/{name}:{sha}" for name, sha in deletions]
        args += ["origin"] + [f":refs/heads/{name}" for name, _ in deletions]
        try:
            result = git(root, *args, check=False)
            receipt["pushExitCode"] = result.returncode
            receipt["pushOutput"] = result.stdout + result.stderr
            if result.returncode:
                receipt["error"] = "Atomic deletion rejected; no permissions or protection bypass attempted"
        except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
            receipt["error"] = f"Deletion push outcome could not be confirmed: {error}"
        after = None
        try:
            after = remote_heads(root, require_main=False)
            receipt["observedMainAfterPush"] = after.get("main")
            verify_post_push_main(root, current["main"], deletions, after)
            receipt["retentionVerifiedAfterPush"] = True
        except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
            receipt["retentionVerifiedAfterPush"] = False
            receipt["mainVerificationError"] = str(error)
            receipt["error"] = "Post-push main retention verification failed; original-ref recovery attempted"
            receipt["branchesDeletedBeforeRecovery"] = (
                None if after is None else [name for name, _ in deletions if name not in after]
            )
            receipt["recoveryBundle"] = {
                "path": str(bundle.resolve()), "sha256": plan["bundleSha256"],
                "refPrefix": "refs/remotes/origin/",
            }
            after = restore_original_heads(root, deletions, after, receipt)
            if receipt["branchesUnrestored"]:
                receipt["error"] += "; some original heads remain unrestored; use the verified bundle"
    else:
        after = current
    receipt["deletionStateKnown"] = after is not None
    receipt["branchesDeleted"] = (
        [] if after is None else [name for name, _ in deletions if name not in after]
    )
    receipt["remainingHeads"] = after
    if not receipt.get("error") and after is not None and list(after) == ["main"]:
        try:
            receipt["singleMainRefVerified"] = remote_default(root) == "main"
        except (RefSafetyError, OSError, subprocess.TimeoutExpired) as error:
            receipt["error"] = f"Cannot verify the final default branch: {error}"
    receipt["preservedHeadsUnchanged"] = after is not None and all(
        after.get(row["branch"]) == current.get(row["branch"])
        for row in plan["branches"]
        if row.get("preservationReason")
    )
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if receipt.get("error"):
        raise RefSafetyError(receipt["error"])
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inventory", "plan", "apply"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-plan-sha256")
    parser.add_argument(
        "--preserve-branch", action="append", default=[],
        help="Additional exact branch to preserve; HIA names and source trees are always preserved",
    )
    parser.add_argument(
        "--preserve-path", action="append", default=[],
        help="Additional repository file/directory whose differing versions must be preserved",
    )
    parser.add_argument("--heads-file", type=Path)
    parser.add_argument("--pull-requests-file", type=Path)
    parser.add_argument("--module-sources", type=Path)
    parser.add_argument("--default-branch")
    args = parser.parse_args()
    if args.action == "inventory":
        from hepta_source_inventory import inventory_sources, read_heads

        if not args.heads_file or not args.pull_requests_file:
            raise RefSafetyError("Frozen heads and open pull-request files are required")
        if args.expected_plan_sha256:
            raise RefSafetyError("A retirement plan digest does not authorize an inventory action")
        result = inventory_sources(
            args.root, read_heads(args.heads_file),
            json.loads(args.pull_requests_file.read_text(encoding="utf-8")), REPOSITORY,
            default=args.default_branch or "main",
            preserve_branches=tuple(args.preserve_branch),
            preserve_paths=tuple(args.preserve_path),
            selections=(json.loads(args.module_sources.read_text(encoding="utf-8"))
                        if args.module_sources else None),
        )
        args.output.mkdir(parents=True, exist_ok=False)
        path = args.output / "inventory.json"
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({
            "branches": len(result["branches"]), "modules": len(result["moduleSources"]),
            "main": result["main"], "inventorySha256": sha256(path),
            "retirementAuthorized": False,
        }))
        return 0
    if args.heads_file or args.pull_requests_file or args.module_sources or args.default_branch:
        raise RefSafetyError("Frozen source inputs belong to the read-only inventory action")
    if git(args.root, "remote", "get-url", "origin").stdout.strip() not in (REMOTE_URL, REMOTE_URL.removesuffix(".git")):
        raise RefSafetyError("CLI is restricted to the user-selected repository")
    if args.action == "plan":
        result = plan_retirement(
            args.root, args.output, preserve_branches=tuple(args.preserve_branch),
            preserve_paths=tuple(args.preserve_path),
        )
        print(json.dumps({"branches": len(result["branches"]), "main": result["main"]}))
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
                stream.write(f"plan_sha256={sha256(args.output / 'plan.json')}\n")
    else:
        if not args.expected_plan_sha256:
            raise RefSafetyError("An independently retained plan digest is required")
        if args.preserve_branch or args.preserve_path:
            raise RefSafetyError("Additional preservation rules must be frozen when creating the plan")
        result = apply_retirement(args.root, args.output, args.expected_plan_sha256)
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RefSafetyError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Consolidation stopped: {error}", file=sys.stderr)
        raise SystemExit(1)
