"""Select real consumers and verify each declared Cargo route to a native owner."""

import hashlib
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
        require(
            isinstance(entries, list) and all(isinstance(x, str) for x in entries),
            "invalid Cargo feature declaration: " + name,
        )
        for entry in entries:
            values.add(entry)
            if entry in features:
                pending.append(entry)
    return values


def package_source(repo, declaration):
    package, relative = declaration["package"], declaration["path"]
    require(
        isinstance(package, str) and re.fullmatch(r"[a-z0-9-]+", package),
        "invalid consumer package",
    )
    require(isinstance(relative, str), "invalid consumer path")
    root = (repo / relative).resolve(strict=True)
    require(
        root.is_relative_to(repo / "codex-rs")
        and root.relative_to(repo).as_posix() == relative,
        "invalid consumer path: " + relative,
    )
    cargo = tomllib.loads((root / "Cargo.toml").read_text())
    require(cargo["package"]["name"] == package, "consumer package identity differs")
    feature_closure(cargo, "hia-native")
    return root, cargo


def dependency_edge(
    repo,
    workspace,
    source,
    target,
    target_feature,
    *,
    bridge,
    source_feature="hia-native",
):
    root, cargo = package_source(repo, source)
    dependency = target["package"]
    declared = cargo.get("dependencies", {}).get(dependency, {})
    require(
        isinstance(declared, dict) and declared,
        "missing native route dependency: " + dependency,
    )
    if bridge:
        require(
            declared.get("optional") is True,
            "native bridge must be an optional domain dependency",
        )
    actual, dependency_root = declared, root
    if declared.get("workspace") is True:
        actual = (
            workspace.get("workspace", {}).get("dependencies", {}).get(dependency, {})
        )
        dependency_root = repo / "codex-rs"
    require(
        isinstance(actual, dict)
        and actual.get("package", dependency) == dependency
        and isinstance(actual.get("path"), str)
        and (dependency_root / actual["path"]).resolve(strict=True)
        == (repo / target["path"]).resolve(strict=True),
        "native dependency path differs from its declared route",
    )
    enabled = feature_closure(cargo, source_feature)
    require(
        dependency + "/" + target_feature in enabled,
        "consumer feature does not enable its native domain module: " + dependency,
    )
    if declared.get("optional") is True:
        require(
            "dep:" + dependency in enabled,
            "consumer feature does not activate its optional route dependency",
        )


DIRECT_UTILITY_ROUTE = "direct-utility-owner-v1"
OPTIONAL_BRIDGE_ROUTE = "optional-domain-bridge-v1"
DIRECT_UTILITY_BUILDER_SHA256 = (
    "14c86695afacc5b2698738c206e3a4b5e069da525c378aa76b76700d39eeb48b"
)


