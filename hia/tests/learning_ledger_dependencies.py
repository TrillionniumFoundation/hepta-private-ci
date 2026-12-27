"""Freeze Cargo's resolved package edges and their exact emitted library units."""

import hashlib
import json
from pathlib import Path
import re
import tomllib

from learning_ledger_support import copy_frozen, digest_file, require, save


def freeze(cargo_log, metadata_path, source, target, output):
    root_features = {"codex_hepta_types": []}
    source, target, output = map(Path, (source, target, output))
    output.mkdir(exist_ok=False)
    cargo_raw, metadata_raw = Path(cargo_log).read_bytes(), Path(metadata_path).read_bytes()
    rows = [json.loads(line) for line in cargo_raw.splitlines()]
    require(cargo_raw.endswith(b"\n") and rows[-1] == {"reason": "build-finished", "success": True}
            and sum(row.get("reason") == "build-finished" for row in rows) == 1,
            "the original Learning Ledger Types producer must have one successful terminal record")
    metadata = json.loads(metadata_raw)
    require(metadata["version"] == 1 and Path(metadata["workspace_root"]) == source / "codex-rs"
            and Path(metadata["target_directory"]) == target, "resolved metadata belongs to another checkout or target")
    packages = {row["id"]: row for row in metadata["packages"]}
    nodes = {row["id"]: row for row in metadata["resolve"]["nodes"]}
    require(len(packages) == len(metadata["packages"]) and len(nodes) == len(metadata["resolve"]["nodes"]),
            "ambiguous resolved package IDs")
    snapshots = {}

    def snapshot(path, relative, expected=None):
        path = Path(path)
        if path not in snapshots:
            require(sum(row["bytes"] for row in snapshots.values()) + path.stat().st_size <= 512 * 1024**2,
                    "actual frozen dependency bytes exceed the prepared 512 MiB limit")
            snapshots[path] = copy_frozen(path, output / relative)
        require(expected is None or snapshots[path]["sha256"] == hashlib.sha256(expected).hexdigest(),
                "parsed bytes differ from their independent frozen copy: " + str(path))

    snapshot(cargo_log, Path("original-cargo-messages.jsonl"), cargo_raw)
    snapshot(metadata_path, Path("original-cargo-metadata.json"), metadata_raw)
    units, aliases, roots = {}, {}, {}
    for row in rows:
        if (row.get("reason") != "compiler-artifact" or row["profile"]["test"]
                or row["target"]["kind"] not in (["lib"], ["rlib"], ["proc-macro"])):
            continue
        name = row["target"]["name"]
        package = packages[row["package_id"]]
        require(Path(row["manifest_path"]) == Path(package["manifest_path"]), "emitted manifest differs from resolved package")
        targets = [item for item in package["targets"] if item["name"] == name and item["kind"] == row["target"]["kind"]]
        require(len(targets) == 1 and all(targets[0][key] == row["target"][key]
                                        for key in ("name", "kind", "crate_types", "src_path", "edition")),
                "emitted target differs from the resolved package")
        paths = list(map(Path, row["filenames"]))
        if row["target"]["kind"] == ["proc-macro"]:
            products = [path for path in paths if path.suffix == ".so"]
            require(len(products) == 1, "ambiguous procedural macro artifact")
            library = products[0]
        else:
            exact = [path for path in paths if path.suffix == ".rmeta"]
            products = [path for path in paths if path.suffix == ".rlib"]
            require(len(exact) == len(products) == 1, "ambiguous library metadata or alias")
            require(exact[0].parent == target / "debug/deps", "exact metadata is outside the selected target")
            library = exact[0].with_suffix(".rlib")
            alias = products[0]
            require(alias.parent in (target / "debug", target / "debug/deps")
                    and digest_file(alias) == digest_file(library), "emitted alias differs from exact library unit")
            aliases[library] = alias
        require(library.parent == target / "debug/deps"
                and re.fullmatch("lib" + re.escape(name) + r"-[0-9a-f]{16}\.(?:rlib|so)", library.name),
                "exact emitted library path differs")
        key = (name, library)
        require(key not in units or units[key] == row, "conflicting emitted compilation units")
        units[key] = row
        if name in root_features:
            require(name not in roots, "ambiguous requested root compilation unit")
            owner = source / "codex-rs" / name.removeprefix("codex_").replace("_", "-")
            require(Path(row["manifest_path"]) == owner / "Cargo.toml"
                    and Path(row["target"]["src_path"]) == owner / "src/lib.rs"
                    and row["features"] == root_features[name], "original root source or features differ")
            require(row["profile"] == {"debug_assertions": True, "debuginfo": 1,
                                             "opt_level": "0", "overflow_checks": True, "test": False},
                    "Learning Ledger Types original Cargo profile differs")
            roots[name] = library
    require(set(roots) == set(root_features), "missing original dependency root")
    selected, edges, build_edges, manifests = {}, [], [], {}

    def freeze_manifest(row):
        path = Path(row["manifest_path"])
        if path not in manifests:
            raw = path.read_bytes()
            parsed = tomllib.loads(raw.decode())
            package = packages[row["package_id"]]
            require(parsed["package"]["name"] == package["name"], "actual package manifest name differs")
            version = parsed["package"]["version"]
            if isinstance(version, str):
                require(version == package["version"], "actual package manifest version differs")
            else:
                require(version == {"workspace": True}, "unknown inherited package version")
                workspace = source / "codex-rs/Cargo.toml"
                workspace_raw = workspace.read_bytes()
                require(tomllib.loads(workspace_raw.decode())["workspace"]["package"]["version"] == package["version"],
                        "inherited package version differs")
                snapshot(workspace, Path("manifests/workspace.Cargo.toml"), workspace_raw)
            relative = Path("manifests") / (hashlib.sha256(str(path).encode()).hexdigest() + ".toml")
            snapshot(path, relative, raw)
            manifests[path] = {"package_id": row["package_id"], "sha256": hashlib.sha256(raw).hexdigest()}

    def fingerprint(name, library):
        suffix = library.stem.rsplit("-", 1)[1]
        paths = list((target / "debug/.fingerprint").glob("*-" + suffix + "/lib-" + name + ".json"))
        require(len(paths) == 1, "ambiguous exact fingerprint")
        path = paths[0]
        raw, stamp = path.read_bytes(), path.with_suffix("").read_bytes()
        require(re.fullmatch(rb"[0-9a-f]{16}", stamp), "incomplete fingerprint marker")
        return path, raw, stamp, json.loads(raw)

    def visit(name, library, parent=None, expected_edge=None):
        key = (name, library)
        row = units[key]
        path, raw, stamp, data = fingerprint(name, library)
        require(sorted(json.loads(data["features"])) == sorted(row["features"]),
                "fingerprint features differ from actual emitted unit")
        if parent is not None:
            require(int.from_bytes(bytes.fromhex(stamp.decode()), "little") == expected_edge[3]
                    and data["rustc"] == parent["rustc"] and data["compile_kind"] == parent["compile_kind"],
                    "fingerprint edge/compiler/target differs")
        snapshot(path, path.relative_to(target / "debug"), raw)
        snapshot(path.with_suffix(""), path.with_suffix("").relative_to(target / "debug"), stamp)
        if key in selected:
            return
        freeze_manifest(row)
        package = packages[row["package_id"]]
        selected[key] = {"cargo": row, "fingerprint": str(path), "fingerprint_data": data, "marker": stamp.decode(),
                         "resolved_package": {field: package[field] for field in
                                              ("id", "name", "version", "source", "manifest_path")}}
        artifact_paths = {library, *map(Path, row["filenames"])}
        if library in aliases:
            artifact_paths.add(aliases[library])
        for artifact in sorted(artifact_paths):
            require(artifact.suffix in (".rlib", ".rmeta", ".so")
                    and artifact.parent in (target / "debug", target / "debug/deps"), "unexpected artifact extent")
            snapshot(artifact, artifact.relative_to(target / "debug"))
        node = nodes[row["package_id"]]
        for edge in data["deps"]:
            alias = edge[1]
            if alias == "build_script_build":
                build_edges.append({"parent": str(library), "edge": edge,
                                    "scope": "Build-time input; completed emitted libraries carry the objects consumed by direct rustc."})
                continue
            resolved = [item for item in node["deps"] if item["name"].replace("-", "_") == alias.replace("-", "_")
                        and any(kind["kind"] is None for kind in item["dep_kinds"])]
            declarations = [item for item in package["dependencies"] if item["kind"] is None
                            and (item["rename"] or item["name"]).replace("-", "_") == alias.replace("-", "_")]
            require(resolved and declarations, "normal dependency alias lacks a resolved declaration: " + alias)
            allowed = {item["pkg"] for item in resolved}
            # Cargo's resolved package ID carries its exact version and source,
            # including legitimate workspace patch/replace choices. Keep every
            # target-conditioned normal edge and select only by the actual unit.
            require(all(any(packages[package_id]["name"] == definition["name"]
                            and (definition.get("path") is None
                                 or Path(packages[package_id]["manifest_path"]).parent.resolve()
                                 == Path(definition["path"]).resolve())
                            for definition in declarations) for package_id in allowed),
                    "resolved alias package/path differs from its declaration")
            matches = []
            for (child_name, child_library), child_row in units.items():
                if child_row["package_id"] not in allowed:
                    continue
                _, _, child_stamp, child_data = fingerprint(child_name, child_library)
                if int.from_bytes(bytes.fromhex(child_stamp.decode()), "little") != edge[3]:
                    continue
                require(child_data["rustc"] == data["rustc"] and child_data["compile_kind"] == data["compile_kind"]
                        and sorted(json.loads(child_data["features"])) == sorted(child_row["features"]),
                        "resolved child compiler/target/features differ")
                matches.append((child_name, child_library))
            require(len(matches) == 1, "resolved emitted dependency unit is missing or ambiguous: " + alias)
            child_name, child_library = matches[0]
            edges.append({"parent": str(library), "edge": edge, "alias": alias,
                          "declarations": declarations, "resolved_options": resolved,
                          "selected_package_id": units[matches[0]]["package_id"],
                          "selected_target": child_name, "selected": str(child_library)})
            visit(child_name, child_library, data, edge)

    for name, library in roots.items():
        visit(name, library)
    require(all(digest_file(path) == row["sha256"] for path, row in snapshots.items()),
            "dependency input changed before the complete freeze")
    types = [(name, library) for name, library in selected if name == "codex_hepta_types"]
    require(len(types) == 1, "Learning Ledger Types graph must resolve exactly one actual types compilation unit")
    types_name, types_library = types[0]
    types_row = selected[types[0]]["cargo"]
    require(Path(types_row["manifest_path"]) == source / "codex-rs/hepta-types/Cargo.toml"
            and Path(types_row["target"]["src_path"]) == source / "codex-rs/hepta-types/src/lib.rs"
            and types_row["features"] == [],
            "types source or actual feature closure differs")
    require(not any(name == "codex_utils_hia_native" for name, _ in selected),
            "original default oracle must not link the candidate HIA bridge")
    roots[types_name] = types_library
    sha2_units = [(name, library) for name, library in selected if name == "sha2"]
    require(len(sha2_units) == 1, "original graph must resolve one actual SHA2 unit")
    sha2_name, sha2_library = sha2_units[0]
    sha2_row = selected[sha2_units[0]]
    require(sha2_row["cargo"]["features"] == ["asm", "default", "sha2-asm", "std"]
            and sha2_row["resolved_package"]["id"] == "registry+https://github.com/rust-lang/crates.io-index#sha2@0.10.9"
            and sha2_row["resolved_package"]["version"] == "0.10.9"
            and sha2_row["resolved_package"]["source"] == "registry+https://github.com/rust-lang/crates.io-index"
            and manifests[Path(sha2_row["cargo"]["manifest_path"])]["sha256"]
                == "f5b86209df69360114aaee67a66c3fcd31d8c840b8f34b9ad383aacd63cd15da",
            "actual SHA2 version/source/features/manifest differ from the retained original producer")
    roots[sha2_name] = sha2_library
    build_outputs = [row for row in rows if row.get("reason") == "build-script-executed"
                     and row["package_id"] in {item["cargo"]["package_id"] for item in selected.values()}]
    report = {"schema": "codex.hia.learning-ledger-original-dependency-freeze.v1", "passed": True,
              "root_selection": "one actual Types dependency-producer unit without default features; real SHA2 selected through resolved fingerprints",
              "original_cargo_parent_product_qualification": False,
              "source_build_script_outputs": build_outputs,
              "native_link_search_paths_added_to_direct_rustc": [],
              "build_time_scope": "Freeze emitted rlibs/rmeta/proc-macros and their resolution/fingerprint closure. "
                                  "These are completed units, not a claim to reproduce their Cargo builds. "
                                  "Only bundled native objects may be consumed. An unresolved direct link is a failure; "
                                  "the runner does not add mutable native search paths or invoke Cargo.",
              "source": str(source), "target": str(target), "source_cargo_build_success": True,
              "cargo_messages_sha256": hashlib.sha256(cargo_raw).hexdigest(),
              "cargo_metadata_sha256": hashlib.sha256(metadata_raw).hexdigest(),
              "roots": {name: str(output / "deps" / library.name) for name, library in roots.items()},
              "units": list(selected.values()), "edges": edges, "build_time_edges": build_edges,
              "manifests": {str(path): row for path, row in manifests.items()},
              "files": list(snapshots.values()), "artifact_bytes": sum(row["bytes"] for row in snapshots.values())}
    save(output / "report.json", report)
    return report
