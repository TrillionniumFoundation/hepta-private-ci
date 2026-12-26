"""Reproducible source observations bound to existing module IDs and frozen refs."""

import json
from pathlib import Path
import re
import subprocess

from hepta_pr_observation import normalize_pull_requests, pull_request_references
from hepta_source_inspection import (
    SourceIndex, SourceInspectionError, alias_groups, preservation_reason,
    repository_path, retirement_disposition,
)


def validate_heads(heads: dict[str, str], default: str = "main") -> None:
    if not isinstance(heads, dict) or not isinstance(default, str) or "main" not in heads or default not in heads or len(heads) > 20_000:
        raise SourceInspectionError("Missing reference branch or excessive frozen heads")
    for name, sha in heads.items():
        if not isinstance(name, str) or not name or re.search(r"[\x00-\x20\x7f]", name):
            raise SourceInspectionError("Invalid frozen branch name")
        if not isinstance(sha, str) or re.fullmatch(r"[0-9a-f]{40}", sha) is None:
            raise SourceInspectionError("A frozen head must use a full commit SHA")


def read_heads(path: Path) -> dict[str, str]:
    heads = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        columns = line.split("\t")
        if len(columns) != 2 or not columns[1].startswith("refs/heads/"):
            raise SourceInspectionError("Expected an unmodified git ls-remote --heads snapshot")
        sha, ref = columns
        name = ref.removeprefix("refs/heads/")
        if not name or name in heads or re.fullmatch(r"[0-9a-f]{40}", sha) is None:
            raise SourceInspectionError("Invalid or duplicate frozen head")
        heads[name] = sha
    validate_heads(heads)
    return heads


def reachable(root: Path, commits) -> set[str]:
    commits = set(commits)
    if any(not isinstance(sha, str) or re.fullmatch(r"[0-9a-f]{40}", sha) is None for sha in commits):
        raise SourceInspectionError("Frozen ancestry requires full commit SHAs")
    result = subprocess.run(
        ["git", "-C", str(root), "rev-list", "--stdin"],
        input="\n".join(sorted(commits)) + "\n", text=True,
        capture_output=True, timeout=300,
    )
    if result.returncode:
        raise SourceInspectionError(f"Cannot resolve frozen ancestry: {result.stderr[-1000:]}")
    return set(result.stdout.splitlines())


