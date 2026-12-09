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


def remote_heads(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in git(root, "ls-remote", "--heads", "origin").stdout.splitlines():
        sha, ref = line.split("\t", 1)
        if not ref.startswith("refs/heads/") or not SHA.fullmatch(sha):
            raise RefSafetyError("Unexpected remote ref encoding")
        result[ref.removeprefix("refs/heads/")] = sha
    if "main" not in result or len(result) > MAX_BRANCHES:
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
    write_receipt(output, receipt)
    for offset in range(0, len(deletions), DELETE_BATCH_SIZE):
        fetch_heads(root)
        current = remote_heads(root)
        default = remote_default(root)
        if not ancestor(root, plan["main"], current["main"]):
            receipt["error"] = "Main history was replaced; stopped remaining batches"
            after = current
            break
        batch = []
        for name, sha in deletions[offset:offset + DELETE_BATCH_SIZE]:
            if name == default or current.get(name) != sha:
                skipped.append({"branch": name, "reason": "changed_before_batch"})
            elif not ancestor(root, sha, current["main"]):
                receipt["error"] = "Candidate no longer retained by main"
                break
            else:
                batch.append((name, sha))
        if receipt.get("error"):
            after = current
            break
        if not batch:
            after = current
            continue
        args = ["push", "--atomic", "--porcelain"]
        args += [f"--force-with-lease=refs/heads/{name}:{sha}" for name, sha in batch]
        args += ["origin"] + [f":refs/heads/{name}" for name, _ in batch]
        batch_receipt = {"requested": [name for name, _ in batch],
                         "main": current["main"], "defaultBranch": default,
                         "status": "pending", "deleted": []}
        receipt["batches"].append(batch_receipt)
        write_receipt(output, receipt)
        result = git(root, *args, check=False)
        receipt["pushExitCode"] = result.returncode
        receipt["pushOutput"] = result.stdout + result.stderr
        batch_receipt.update({"exitCode": result.returncode,
                              "pushOutput": receipt["pushOutput"], "status": "sent"})
        write_receipt(output, receipt)
        after = remote_heads(root)
        removed = [name for name, _ in batch if name not in after]
        batch_receipt.update({"absentAfter": removed, "status": "verified"})
        if result.returncode == 0:
            batch_receipt["deleted"] = removed
            receipt["branchesDeleted"].extend(removed)
        write_receipt(output, receipt)
        if result.returncode:
            receipt["error"] = "Atomic batch rejected; stopped remaining batches"
            break
        if after["main"] != current["main"] or remote_default(root) != default:
            receipt["error"] = "Main or default changed during deletion; stopped remaining batches"
            break
    receipt["remainingHeads"] = after
    receipt["singleMainRefVerified"] = list(after) == ["main"] and remote_default(root) == "main"
    write_receipt(output, receipt)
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
