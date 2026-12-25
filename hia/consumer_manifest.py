"""Select real consumers and verify each declared Cargo route to a native owner."""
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


def package_source(repo, declaration):
    package, relative = declaration["package"], declaration["path"]
    require(isinstance(package, str) and re.fullmatch(r"[a-z0-9-]+", package),
            "invalid consumer package")
    require(isinstance(relative, str), "invalid consumer path")
    root = (repo / relative).resolve(strict=True)
    require(root.is_relative_to(repo / "codex-rs") and
            root.relative_to(repo).as_posix() == relative, "invalid consumer path: " + relative)
    cargo = tomllib.loads((root / "Cargo.toml").read_text())
    require(cargo["package"]["name"] == package, "consumer package identity differs")
    feature_closure(cargo, "hia-native")
    return root, cargo


def dependency_edge(repo, workspace, source, target, target_feature, *, bridge):
    root, cargo = package_source(repo, source)
    dependency = target["package"]
    declared = cargo.get("dependencies", {}).get(dependency, {})
    require(isinstance(declared, dict) and declared, "missing native route dependency: " + dependency)
    if bridge:
        require(declared.get("optional") is True,
                "native bridge must be an optional domain dependency")
    actual, dependency_root = declared, root
    if declared.get("workspace") is True:
        actual = workspace.get("workspace", {}).get("dependencies", {}).get(dependency, {})
        dependency_root = repo / "codex-rs"
    require(isinstance(actual, dict) and actual.get("package", dependency) == dependency and
            isinstance(actual.get("path"), str) and
            (dependency_root / actual["path"]).resolve(strict=True) ==
            (repo / target["path"]).resolve(strict=True),
            "native dependency path differs from its declared route")
    enabled = feature_closure(cargo, "hia-native")
    require(dependency + "/" + target_feature in enabled,
            "consumer feature does not enable its native domain module: " + dependency)
    if declared.get("optional") is True:
        require("dep:" + dependency in enabled,
                "consumer feature does not activate its optional route dependency")


def native_route(repo, workspace, consumer, owner, row):
    via = consumer.get("via", [])
    require(isinstance(via, list) and all(isinstance(item, dict) for item in via),
            "invalid consumer route")
    chain = [consumer, *via, owner]
    names = [item["package"] for item in chain]
    paths = [item["path"] for item in chain]
    require(len(names) == len(set(names)) and len(paths) == len(set(paths)),
            "cyclic or duplicate consumer route")
    for declaration in chain:
        package_source(repo, declaration)
    link_feature = consumer.get("link_feature", row["module"].replace("_", "-"))
    require(isinstance(link_feature, str) and re.fullmatch(r"[a-z0-9-]+", link_feature),
            "invalid native link feature")
    for index, (source, target) in enumerate(zip(chain, chain[1:])):
        final = index == len(chain) - 2
        dependency_edge(repo, workspace, source, target,
                        link_feature if final else "hia-native", bridge=final)
    bridge = tomllib.loads((repo / owner["path"] / "Cargo.toml").read_text())
    require("hia-native" in feature_closure(bridge, link_feature),
            "bridge module feature does not enable native linking")
    guard = "CARGO_FEATURE_" + link_feature.upper().replace("-", "_")
    require(guard in (repo / owner["path"] / "build.rs").read_text(),
            "bridge build does not select the declared domain feature")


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
            package_source(repo, consumer)
            require(package not in seen, "duplicate consumer package: " + package)
            seen.add(package)
            explicit_site = consumer.get("link_site")
            if explicit_site is not None:
                require(isinstance(explicit_site, str) and explicit_site in sites,
                        "consumer link site is not a declared native owner")
            if relative + "/build.rs" not in sites:
                require(explicit_site is not None or len(sites) == 1,
                        "a bridged domain requires one native link owner or an explicit link site")
                site = explicit_site if explicit_site is not None else sites[0]
                native_route(repo, workspace, consumer, by_site[site], row)
            else:
                require(explicit_site is None or explicit_site == relative + "/build.rs",
                        "a direct consumer must name its own native link site")
                require(not consumer.get("via"), "a native link owner cannot have a routed consumer")
            existing = selected.setdefault(package, {"package": package, "path": relative,
                                                      "modules": []})
            require(existing["path"] == relative, "consumer has multiple source paths")
            existing["modules"].append(row["module"])
    for consumer in selected.values():
        consumer["modules"] = sorted(set(consumer["modules"]))
    require(selected, "manifest has no real production consumers")
    return [selected[name] for name in sorted(selected)]
