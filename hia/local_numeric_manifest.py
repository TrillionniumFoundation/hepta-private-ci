"""Bind the separate Gaussian numeric profile without adding a product owner."""
import hashlib
import re
import tomllib

from consumer_manifest import dependency_edge, feature_closure, package_source, require
from build import module_toolchains

MODULE = "gaussian_pairwise_frame"
ROLE = "local_numeric_qualification"
CONSUMER = {"package": "codex-hepta-neuron", "path": "codex-rs/hepta-neuron",
            "feature": "gaussian-pairwise-native", "link_feature": "gaussian-pairwise-frame"}
OWNER = {"package": "codex-utils-hia-native", "path": "codex-rs/utils/hia-native"}
SITE = OWNER["path"] + "/build.rs"
HELPER = "gaussian_owned::link_owned_native"
PROFILE = "libc-calloc-free-v1"
FIELDS = {"qualification_link_sites", "qualification_consumer_packages",
          "qualification_link_helper", "qualification_sources"}
SOURCES = {
    "hia/build.py", "hia/cargo_build.rs", "hia/cargo_owned_build.rs",
    "hia/cargo_owned_object.rs", "hia/owned_allocator_backend.py",
    "hia/toolchain.json", "hia/gaussian_pairwise_toolchain.json",
    "hia/gaussian_pairwise_frame.hepta",
    OWNER["path"] + "/Cargo.toml", SITE,
    OWNER["path"] + "/src/lib.rs",
    OWNER["path"] + "/src/gaussian_pairwise_frame.rs",
    CONSUMER["path"] + "/Cargo.toml",
    CONSUMER["path"] + "/src/lib.rs",
    CONSUMER["path"] + "/src/gaussian_pairwise_frame.rs",
    CONSUMER["path"] + "/src/gaussian_pairwise_native.rs",
}


def local_numeric_entries(repo, lock, roles):
    """Check source routes only; no native execution or business permit follows."""
    groups = module_toolchains(repo / "hia")
    require(groups["main"]["lock"] == lock, "main toolchain input differs from source")
    main_rows = roles["modules"]
    main_names = [row["module"] for row in main_rows]
    require(len(main_names) == len(lock["modules"]) and
            len(main_names) == len(set(main_names)) and set(main_names) == set(lock["modules"]),
            "main roles and locked modules differ")
    for row in main_rows:
        require(row["role"] != ROLE and row["module"] != MODULE,
                "local numeric module cannot enter the main role group")
        require(not (FIELDS & row.keys()), "local numeric fields entered the main role group")
    selected = roles.get("local_numeric_modules", [])
    require(isinstance(selected, list), "local numeric role group must be a list")
    names = [row["module"] for row in selected]
    require(len(names) == len(set(names)) and set(names) == set(groups["local"])
            and not set(names) & set(main_names),
            "local roles and locked modules differ")
    for row in selected:
        require(row["module"] == MODULE and row["role"] == ROLE,
                "Gaussian numeric module requires its separate local role")
        require((FIELDS & row.keys()) == FIELDS,
                "local numeric role fields are incomplete or misplaced")
    actual = []
    for path in sorted((repo / "codex-rs").rglob("build.rs")):
        for helper, module in re.findall(
                r'\b((?:[A-Za-z_][A-Za-z_0-9]*::)*link_owned_native)\s*\(\s*"([a-z0-9_]+)"\s*\)',
                path.read_text()):
            actual.append((path.relative_to(repo).as_posix(), helper, module))
    require(actual == ([(SITE, HELPER, MODULE)] if selected else []),
            "local numeric manifest and owned link sites differ")
    if not selected:
        return []
    row = selected[0]
    numeric_lock = groups["local"][MODULE]["lock"]
    require(numeric_lock["modules"] == [MODULE] and
            numeric_lock["gaussian_pairwise_allocator_profile"] == PROFILE,
            "local numeric allocator profile differs")
    source = repo / "hia/gaussian_pairwise_frame.hepta"
    require(row["hia_source"] == "hia/gaussian_pairwise_frame.hepta" and
            row["entry_profile"] == numeric_lock["entry_profiles"][MODULE] and
            source.is_file() and not source.is_symlink() and
            hashlib.sha256(source.read_bytes()).hexdigest() == row["source_sha256"],
            "local numeric source or entry profile differs")
    require(row["production_link_sites"] == [] and row.get("consumer_packages") == []
            and row.get("oracle_link_sites", []) == []
            and row.get("oracle_consumer_packages", []) == []
            and row.get("production_protocol_superseded") is False
            and row.get("replacement") is None
            and row.get("historical_qualification_transferred") is False,
            "local numeric profile cannot claim a production or retired owner")
    require(row["qualification_link_sites"] == [SITE]
            and row["qualification_consumer_packages"] == [CONSUMER]
            and row["qualification_link_helper"] == HELPER,
            "local numeric route declaration differs")
    sources = row["qualification_sources"]
    require(isinstance(sources, dict) and set(sources) == SOURCES,
            "local numeric source closure differs")
    for relative, digest in sources.items():
        path = repo / relative
        require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
                and path.is_file() and not path.is_symlink()
                and path.resolve(strict=True).is_relative_to(repo.resolve(strict=True))
                and hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                "local numeric source identity differs: " + relative)
    root, cargo = package_source(repo, CONSUMER)
    _, owner_cargo = package_source(repo, OWNER)
    feature, link_feature = CONSUMER["feature"], CONSUMER["link_feature"]
    require(cargo["features"].get(feature) ==
            ["dep:" + OWNER["package"], OWNER["package"] + "/" + link_feature],
            "local numeric feature closure differs")
    route = OWNER["package"] + "/" + link_feature
    require(all(route not in feature_closure(cargo, mode)
                and feature not in feature_closure(cargo, mode)
                for mode in ("default", "hia-native")),
            "local numeric profile entered a production feature")
    require(owner_cargo["features"].get(link_feature) == ["hia-native"],
            "local numeric bridge feature differs")
    workspace = tomllib.loads((repo / "codex-rs/Cargo.toml").read_text())
    dependency_edge(repo, workspace, CONSUMER, OWNER, link_feature,
                    bridge=True, source_feature=feature)
    build = (repo / SITE).read_text()
    guard = r'#\[cfg\(feature\s*=\s*"gaussian-pairwise-frame"\)\]\s*'
    recorded_include = ('#[cfg_attr(not(feature = "gaussian-pairwise-frame"), allow(dead_code))]\n'
                        'mod gaussian_owned {\n'
                        '    include!("../../../hia/cargo_owned_build.rs");\n'
                        '}')
    require(recorded_include in build
            and re.search(guard + re.escape(HELPER) + r'\("' + MODULE + r'"\);', build),
            "local numeric link helper lost its exact feature guard or recorded include")
    require(re.search(r'#\[cfg\(feature\s*=\s*"gaussian-pairwise-native"\)\]\s*'
                      r'mod gaussian_pairwise_native;', (root / "src/lib.rs").read_text()),
            "local numeric consumer lost its exact feature guard")
    return [{"module": MODULE, "consumer": dict(CONSUMER), "link_owner": dict(OWNER),
             "link_site": SITE, "link_helper": HELPER, "allocator_profile": PROFILE,
             "execution_qualification_transferred": False}]
