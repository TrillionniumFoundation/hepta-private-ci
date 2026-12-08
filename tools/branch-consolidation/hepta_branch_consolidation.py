#!/usr/bin/env python3
"""Inventory and safely retire merged refs; never merge unreviewed source."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REMOTE_URL = f"https://github.com/{REPOSITORY}.git"
SCHEMA = "hepta.branch-retirement.v1"
DEFAULT_MAX_BRANCHES = 10000
MAX_BRANCHES = 100000


class RefSafetyError(RuntimeError):
    """The requested ref operation cannot be proved safe."""


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        capture_output=True, text=True,
        encoding="utf-8", errors="surrogateescape", timeout=300,
        env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": os.devnull},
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


def require_complete_history(root: Path) -> None:
    if git(root, "rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        raise RefSafetyError("Shallow history cannot qualify branch retirement")


def verify_independent_backup(bundle: Path, heads: dict[str, str]) -> dict[str, str]:
    """Restore every frozen ref without borrowing the source repository's objects."""
    bundle = bundle.resolve(strict=True)
    bundle_digest = sha256(bundle)
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update({
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_GRAFT_FILE": os.devnull, "GIT_NO_LAZY_FETCH": "1",
        "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "file",
    })
    with tempfile.TemporaryDirectory(prefix="hepta-branch-restore-") as directory:
        recovered = Path(directory)

        def restore_git(*args: str, input_text: str | None = None) -> str:
            result = subprocess.run(
                ["git", "--no-replace-objects", "-C", str(recovered), *args],
                capture_output=True, text=True, encoding="utf-8", errors="surrogateescape",
                timeout=300, env=environment, input=input_text,
            )
            if result.returncode:
                raise RefSafetyError(
                    f"Independent backup {args[0]} failed: {result.stderr[-4000:]}"
                )
            return result.stdout

        restore_git("init", "--bare", "--template=")
        # Verifying in an empty repository rejects bundles with prerequisites that
        # a verification in the working repository would silently satisfy.
        restore_git("bundle", "verify", str(bundle))
        bundled = {}
        for line in restore_git("bundle", "list-heads", str(bundle)).splitlines():
            sha, ref = line.split(" ", 1)
            bundled[ref] = sha
        for name, sha in heads.items():
            if bundled.get(f"refs/remotes/origin/{name}") != sha:
                raise RefSafetyError("Independent backup omits a frozen branch")
        # Unbundle the complete pack before checking its objects and frozen refs.
        restore_git("bundle", "unbundle", str(bundle))
        restore_git("update-ref", "--stdin", input_text="".join(
            f"create refs/remotes/origin/{name} {sha}\n" for name, sha in heads.items()
        ))
        if (restore_git("remote").strip()
                or restore_git("rev-parse", "--is-shallow-repository").strip() != "false"
                or (recovered / "objects/info/alternates").exists()
                or (recovered / "objects/info/http-alternates").exists()
                or any((recovered / "objects").rglob("*.promisor"))):
            raise RefSafetyError("Independent backup depends on external or incomplete objects")
        restore_git("fsck", "--full", "--strict", "--no-reflogs")
        restored = {
            name: restore_git(
                "rev-parse", "--verify", f"refs/remotes/origin/{name}^{{commit}}",
            ).strip()
            for name in heads
        }
        if restored != heads:
            raise RefSafetyError("Independent backup restored different branch heads")
        if sha256(bundle) != bundle_digest:
            raise RefSafetyError("Backup changed during independent restoration")
        return restored


def branch_limit(value: int) -> int:
    if type(value) is not int or not 1 <= value <= MAX_BRANCHES:
        raise RefSafetyError(f"Branch limit must be between 1 and {MAX_BRANCHES}")
    return value


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise RefSafetyError("Duplicate JSON key")
    return result


def protected_manifest(
    root: Path, path: Path | None, max_branches: int,
) -> tuple[dict[str, str], bytes | None]:
    if path is None:
        return {}, None
    with path.open("rb") as stream:
        raw = stream.read(32 * 1024 * 1024 + 1)
    if len(raw) > 32 * 1024 * 1024:
        raise RefSafetyError("Protected manifest exceeds 32 MiB")
    document = json.loads(raw, object_pairs_hook=unique_keys)
    if (not isinstance(document, dict)
            or document.get("schema") != "hepta.protected-refs.v1"
            or document.get("repository") != REPOSITORY):
        raise RefSafetyError("Wrong protected manifest schema or repository")
    branches = document.get("branches")
    if not isinstance(branches, dict) or len(branches) > max_branches:
        raise RefSafetyError("Invalid protected branch inventory")
    for name, sha in branches.items():
        if (not name or name.startswith("refs/")
                or git(root, "check-ref-format", f"refs/heads/{name}", check=False).returncode
                or not isinstance(sha, str) or re.fullmatch(r"[0-9a-f]{40}", sha) is None):
            raise RefSafetyError("Invalid protected branch name or snapshot SHA")
    return branches, raw