def direct_utility_route(repo, workspace, consumer, owner, row):
    require(
        "via" not in consumer and "link_feature" not in consumer,
        "direct utility route cannot declare intermediates or a link feature",
    )
    require(
        consumer["package"] != owner["package"] and consumer["path"] != owner["path"],
        "direct utility route requires a distinct consumer and owner",
    )
    root, cargo = package_source(repo, consumer)
    owner_root, _ = package_source(repo, owner)
    dependency = owner["package"]
    declared = cargo.get("dependencies", {}).get(dependency, {})
    require(
        isinstance(declared, dict)
        and declared
        and declared.get("optional", False) is False,
        "direct utility dependency must be non-optional",
    )
    actual = declared
    if declared.get("workspace") is True:
        actual = (
            workspace.get("workspace", {}).get("dependencies", {}).get(dependency, {})
        )
    require(
        isinstance(actual, dict) and actual and actual.get("optional", False) is False,
        "direct utility workspace dependency must be non-optional",
    )
    dependency_edge(repo, workspace, consumer, owner, "hia-native", bridge=False)
    require(
        row["production_link_sites"] == [owner["path"] + "/build.rs"],
        "direct utility requires its exact native owner link site",
    )
    build_path = owner_root / "build.rs"
    require(
        build_path.is_file() and not build_path.is_symlink(),
        "direct utility build script must be a regular file",
    )
    include = "../" * len(owner_root.relative_to(repo).parts) + "hia/cargo_build.rs"
    calls = r'(?:\s*link_native\("[a-z0-9_]+"\);)+'
    shape = (
        r'\s*include!\("'
        + re.escape(include)
        + r'"\);\s*fn main\(\) \{'
        + calls
        + r"\s*\}\s*"
    )
    build = build_path.read_text()
    require(
        re.fullmatch(shape, build) is not None,
        "direct utility build must contain only its canonical include and literal link calls",
    )
    modules = re.findall(r'link_native\("([a-z0-9_]+)"\);', build)
    require(
        len(modules) == len(set(modules)) and row["module"] in modules,
        "direct utility build does not link the declared module exactly once",
    )
    shared_root = repo / "hia"
    shared = shared_root / "cargo_build.rs"
    require(
        not shared_root.is_symlink()
        and shared.is_file()
        and not shared.is_symlink()
        and (owner_root / include).resolve(strict=True) == shared.resolve(strict=True),
        "direct utility shared builder path differs",
    )
    require(
        hashlib.sha256(shared.read_bytes()).hexdigest()
        == DIRECT_UTILITY_BUILDER_SHA256,
        "direct utility shared builder identity differs",
    )


# BEGIN EXACT GAUSSIAN OWNED CONSUMER ROUTE
GAUSSIAN_OWNED_ROUTE = "gaussian-pairwise-owned-opt-in-v1"
GAUSSIAN_CONSUMER = {
    "package": "codex-hepta-neuron",
    "path": "codex-rs/hepta-neuron",
    "route_kind": GAUSSIAN_OWNED_ROUTE,
    "feature": "gaussian-pairwise-native",
    "link_feature": "gaussian-pairwise-frame",
}

GAUSSIAN_CONSUMERS = {
    "gaussian_pairwise_frame": GAUSSIAN_CONSUMER,
    "gaussian_pairwise_forecast": {
        "package": "codex-hepta-neuron",
        "path": "codex-rs/hepta-neuron",
        "route_kind": GAUSSIAN_OWNED_ROUTE,
        "feature": "gaussian-pairwise-forecast-native",
        "link_feature": "gaussian-pairwise-forecast",
    },
}


