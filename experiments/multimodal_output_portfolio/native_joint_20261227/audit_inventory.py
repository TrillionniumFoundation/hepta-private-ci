"""Exact-tree inventory; counts are not readiness or execution evidence."""

import argparse
from collections import Counter
from functools import lru_cache
import gzip
import hashlib
import json
import os
from pathlib import Path
import posixpath
import subprocess
import sys
import tomllib


def git(root, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), *args], text=True
    ).strip()


def workspace_members(tree):
    """Resolve Cargo membership without scanning unrelated Rust include inputs.

    Membership follows the same manifest/path-dependency rules as the repository
    CI graph. This inventory does not select tests or replace that CI graph.
    """
    from hepta_ci_dependencies import matches

    @lru_cache(maxsize=None)
    def load(folder):
        return tomllib.loads(tree.read(folder + "/Cargo.toml").decode())

    root = "codex-rs"
    document = load(root)
    workspace = document["workspace"]
    available = {p.rsplit("/", 1)[0] for p in tree.entries if p.endswith("/Cargo.toml")}
    excluded = [posixpath.normpath(root + "/" + p) for p in workspace.get("exclude", [])]
    members = set()
    for member in workspace.get("members", []):
        pattern = posixpath.normpath(root + "/" + member)
        matched = {p for p in available if matches(p, pattern)}
        if not matched:
            raise ValueError("Workspace member has no manifest: " + member)
        members.update(matched)
    members = {p for p in members if not any(matches(p, e) for e in excluded)}
    if "package" in document:
        members.add(root)
    inherited = workspace.get("dependencies", {})
    patches = {}
    for table in document.get("patch", {}).values():
        for alias, declaration in table.items():
            if isinstance(declaration, dict) and "path" in declaration:
                patches.setdefault(declaration.get("package", alias), set()).add(
                    posixpath.normpath(root + "/" + declaration["path"]))
    pending, visited = list(members), set()
    while pending:
        folder = pending.pop()
        if folder in visited:
            continue
        visited.add(folder)
        manifest = load(folder)
        for section in [manifest, *manifest.get("target", {}).values()]:
            for kind in ("dependencies", "build-dependencies", "dev-dependencies"):
                for alias, value in section.get(kind, {}).items():
                    declaration = value if isinstance(value, dict) else {"version": value}
                    dependency_root = folder
                    if declaration.get("workspace") is True:
                        declaration, dependency_root = inherited[alias], root
                        if not isinstance(declaration, dict):
                            declaration = {"version": declaration}
                    name = declaration.get("package", alias)
                    direct = "path" in declaration
                    targets = ({posixpath.normpath(dependency_root + "/" + declaration["path"])}
                               if direct else patches.get(name, set()))
                    for target in targets:
                        if target not in available or load(target)["package"]["name"] != name:
                            raise ValueError("Unresolved or mismatched local dependency: " + target)
                        pending.append(target)
                        if (direct and target.startswith(root + "/")
                                and not any(matches(target, e) for e in excluded)
                                and "workspace" not in load(target)):
                            members.add(target)
    names = [load(folder)["package"]["name"] for folder in members]
    if not names or len(names) != len(set(names)):
        raise ValueError("Empty workspace or duplicate package names")
    return members


def crate_snapshot(root, revision):
    sys.path.insert(0, str(root / "scripts"))
    from hepta_ci_dependencies import ExactTree

    crates = []
    with ExactTree(root, revision) as tree:
        members = workspace_members(tree)
        paths = sorted(tree.entries)
        manifests = [p for p in paths if p.startswith("codex-rs/") and p.endswith("/Cargo.toml")]
        for manifest in manifests:
            parsed = tomllib.loads(tree.read(manifest).decode())
            name = parsed.get("package", {}).get("name", "")
            if not isinstance(name, str) or not name.startswith("codex-hepta-"):
                continue
            package_path = manifest.rsplit("/", 1)[0]
            sources = [p for p in paths if p.startswith(package_path + "/src/") and p.endswith(".rs")]
            tests = [p for p in paths if p.startswith(package_path + "/tests/") and p.endswith(".rs")]
            crates.append({
                "path": package_path, "name": name,
                "main_workspace_member": package_path in members,
                "declares_separate_workspace": "workspace" in parsed,
                "hepta_dependencies": sorted(k for k in parsed.get("dependencies", {}) if k.startswith("codex-hepta-")),
                "rust_source_files": len(sources), "integration_test_files": len(tests),
                "literal_unit_test_annotations": sum(tree.read(p).decode().count("#[test]") for p in sources),
            })
        bindings = json.loads(tree.read("docs/modules/CARGO_BINDINGS.json"))["bindings"]
    bound = {r["packagePath"] for r in bindings}
    omitted = [r for r in crates if not (
        len(Path(r["path"]).parts) == 2 and Path(r["path"]).name.startswith("hepta-"))]
    return {
        "revision": revision, "tree": git(root, "rev-parse", revision + "^{tree}"),
        "all_cargo_manifests_under_codex_rs": len(manifests),
        "hepta_package_manifest_count": len(crates),
        "main_workspace_package_count": len(members),
        "workspace_membership_method": "Declared members/excludes and recursive local Cargo path dependencies; no Rust embedded-input scan or CI scope selection.",
        "main_workspace_hepta_package_count": sum(r["main_workspace_member"] for r in crates),
        "separate_workspace_hepta_package_count": sum(r["declares_separate_workspace"] for r in crates),
        "legacy_single_level_hepta_directory_count": len(crates) - len(omitted),
        "omitted_by_legacy_single_level_glob": [
            {k: r[k] for k in ("path", "name", "main_workspace_member", "declares_separate_workspace")}
            for r in omitted],
        "unclaimed_hepta_package_manifests": [
            {k: r[k] for k in ("path", "name")} for r in crates if r["path"] not in bound],
        "crates": crates,
    }