def protected_name(name: str, protected: dict[str, str]) -> bool:
    return name in protected or re.search(r"(?:^|[/_-])hia(?:$|[/_-])", name, re.IGNORECASE) is not None


def disposition(name: str, default: str, included: bool, protected: dict[str, str]) -> str:
    if name == "main":
        return "keep_main"
    if protected_name(name, protected):
        return "keep_protected"
    if name == default:
        return "keep_default"
    return "eligible_merged" if included else "keep_unmerged"


def remote_heads(root: Path, max_branches: int = DEFAULT_MAX_BRANCHES) -> dict[str, str]:
    branch_limit(max_branches)
    result: dict[str, str] = {}
    for line in git(root, "ls-remote", "--heads", "origin").stdout.splitlines():
        sha, ref = line.split("\t", 1)
        if not ref.startswith("refs/heads/") or len(sha) != 40:
            raise RefSafetyError("Unexpected remote ref encoding")
        result[ref.removeprefix("refs/heads/")] = sha
    if "main" not in result or len(result) > max_branches:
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
    root: Path, output: Path, *, protected_refs: Path | None = None,
    max_branches: int = DEFAULT_MAX_BRANCHES,
) -> dict[str, Any]:
    branch_limit(max_branches)
    protected, raw_manifest = protected_manifest(root, protected_refs, max_branches)
    require_complete_history(root)
    output.mkdir(parents=True, exist_ok=False)
    fetch_heads(root)
    require_complete_history(root)
    heads = remote_heads(root, max_branches)
    default = remote_default(root)
    rows = []
    for name, sha in sorted(heads.items()):
        local_ref = f"refs/remotes/origin/{name}"
        if git(root, "rev-parse", local_ref).stdout.strip() != sha:
            raise RefSafetyError("Remote changed during inventory; create a new plan")
        git(root, "cat-file", "-e", f"{sha}^{{commit}}")
        included = ancestor(root, sha, heads["main"])
        row: dict[str, Any] = {
            "branch": name, "sha": sha,
            "tree": git(root, "rev-parse", f"{sha}^{{tree}}").stdout.strip(),
            "ancestorOfMain": included,
            "disposition": disposition(name, default, included, protected),
        }
        if not included and protected_name(name, protected):
            row["mergePreviewSkippedReason"] = "protected_by_manifest"
        elif not included:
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
    if remote_heads(root, max_branches) != heads or remote_default(root) != default:
        raise RefSafetyError("Remote changed before backup; no cleanup authorized")
    bundle = output / "all-branches.bundle"
    git(root, "bundle", "create", str(bundle.resolve()), "--all")
    verify_independent_backup(bundle, heads)
    if raw_manifest is not None:
        (output / "protected-refs.json").write_bytes(raw_manifest)
    plan = {
        "maxBranches": max_branches,
        "protectedRefsSha256": (
            hashlib.sha256(raw_manifest).hexdigest() if raw_manifest is not None else None
        ),
        "schema": SCHEMA, "repository": REPOSITORY,
        "remoteUrl": git(root, "remote", "get-url", "origin").stdout.strip(),
        "main": heads["main"], "defaultBranch": default, "branches": rows,
        "bundleSha256": sha256(bundle), "backupVerified": True,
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
    protected_refs: Path | None = None, max_branches: int | None = None,
) -> dict[str, Any]:
    path = output / "plan.json"
    if sha256(path) != expected_plan_sha256:
        raise RefSafetyError("Plan digest mismatch")
    plan = json.loads(path.read_text(), object_pairs_hook=unique_keys)
    frozen_limit = branch_limit(plan.get("maxBranches", DEFAULT_MAX_BRANCHES))
    if max_branches is not None and branch_limit(max_branches) != frozen_limit:
        raise RefSafetyError("Branch limit differs from frozen plan")
    max_branches = frozen_limit
    protected, raw_manifest = protected_manifest(root, protected_refs, max_branches)
    manifest_digest = hashlib.sha256(raw_manifest).hexdigest() if raw_manifest is not None else None
    if manifest_digest != plan.get("protectedRefsSha256"):
        raise RefSafetyError("Protected manifest missing or changed")
    if manifest_digest is not None and sha256(output / "protected-refs.json") != manifest_digest:
        raise RefSafetyError("Frozen protected manifest changed")
    if (len(plan["branches"]) > max_branches
            or len({row["branch"] for row in plan["branches"]}) != len(plan["branches"])):
        raise RefSafetyError("Invalid frozen branch inventory")
    bundle = output / "all-branches.bundle"
    if plan.get("schema") != SCHEMA or plan.get("repository") != REPOSITORY:
        raise RefSafetyError("Wrong plan schema or repository")
    if not plan.get("backupVerified") or sha256(bundle) != plan["bundleSha256"]:
        raise RefSafetyError("Backup missing or changed")
    if git(root, "remote", "get-url", "origin").stdout.strip() != plan["remoteUrl"]:
        raise RefSafetyError("Remote changed after planning")
    require_complete_history(root)
    verify_independent_backup(bundle, {row["branch"]: row["sha"] for row in plan["branches"]})
    fetch_heads(root)
    require_complete_history(root)
    current = remote_heads(root, max_branches)
    default = remote_default(root)
    if not ancestor(root, plan["main"], current["main"]):
        raise RefSafetyError("Main history was replaced; abort all deletions")
    deletions = []
    skipped = []
    for row in plan["branches"]:
        name, sha = row["branch"], row["sha"]
        included = ancestor(root, sha, plan["main"])
        if (row["ancestorOfMain"] is not included
                or row["disposition"] != disposition(name, plan["defaultBranch"], included, protected)):
            raise RefSafetyError("Frozen branch disposition changed")
        if protected_name(name, protected):
            skipped.append({"branch": name, "reason": "protected_by_manifest"})
        elif name in ("main", default):
            skipped.append({"branch": name, "reason": "main_or_live_default"})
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
        "protectedRefsSha256": manifest_digest, "maxBranches": max_branches,
        "requestedDeletions": [name for name, _ in deletions], "skipped": skipped,
        "branchesDeleted": [], "sourceChangesMade": False, "singleMainRefVerified": False,
    }
    if deletions:
        args = ["push", "--atomic", "--porcelain"]
        args += [f"--force-with-lease=refs/heads/{name}:{sha}" for name, sha in deletions]
        args += ["origin"] + [f":refs/heads/{name}" for name, _ in deletions]
        result = git(root, *args, check=False)
        receipt["pushExitCode"] = result.returncode
        receipt["pushOutput"] = result.stdout + result.stderr
        after = remote_heads(root, max_branches)
        receipt["branchesDeleted"] = [name for name, _ in deletions if name not in after]
        if result.returncode:
            receipt["error"] = "Atomic deletion rejected; no permissions or protection bypass attempted"
    else:
        after = current
    receipt["remainingHeads"] = after
    live_default = remote_default(root)
    receipt["singleMainRefVerified"] = list(after) == ["main"] and live_default == "main"
    kept = {"main"} | {
        row["branch"] for row in plan["branches"] if protected_name(row["branch"], protected)
    }
    receipt["mainAndProtectedRefsVerified"] = set(after) == kept and live_default == "main"
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if receipt.get("error"):
        raise RefSafetyError(receipt["error"])
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "apply"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-plan-sha256")
    parser.add_argument("--protected-refs", type=Path, help="Reviewed protected-ref JSON manifest")
    parser.add_argument("--max-branches", type=int, help="Plan cap (default 10000, at most 100000); frozen for apply")
    args = parser.parse_args()
    if git(args.root, "remote", "get-url", "origin").stdout.strip() not in (REMOTE_URL, REMOTE_URL.removesuffix(".git")):
        raise RefSafetyError("CLI is restricted to the user-selected repository")
    if args.action == "plan":
        result = plan_retirement(
            args.root, args.output, protected_refs=args.protected_refs,
            max_branches=DEFAULT_MAX_BRANCHES if args.max_branches is None else args.max_branches,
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
            protected_refs=args.protected_refs, max_branches=args.max_branches,
        )
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RefSafetyError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Consolidation stopped: {error}", file=sys.stderr)
        raise SystemExit(1)