def gaussian_owned_route(repo, workspace, consumer, owner, row):
    require(
        row["module"] in GAUSSIAN_CONSUMERS
        and consumer == GAUSSIAN_CONSUMERS[row["module"]],
        "Gaussian consumer must use its exact independent opt-in route",
    )
    require(
        owner["package"] == "codex-utils-hia-native"
        and owner["path"] == "codex-rs/utils/hia-native",
        "Gaussian owned route has an unexpected bridge",
    )
    require(
        row["entry_profile"] == "borrowed-buffers-u32-v1"
        and row["role"] == "current_opt_in_production"
        and row["production_link_sites"] == ["codex-rs/utils/hia-native/build.rs"]
        and row["allocator_profile"] == "libc-calloc-free-v1",
        "Gaussian owned role and profile differ",
    )
    import json

    lock = json.loads((repo / "hia/toolchain.json").read_bytes())
    require(
        lock["modules"].count(row["module"]) == 1
        and lock.get("gaussian_pairwise_allocator_profile") == "libc-calloc-free-v1"
        and lock.get("entry_profiles", {}).get(row["module"]) == row["entry_profile"],
        "Gaussian owned lock and role differ",
    )
    _, cargo = package_source(repo, consumer)
    bridge_root, bridge = package_source(repo, owner)
    linked_feature = "codex-utils-hia-native/" + consumer["link_feature"]
    expected = {"dep:codex-utils-hia-native", linked_feature}
    require(
        feature_closure(cargo, consumer["feature"]) == expected,
        "Gaussian opt-in must enable exactly its optional native dependency",
    )
    native = feature_closure(cargo, "hia-native")
    defaults = feature_closure(cargo, "default")
    require(
        not expected.intersection(defaults) and linked_feature not in native,
        "Gaussian local profile must remain separate from default and ordinary native dispatch",
    )
    dependency_edge(
        repo,
        workspace,
        consumer,
        owner,
        consumer["link_feature"],
        bridge=True,
        source_feature=consumer["feature"],
    )
    require(
        bridge["features"][consumer["link_feature"]] == ["hia-native"],
        "Gaussian bridge feature must enable exactly native linking",
    )
    require(
        all(
            spec["link_feature"] not in feature_closure(bridge, "default")
            and spec["link_feature"] not in feature_closure(bridge, "hia-native")
            for spec in GAUSSIAN_CONSUMERS.values()
        ),
        "Gaussian bridge opt-in must remain separate from default and ordinary native linking",
    )
    build = (bridge_root / "build.rs").read_text()
    prelude = (
        'include!("../../../hia/cargo_build.rs");\n'
        'include!("../../../hia/cargo_fd_build.rs");\n'
        'include!("../../../hia/cargo_sqlite_durable_session_v6.rs");\n'
        'include!("../../../hia/cargo_sqlite_owned_resource_v7.rs");\n\n'
    )
    comment = (
        "// Keep the helper in every compiled build-script source closure. Cargo controls\n"
        "// whether its checked archive is linked through the feature environment below.\n"
    )
    helper_names = {
        "gaussian_pairwise_frame": "gaussian_owned",
        "gaussian_pairwise_forecast": "gaussian_forecast_owned",
    }
    declarations = [
        "mod "
        + helper_name
        + " {\n"
        + '    include!("../../../hia/cargo_owned_build.rs");\n'
        + "}\n"
        for helper_name in helper_names.values()
    ]
    require(
        build.startswith(
            prelude
            + comment
            + "\n".join(declarations)
            + "\nfn main() -> Result<(), Box<dyn std::error::Error>> {\n"
        )
        and build.count('include!("../../../hia/cargo_owned_build.rs");')
        == len(helper_names),
        "Gaussian bridge lacks its exact cfg contract: unconditional owned helper includes",
    )
    for module, helper_name in helper_names.items():
        feature = "CARGO_FEATURE_" + GAUSSIAN_CONSUMERS[module][
            "link_feature"
        ].upper().replace("-", "_")
        call = (
            '    if std::env::var_os("'
            + feature
            + '").is_some() {\n'
            + "        "
            + helper_name
            + '::link_owned_native("'
            + module
            + '");\n'
            + "    }\n"
        )
        require(
            build.count(call) == 1
            and build.count("mod " + helper_name + " {") == 1
            and build.count(helper_name + "::link_owned_native(") == 1
            and build.count(feature) == 1,
            "Gaussian bridge lacks its exact cfg contract: unique Cargo feature-gated calls",
        )
    helper = repo / "hia/cargo_owned_build.rs"
    require(
        helper.is_file()
        and not helper.is_symlink()
        and (bridge_root / "../../../hia/cargo_owned_build.rs").resolve(strict=True)
        == helper.resolve(strict=True),
        "Gaussian owned helper path differs",
    )