def inventory(root, heads_file, baseline, candidate):
    paths = [r.split("\t", 1)[1] for r in git(root, "ls-tree", "-r", "-z", baseline).split("\0") if r]
    before = crate_snapshot(root, baseline)
    after = crate_snapshot(root, candidate)
    stored_heads = heads_file.read_bytes()
    raw_heads = gzip.decompress(stored_heads) if heads_file.suffix == ".gz" else stored_heads
    heads = [line.split("\t", 1) for line in raw_heads.decode().splitlines()]
    relevant = [{"sha": sha, "ref": ref} for sha, ref in heads
                if any(w in ref for w in ("portfolio", "ndu-output", "ndu-stem", "ndu-tv-stage"))
                and any(w in ref for w in ("2026122", "282018"))]
    return {
        "schema": "hepta.ndu.repository-audit-scope.v2",
        "baseline": baseline, "baseline_tree": before["tree"],
        "candidate_source_head": candidate, "candidate_source_tree": after["tree"],
        "tracked_baseline_entries": len(paths),
        "top_level_counts": dict(Counter(p.split("/")[0] for p in paths).most_common()),
        "extension_counts": dict(Counter(Path(p).suffix or "(none)" for p in paths).most_common()),
        "remote_branch_count_at_observation": len(heads), "related_branch_refs": relevant,
        "remote_heads_snapshot_filename": heads_file.name,
        "remote_heads_snapshot_sha256": hashlib.sha256(raw_heads).hexdigest(),
        "remote_heads_snapshot_hash_scope": "uncompressed TSV bytes",
        "remote_heads_snapshot_storage_sha256": hashlib.sha256(stored_heads).hexdigest(),
        "remote_heads_snapshot_format": "gzip" if heads_file.suffix == ".gz" else "plain",
        "hepta_crate_count": after["hepta_package_manifest_count"],
        "main_workspace_hepta_crate_count": after["main_workspace_hepta_package_count"],
        "crate_identification": "All tracked codex-rs Cargo manifests by package.name prefix codex-hepta-; main and nested workspace membership reported separately.",
        "baseline_crate_snapshot": before, "candidate_crate_snapshot": after,
        "scope": {
            "inventory": "Exact baseline/candidate path and package metadata; supplied advertised-head snapshot.",
            "deep_review": "NDU, joint laws, finite control, MP1, frozen episode, shared input encoder, training/evaluation branches, HIA and compute availability.",
            "limitations": ["Counts are not readiness or execution evidence.",
                            "No every-file or every-branch semantic review claim.",
                            "No all-repository execution or natural foundation-model completion claim."]
        }
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--heads", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", default="a09f6a410113eea200c5d4651d1c61d8dc7e0fea")
    parser.add_argument("--candidate", default="HEAD")
    args = parser.parse_args()
    # Inventory only materialized Git objects. An absent old object must not
    # trigger an implicit remote fetch after the workspace recovery.
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    os.environ["GIT_ALLOW_PROTOCOL"] = ""
    root = Path(__file__).resolve().parents[3]
    result = inventory(root, args.heads, git(root, "rev-parse", args.baseline),
                       git(root, "rev-parse", args.candidate))
    result["remote_heads_snapshot_path"] = os.path.relpath(args.heads, args.output.parent)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("tracked_baseline_entries",
                     "remote_branch_count_at_observation", "hepta_crate_count",
                     "main_workspace_hepta_crate_count")}))


if __name__ == "__main__":
    main()
