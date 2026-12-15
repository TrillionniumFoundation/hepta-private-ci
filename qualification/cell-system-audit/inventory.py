"""Read a pinned Git tree and cross-check all registered module source paths."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import PurePosixPath
import subprocess


def inventory(repository, revision):
    def git(*args):
        return subprocess.run(["git", "-C", repository, *args], check=True,
                              capture_output=True, timeout=60).stdout

    commit = git("rev-parse", revision + "^{commit}").decode().strip()
    tree = git("rev-parse", commit + "^{tree}").decode().strip()
    listing = git("ls-tree", "-r", "-z", commit)
    objects = {}
    for entry in listing.split(b"\0"):
        if entry:
            metadata, path = entry.split(b"\t", 1)
            mode, kind, blob = metadata.decode().split()
            objects[path.decode()] = {"mode": mode, "kind": kind, "blob": blob}

    def read(path):
        return json.loads(git("show", commit + ":" + path))

    module_root = "docs/modules/"
    modules = read(module_root + "MODULES.json")["modules"]
    bindings = {row["module"]: row for row in read(module_root + "SOURCE_BINDINGS.json")["bindings"]}
    documents = {row["module"]: row for row in read(module_root + "MODULE_DOCS.json")["modules"]}
    cargo = read(module_root + "CARGO_BINDINGS.json")["bindings"]
    all_sources, failures, differences, rows = set(), [], [], []
    projection_failures = []
    for module in modules:
        name = module["id"]
        mapping_path = module_root + name + "/IMPLEMENTATION_MAP.json"
        mapping = read(mapping_path)
        operations = mapping["operations"]
        paths = sorted({operation["sourcePath"] for operation in operations})
        all_sources.update(paths)
        roots = [entry["path"] for entry in module["rootBindings"]]
        missing_roots = [root for root in roots if not any(path.startswith(root + "/") for path in objects)]
        missing_paths = sorted(set(paths + [documents[name]["path"]]) - objects.keys())
        flags = {"modules": module["production_implementation"],
                 "bindings": bindings[name]["production_implementation"],
                 "documents": documents[name]["production_implementation"],
                 "implementation_map": mapping.get("productionImplementation"),
                 "claim_boundary": mapping.get("claimBoundary", {}).get("productionImplementation")}
        # These are two generation chains, not five interchangeable readiness facts.
        projection_checks = {}
        for group, keys in (("registry", ("modules", "bindings", "documents")),
                            ("implementation_map", ("implementation_map", "claim_boundary"))):
            values = [flags[key] for key in keys]
            consistent = all(type(value) is bool for value in values) and len(set(values)) == 1
            projection_checks[group + "_projection_consistent"] = consistent
            if not consistent:
                projection_failures.append({"module": name, "projection": group,
                                            "flags": {key: flags[key] for key in keys}})
        projection_checks["cross_chain_scope_and_provenance_equivalence"] = "not_established"
        if missing_roots or missing_paths:
            failures.append({"module": name, "missing_roots": missing_roots, "missing_paths": missing_paths})
        if len(set(flags.values())) != 1:
            differences.append({"module": name, "flags": flags})
        rows.append({"module": name, "roots": roots, "technical_document": documents[name]["path"],
                     "mapping_path": mapping_path, "mapping_blob": objects[mapping_path]["blob"],
                     "operations": len(operations), "source_paths": paths, "production_flags": flags,
                     "production_status_checks": projection_checks})
    missing_cargo = [row["packagePath"] + "/Cargo.toml" for row in cargo
                     if row["packagePath"] + "/Cargo.toml" not in objects]
    hepta_paths = [path for path in objects if path.startswith("codex-rs/hepta-")]
    crates = sorted({path.split("/")[1] for path in hepta_paths
                     if len(path.split("/")) == 3 and path.endswith("/Cargo.toml")})
    return {"schema": "hepta.cell-system-source-inventory.v1", "commit": commit, "tree": tree,
            "tree_listing_sha256": hashlib.sha256(listing).hexdigest(),
            "tracked_paths": len(objects), "file_types": dict(Counter(o["kind"] for o in objects.values())),
            "extensions": dict(sorted(Counter(PurePosixPath(path).suffix or "<none>" for path in objects).items())),
            "hepta_crates": crates, "hepta_rust_paths": sum(path.endswith(".rs") for path in hepta_paths),
            "module_count": len(modules), "cargo_bindings": len(cargo),
            "operation_count": sum(row["operations"] for row in rows),
            "distinct_operation_source_paths": len(all_sources), "missing_cargo_manifests": missing_cargo,
            "path_failures": failures, "production_flag_differences": differences, "modules": rows,
            "production_status_projection_failures": projection_failures,
            "production_flag_comparison": {
                "raw_flags_and_differences": "observations_only_not_readiness_equivalence",
                "registry_source": "docs/modules/MODULES.json",
                "registry_definition": "docs/readiness/STATUS_MODEL.json#/moduleFacts/production_implementation",
                "registry_projection_generator": "scripts/hepta_module_views.py",
                "map_claim_generator": "scripts/hepta-implementation-maps.py",
                "map_claim_class": "EXECUTION_CLAIMS",
                "cross_chain_scope_and_provenance_equivalence": "not_established"},
            "coverage": "complete tree and every module map; focused implementation review is separate",
            "execution_efficacy_or_production_qualification": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=".")
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    report = inventory(args.repository, args.revision)
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(bool(report["path_failures"] or report["missing_cargo_manifests"]
                    or report["production_status_projection_failures"]))


if __name__ == "__main__":
    raise SystemExit(main())