def selected_native_command(owner, native, command):
    """Apply only the separately admitted Gaussian opt-in to complete commands."""
    extras = owner.get("additional_native_features")
    if extras is None:
        return command
    expected = sorted(
        spec["feature"]
        for module, spec in GAUSSIAN_CONSUMERS.items()
        if module in owner["modules"]
    )
    require(
        owner["package"] == "codex-hepta-neuron"
        and owner["path"] == "codex-rs/hepta-neuron"
        and expected
        and all(
            owner["modules"].count(module) == 1
            for module in GAUSSIAN_CONSUMERS
            if module in owner["modules"]
        )
        and type(extras) is list
        and extras == expected,
        "unexpected additional native consumer feature",
    )
    if not native:
        return command
    require(
        type(command) is list and command.count("--features") == 1,
        "Gaussian complete command must retain one original feature option",
    )
    index = command.index("--features") + 1
    require(
        index < len(command) and command[index] == "codex-hepta-neuron/hia-native",
        "Gaussian opt-in cannot replace or widen the original native feature set",
    )
    result = command[:]
    result[index] += "".join(",codex-hepta-neuron/" + feature for feature in extras)
    return result


# END EXACT GAUSSIAN OWNED CONSUMER ROUTE


def native_route(repo, workspace, consumer, owner, row):
    kind = consumer.get("route_kind", OPTIONAL_BRIDGE_ROUTE)
    if kind == GAUSSIAN_OWNED_ROUTE:
        return gaussian_owned_route(repo, workspace, consumer, owner, row)
    if kind == DIRECT_UTILITY_ROUTE:
        return direct_utility_route(repo, workspace, consumer, owner, row)
    require(kind == OPTIONAL_BRIDGE_ROUTE, "unknown native consumer route kind")
    via = consumer.get("via", [])
    require(
        isinstance(via, list) and all(isinstance(item, dict) for item in via),
        "invalid consumer route",
    )
    chain = [consumer, *via, owner]
    names = [item["package"] for item in chain]
    paths = [item["path"] for item in chain]
    require(
        len(names) == len(set(names)) and len(paths) == len(set(paths)),
        "cyclic or duplicate consumer route",
    )
    for declaration in chain:
        package_source(repo, declaration)
    link_feature = consumer.get("link_feature", row["module"].replace("_", "-"))
    require(
        isinstance(link_feature, str) and re.fullmatch(r"[a-z0-9-]+", link_feature),
        "invalid native link feature",
    )
    for index, (source, target) in enumerate(zip(chain, chain[1:])):
        final = index == len(chain) - 2
        dependency_edge(
            repo,
            workspace,
            source,
            target,
            link_feature if final else "hia-native",
            bridge=final,
        )
    bridge = tomllib.loads((repo / owner["path"] / "Cargo.toml").read_text())
    require(
        "hia-native" in feature_closure(bridge, link_feature),
        "bridge module feature does not enable native linking",
    )
    guard = "CARGO_FEATURE_" + link_feature.upper().replace("-", "_")
    require(
        guard in (repo / owner["path"] / "build.rs").read_text(),
        "bridge build does not select the declared domain feature",
    )


def oracle_routes(repo, workspace, row, by_site):
    sites = row.get("oracle_link_sites", [])
    consumers = row.get("oracle_consumer_packages", [])
    require(
        isinstance(sites, list) and len(sites) == len(set(sites)),
        "invalid oracle link sites",
    )
    require(
        isinstance(consumers, list) and bool(consumers) == bool(sites),
        "oracle consumers differ from oracle link sites",
    )
    if not sites:
        return
    require(
        row["role"] == "retained_oracle_only"
        and not row["production_link_sites"]
        and row.get("production_protocol_superseded") is True
        and isinstance(row.get("replacement"), str),
        "oracle links require a superseded non-production module",
    )
    require(
        len(sites) == 1 and sites[0] in by_site,
        "oracle route requires one declared native bridge",
    )
    owner = by_site[sites[0]]
    seen = set()
    for consumer in consumers:
        require(
            isinstance(consumer, dict)
            and set(consumer) == {"package", "path", "feature", "link_feature"},
            "invalid oracle consumer declaration",
        )
        require(
            consumer["feature"] == "hia-oracle-components",
            "oracle consumer must use its explicit qualification feature",
        )
        require(consumer["package"] not in seen, "duplicate oracle consumer")
        seen.add(consumer["package"])
        _, cargo = package_source(repo, consumer)
        link_feature = consumer["link_feature"]
        require(
            link_feature == row["module"].replace("_", "-"),
            "oracle bridge feature differs from module",
        )
        route = owner["package"] + "/" + link_feature
        require(
            route not in feature_closure(cargo, "hia-native"),
            "retired oracle is enabled by the production feature",
        )
        dependency_edge(
            repo,
            workspace,
            consumer,
            owner,
            link_feature,
            bridge=True,
            source_feature=consumer["feature"],
        )
        bridge = tomllib.loads((repo / owner["path"] / "Cargo.toml").read_text())
        require(
            "hia-native" in feature_closure(bridge, link_feature),
            "oracle bridge feature does not enable native linking",
        )
        guard = "CARGO_FEATURE_" + link_feature.upper().replace("-", "_")
        require(
            guard in (repo / owner["path"] / "build.rs").read_text(),
            "oracle bridge does not select its declared feature",
        )


