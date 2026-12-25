"""Source ancestry policy; only the selected retirement entry may mutate refs."""

from pathlib import Path
import re
import subprocess
from typing import Any

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
PROTECTION_SCHEMA = "hepta.branch-protection.v2"


class RefSafetyError(RuntimeError):
    """The requested ref operation cannot be proved safe."""


def git(
    root: Path,
    *args: str,
    check: bool = True,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="surrogateescape",
        timeout=300,
    )
    if check and result.returncode:
        raise RefSafetyError(f"git {args[0]} failed: {result.stderr[-4000:]}")
    return result


def protected_branches(
    root: Path,
    heads: dict[str, str],
    manifest: dict[str, Any],
) -> dict[str, list[str]]:
    """Protect historical names, exact pins and every descendant of those pins."""
    if (
        manifest.get("schema") != PROTECTION_SCHEMA
        or manifest.get("repository") != REPOSITORY
    ):
        raise RefSafetyError("Wrong protection manifest schema or repository")
    seeds = set()
    for key in ("hiaRootCommits", "historicalProtectedCommits"):
        records = manifest.get(key)
        if not isinstance(records, list) or any(
            not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha)
            for sha in records
        ):
            raise RefSafetyError("Invalid protected ancestry pins")
        seeds.update(records)
    for key in ("protectedHeads", "protectedBaseHeads"):
        records = manifest.get(key)
        if not isinstance(records, dict):
            raise RefSafetyError("Missing protected branch manifest")
        for name, sha in records.items():
            if (
                not isinstance(name, str)
                or git(
                    root,
                    "check-ref-format",
                    f"refs/heads/{name}",
                    check=False,
                ).returncode
                or not isinstance(sha, str)
                or not re.fullmatch(r"[0-9a-f]{40}", sha)
            ):
                raise RefSafetyError("Invalid protected branch identity")
        seeds.update(records.values())

    named = {}
    for name, sha in heads.items():
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise RefSafetyError("Invalid live protected ancestry input")
        reasons = []
        if "hia" in name.lower():
            reasons.append("hia_branch_name")
        if name in manifest["protectedHeads"]:
            reasons.append("explicit_protected_branch")
        if name in manifest["protectedBaseHeads"]:
            reasons.append("protected_pr_base")
        if reasons:
            named[name] = reasons
            seeds.add(sha)

    if git(root, "rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        raise RefSafetyError(
            "Protected ancestry requires complete, non-shallow history"
        )
    grafts = Path(git(root, "rev-parse", "--git-path", "info/grafts").stdout.strip())
    if not grafts.is_absolute():
        grafts = root / grafts
    if grafts.exists() and grafts.read_text().strip():
        raise RefSafetyError("Protected ancestry refuses grafted history")

    # One complete graph avoids a subprocess for each branch/pin pair.
    ordered_seeds = sorted(seeds)
    seed_bits = {sha: 1 << index for index, sha in enumerate(ordered_seeds)}
    revisions = seeds | set(heads.values())
    graph = git(
        root,
        "rev-list",
        "--parents",
        "--topo-order",
        "--reverse",
        "--stdin",
        input_text="\n".join(sorted(revisions)) + "\n",
    )
    masks = {}
    for row in graph.stdout.splitlines():
        parts = row.split()
        if not parts or any(not re.fullmatch(r"[0-9a-f]{40}", sha) for sha in parts):
            raise RefSafetyError("Invalid commit parent graph")
        sha, *parents = parts
        if sha in masks:
            raise RefSafetyError("Duplicate commit in parent graph")
        mask = seed_bits.get(sha, 0)
        for parent in parents:
            if parent not in masks:
                raise RefSafetyError("Missing or unordered commit parent")
            mask |= masks[parent]
        masks[sha] = mask
    if revisions - masks.keys():
        raise RefSafetyError("Protected pin or live head is missing from history")

    protected = {}
    for name, sha in heads.items():
        reasons = named.get(name, [])
        if not reasons:
            reasons = [
                f"hia_ancestor:{seed}"
                for index, seed in enumerate(ordered_seeds)
                if masks[sha] & (1 << index)
            ]
        if reasons:
            protected[name] = reasons
    return protected


def freeze_protection(
    heads: dict[str, str],
    protection: dict[str, Any],
    protected: dict[str, list[str]],
) -> dict[str, Any]:
    """Retain previous pins before advancing observed protected names."""
    frozen_protection = {
        **protection,
        "protectedHeads": dict(protection["protectedHeads"]),
        "protectedBaseHeads": dict(protection["protectedBaseHeads"]),
        "historicalProtectedCommits": sorted(
            set(protection["historicalProtectedCommits"])
            | set(protection["hiaRootCommits"])
            | set(protection["protectedHeads"].values())
            | set(protection["protectedBaseHeads"].values())
            | {heads[name] for name in protected if name != "main"}
        ),
    }
    for name in protected:
        if name == "main":
            continue
        key = (
            "protectedBaseHeads"
            if name in frozen_protection["protectedBaseHeads"]
            else "protectedHeads"
        )
        frozen_protection[key][name] = heads[name]
    return frozen_protection
