"""Select real domain consumers and verify their Cargo path to native link owners."""
from pathlib import Path
import re
import tomllib


def require(condition, message):
    if not condition:
        raise ValueError(message)


def feature_closure(cargo, feature):
    features = cargo.get("features", {})
    require(feature in features, "missing consumer feature: " + feature)
    pending, expanded, values = [feature], set(), set()
    while pending:
        name = pending.pop()
        if name in expanded:
            continue
        expanded.add(name)
        entries = features[name]
        require(isinstance(entries, list) and all(isinstance(x, str) for x in entries),
                "invalid Cargo feature declaration: " + name)
        for entry in entries:
            values.add(entry)
            if entry in features:
                pending.append(entry)
    return values


def select_consumers(repo, rows, link_owners):
    by_site = {owner["path"] + "/build.rs": owner for owner in link_owners.values()}
    selected = {}
    workspace_path = repo / "codex-rs/Cargo.toml"
    workspace = tomllib.loads(workspace_path.read_text()) if workspace_path.exists() else {}
    for row in rows:
        sites = row["production_link_sites"]
        declared = row.get("consumer_packages")
        if declared is None:
            consumers = [by_site[site] for site in sites]
        else:
            require(isinstance(declared, list) and bool(declared) == bool(sites),
                    "consumer packages differ from production role: " + row["module"])
            consumers = declared
        seen = set()
        for consumer in consumers:
            package, relative = consumer["package"], consumer["path"]
            require(isinstance(package, str) and re.fullmatch(r"[a-z0-9-]+", package),
                    "invalid consumer package")
            require(package not in seen, "duplicate consumer package: " + package)
            seen.add(package)
            root = (repo / relative).resolve(strict=True)
            require(root.is_relative_to(repo / "codex-rs") and
                    root.relative_to(repo).as_posix() == relative,
                    "invalid consumer path: " + relative)
            cargo = tomllib.loads((root / "Cargo.toml").read_text())
            require(cargo["package"]["name"] == package, "consumer package identity differs")
            enabled = feature_closure(cargo, "hia-native")
            if relative + "/build.rs" not in sites:
                require(len(sites) == 1, "a bridged domain requires one native link owner")
                owner = by_site[sites[0]]
                dependency = owner["package"]
                declared_dependency = cargo.get("dependencies", {}).get(dependency, {})
                require(isinstance(declared_dependency, dict) and
                        declared_dependency.get("optional") is True,
                        "native bridge must be an optional domain dependency")
                actual_dependency = declared_dependency
                dependency_root = root
                if declared_dependency.get("workspace") is True:
                    actual_dependency = workspace.get("workspace", {}).get(
                        "dependencies", {}).get(dependency, {})
                    dependency_root = repo / "codex-rs"
                require(isinstance(actual_dependency, dict) and
                        actual_dependency.get("package", dependency) == dependency and
                        isinstance(actual_dependency.get("path"), str) and
                        (dependency_root / actual_dependency["path"]).resolve(strict=True) ==
                        (repo / owner["path"]).resolve(strict=True),
                        "native bridge dependency path differs from its link owner")
                link_feature = consumer.get("link_feature", row["module"].replace("_", "-"))
                require("dep:" + dependency in enabled and
                        dependency + "/" + link_feature in enabled,
                        "consumer feature does not enable its native domain module")
                bridge = tomllib.loads((repo / owner["path"] / "Cargo.toml").read_text())
                require("hia-native" in feature_closure(bridge, link_feature),
                        "bridge module feature does not enable native linking")
                guard = "CARGO_FEATURE_" + link_feature.upper().replace("-", "_")
                require(guard in (repo / sites[0]).read_text(),
                        "bridge build does not select the declared domain feature")
            existing = selected.setdefault(package, {"package": package, "path": relative,
                                                      "modules": []})
            require(existing["path"] == relative, "consumer has multiple source paths")
            existing["modules"].append(row["module"])
    for consumer in selected.values():
        consumer["modules"] = sorted(set(consumer["modules"]))
    require(selected, "manifest has no real production consumers")
    return [selected[name] for name in sorted(selected)]