def select_consumers(repo, rows, link_owners):
    by_site = {owner["path"] + "/build.rs": owner for owner in link_owners.values()}
    selected = {}
    workspace_path = repo / "codex-rs/Cargo.toml"
    workspace = (
        tomllib.loads(workspace_path.read_text()) if workspace_path.exists() else {}
    )
    for row in rows:
        oracle_routes(repo, workspace, row, by_site)
        sites = row["production_link_sites"]
        declared = row.get("consumer_packages")
        if declared is None:
            consumers = [by_site[site] for site in sites]
        else:
            require(
                isinstance(declared, list) and bool(declared) == bool(sites),
                "consumer packages differ from production role: " + row["module"],
            )
            consumers = declared
        seen = set()
        for consumer in consumers:
            kind = consumer.get("route_kind", OPTIONAL_BRIDGE_ROUTE)
            require(
                kind
                in (OPTIONAL_BRIDGE_ROUTE, DIRECT_UTILITY_ROUTE, GAUSSIAN_OWNED_ROUTE),
                "unknown native consumer route kind",
            )
            package, relative = consumer["package"], consumer["path"]
            package_source(repo, consumer)
            require(package not in seen, "duplicate consumer package: " + package)
            seen.add(package)
            explicit_site = consumer.get("link_site")
            if explicit_site is not None:
                require(
                    isinstance(explicit_site, str) and explicit_site in sites,
                    "consumer link site is not a declared native owner",
                )
            if relative + "/build.rs" not in sites:
                require(
                    explicit_site is not None or len(sites) == 1,
                    "a bridged domain requires one native link owner or an explicit link site",
                )
                site = explicit_site if explicit_site is not None else sites[0]
                native_route(repo, workspace, consumer, by_site[site], row)
            else:
                require(
                    explicit_site is None or explicit_site == relative + "/build.rs",
                    "a direct consumer must name its own native link site",
                )
                require(
                    not consumer.get("via"),
                    "a native link owner cannot have a routed consumer",
                )
                require(
                    "route_kind" not in consumer,
                    "a native link owner cannot declare a routed consumer kind",
                )
            existing = selected.setdefault(
                package, {"package": package, "path": relative, "modules": []}
            )
            require(existing["path"] == relative, "consumer has multiple source paths")
            existing["modules"].append(row["module"])
            if kind == GAUSSIAN_OWNED_ROUTE:
                extras = existing.setdefault("additional_native_features", [])
                require(
                    consumer["feature"] not in extras,
                    "duplicate Gaussian opt-in declaration",
                )
                extras.append(consumer["feature"])
    for consumer in selected.values():
        consumer["modules"] = sorted(set(consumer["modules"]))
        if "additional_native_features" in consumer:
            consumer["additional_native_features"].sort()
    require(selected, "manifest has no real production consumers")
    return [selected[name] for name in sorted(selected)]