def module_sources(index: SourceIndex, heads: dict, selections: dict, ancestors: set[str], all_commits: set[str]) -> list[dict]:
    main = heads["main"]
    tree = index.tree(main)
    registry = index.lookup(tree, "docs/modules/MODULES.json")
    if registry is None or registry[0] not in ("100644", "100755"):
        raise SourceInspectionError("Canonical docs/modules/MODULES.json is missing")
    _, payload = index.read(registry[1], limit=2 * 1024 * 1024)
    document = json.loads(payload)
    modules = document.get("modules") if isinstance(document, dict) else None
    if not isinstance(modules, list) or not modules or not isinstance(selections, dict):
        raise SourceInspectionError("Invalid canonical modules or source selections")
    choices = selections.get("sources", [])
    if not isinstance(choices, list):
        raise SourceInspectionError("Source selections must be a list")
    selected = {}
    for choice in choices:
        if not isinstance(choice, dict) or not isinstance(choice.get("module"), str):
            raise SourceInspectionError("A source selection must name its registered module")
        if choice["module"] in selected:
            raise SourceInspectionError("A module has multiple selected sources")
        selected[choice["module"]] = choice
    registered = {}
    for module in modules:
        if not isinstance(module, dict):
            raise SourceInspectionError("A canonical module must be an object")
        identity = module.get("id")
        bindings = module.get("rootBindings")
        if not isinstance(identity, str) or not identity or identity in registered:
            raise SourceInspectionError("Invalid or duplicated canonical module ID")
        if not isinstance(bindings, list) or any(not isinstance(item, dict) or "path" not in item for item in bindings):
            raise SourceInspectionError("Canonical module root bindings must be paths")
        registered[identity] = sorted(set(repository_path(item["path"]) for item in bindings))
    if set(selected) - set(registered):
        raise SourceInspectionError("Source selection names an unregistered module")
    result = []
    for identity, roots in sorted(registered.items()):
        row = {"module": identity, "referenceRevision": main, "referenceRoots": [
            {"path": path, "entry": index.lookup(tree, path)} for path in roots
        ], "selection": None, "status": "needs_source_selection", "runtimeQualified": False}
        if identity in selected:
            choice = selected[identity]
            revision = choice.get("revision")
            paths = choice.get("paths")
            if not isinstance(revision, str) or revision not in all_commits:
                raise SourceInspectionError("Selected revision is not retained by frozen heads")
            if not isinstance(paths, list) or not paths or not isinstance(choice.get("reason"), str) or not choice["reason"].strip():
                raise SourceInspectionError("Source selection needs paths and a review reason")
            selected_tree = index.tree(revision)
            entries = []
            for path in sorted(set(repository_path(path) for path in paths)):
                entry = index.lookup(selected_tree, path)
                if entry is None or entry[0] not in ("100644", "100755", "40000"):
                    raise SourceInspectionError(f"Selected source is absent or not materialized in Git: {path}")
                entries.append({"path": path, "entry": entry})
            row["selection"] = {"revision": revision, "tree": selected_tree, "paths": entries,
                                "reason": choice["reason"], "retainedByMain": revision in ancestors}
            row["status"] = "source_selected_pending_behavior_validation"
        result.append(row)
    return result


def inventory_sources(root: Path, heads: dict[str, str], pull_requests: list, repository: str, *, default: str = "main", preserve_branches: tuple[str, ...] = (), preserve_paths: tuple[str, ...] = (), selections: dict | None = None) -> dict:
    validate_heads(heads, default)
    if set(preserve_branches) - set(heads):
        raise SourceInspectionError("Preserved branch is absent from frozen heads")
    prs = normalize_pull_requests(pull_requests, repository)
    references = pull_request_references(prs, repository)
    for pr in prs:
        if pr["base_ref"] not in heads or (pr["head_repo"] == repository and heads.get(pr["head_ref"]) != pr["head_sha"]):
            raise SourceInspectionError("PR branch names or head identities and frozen heads do not agree")
    ancestors = reachable(root, [heads["main"]])
    all_commits = reachable(root, heads.values())
    with SourceIndex(root) as index:
        protected = tuple(sorted({repository_path(path) for path in preserve_paths} | index.dependency_paths(heads.values())))
        rows = []
        for name, sha in sorted(heads.items()):
            tree = index.tree(sha)
            keep = preservation_reason(root, name, sha, set(preserve_branches), source_index=index, main=heads["main"], protected_paths=protected)
            included = sha in ancestors
            disposition = retirement_disposition(name, default, included, keep, name in references)
            rows.append({"branch": name, "sha": sha, "tree": tree, "ancestorOfMain": included,
                         "hiaPaths": list(index.hia_paths(tree)), "preservationReason": keep,
                         "pullRequests": references.get(name, []), "disposition": disposition,
                         "needsContentReview": not included or bool(keep), "automaticallyDelete": False})
        modules = module_sources(index, heads, {} if selections is None else selections, ancestors, all_commits)
    return {"schema": "hepta.source-inventory.v1", "repository": repository, "main": heads["main"],
            "defaultBranch": default, "preserveBranches": sorted(set(preserve_branches)),
            "observationMode": "frozen_inputs", "currentRemoteStateVerified": False,
            "branches": rows, "aliases": alias_groups(rows), "openPullRequests": prs,
            "preservePaths": list(protected), "moduleSources": modules,
            "backupVerified": False, "retirementAuthorized": False,
            "sourceChangesMade": False, "branchesDeleted": []}
