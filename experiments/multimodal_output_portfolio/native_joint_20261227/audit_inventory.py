"""Exact-tree inventory; counts are not readiness or execution evidence."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib


def git(root, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), *args], text=True
    ).strip()


def crate_snapshot(root, revision):
    sys.path.insert(0, str(root / "scripts"))
    from hepta_ci_dependencies import ExactTree, graph

    workspace = graph(root, revision)
    crates = []
    with ExactTree(root, revision) as tree:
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
                "main_workspace_member": name in workspace.targets,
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
        "main_workspace_package_count": len(workspace.targets),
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
