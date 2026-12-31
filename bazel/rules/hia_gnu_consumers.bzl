"""Explicit GNU HIA consumers; ordinary Cargo-derived targets are unchanged."""

load("@crates//:data.bzl", "DEP_DATA")
load("@crates//:defs.bzl", "RESOLVED_PLATFORMS", "all_crate_deps")
load("@rules_rust//cargo/private:cargo_build_script_wrapper.bzl", "cargo_build_script")
load("@rules_rust//rust:defs.bzl", "rust_library", "rust_test")
load("//:defs.bzl", "workspace_root_test")
load("//bazel/rules:crate_aliases.bzl", "crate_aliases")
load("//bazel/rules:hia_owner_source_runner.bzl", "hia_owner_source_runner")

_GNU = [
    "@llvm//constraints/libc:gnu.2.28",
    "@platforms//cpu:x86_64",
    "@platforms//os:linux",
]

# The native graph must share one physical Types and bridge instance.
_REPLACEMENTS = {
    "//codex-rs/apply-patch:apply-patch": "//codex-rs/apply-patch:apply-patch-hia-gnu",
    "//codex-rs/arg0:arg0": "//codex-rs/arg0:arg0-hia-gnu",
    "//codex-rs/utils/hia-native:hia-native": "//codex-rs/utils/hia-native:hia-native-gnu",
    "//codex-rs/hepta-types:hepta-types": "//codex-rs/hepta-types:hepta-types-hia-gnu",
    "//codex-rs/hepta-cognitive-types:hepta-cognitive-types": "//codex-rs/hepta-cognitive-types:hepta-cognitive-types-hia-gnu",
}
_WORKSPACE_LABELS = {Label(original): replacement for original, replacement in _REPLACEMENTS.items()}
_BRIDGE = "//codex-rs/utils/hia-native:hia-native-gnu"
_BRIDGE_FEATURES = [
    "hia-native",
    "arg0-dispatch",
    "types-fixed",
    "types-identity",
    "numeric-rescale",
    "cognitive-learned-order",
    "memory-candidate-admission",
    "memory-engram-active-confidence",
    "memory-engram-confidence",
    "memory-engram-expansion",
    "memory-engram-sparse-select",
    "memory-engram-path-compare",
    "memory-engram-resource-budget",
    "ndu-aggregation",
]
_ROLES = {
    "bridge": ("codex-rs/utils/hia-native", "hia-native-gnu", "codex_utils_hia_native", _BRIDGE_FEATURES, []),
    "types": ("codex-rs/hepta-types", "hepta-types-hia-gnu", "codex_hepta_types", ["hia-native"], [_BRIDGE]),
    "cognitive-types": ("codex-rs/hepta-cognitive-types", "hepta-cognitive-types-hia-gnu", "codex_hepta_cognitive_types", [], []),
    "retrieval": ("codex-rs/hepta-memory-retrieval", "hepta-memory-retrieval-hia-gnu", "codex_hepta_memory_retrieval", ["hia-native", "hia-native-admission"], [_BRIDGE]),
    "apply-patch": ("codex-rs/apply-patch", "apply-patch-hia-gnu", "codex_apply_patch", ["hia-native"], []),
    "arg0": ("codex-rs/arg0", "arg0-hia-gnu", "codex_arg0", ["hia-native"], [_BRIDGE]),
}

# Cargo's arg0 native feature enables apply-patch's native feature, but does
# not enable native features in the other route handlers. Keep their exact
# default targets and admit each edge only for the role that owns it.
_ROLE_PASSTHROUGH = {
    "apply-patch": [
        "//codex-rs/exec-server:exec-server",
        "//codex-rs/utils/absolute-path:absolute-path",
        "//codex-rs/utils/path-uri:path-uri",
    ],
    "arg0": [
        "//codex-rs/exec-server:exec-server",
        "//codex-rs/install-context:install-context",
        "//codex-rs/linux-sandbox:linux-sandbox",
        "//codex-rs/sandboxing:sandboxing",
        "//codex-rs/shell-escalation:shell-escalation",
        "//codex-rs/utils/absolute-path:absolute-path",
        "//codex-rs/utils/home-dir:home-dir",
        "//codex-rs/windows-sandbox-rs:windows-sandbox-rs",
    ],
}

def _workspace_edge(dependency, passthrough):
    original = Label(dependency)
    if original in _WORKSPACE_LABELS:
        return _WORKSPACE_LABELS[original]
    if original in passthrough:
        return dependency
    fail("GNU HIA dependency closure must explicitly admit workspace edge {}".format(dependency))

def _dependencies(data, explicit_optional, normal_dev = False, passthrough = {}):
    # Preserve external Cargo and platform selects. Optional workspace edges
    # omitted from the default resolver are supplied explicitly.
    kinds = ["deps", "dev_deps"] if normal_dev else ["deps"]
    shared = {dependency: True for dependency in explicit_optional}
    by_platform = {}
    for kind in kinds:
        for dependency in data.get(kind, []):
            if not dependency.startswith("@crates//:"):
                shared[_workspace_edge(dependency, passthrough)] = True
        for platform, dependencies in data.get(kind + "_by_platform", {}).items():
            branch = by_platform.setdefault(platform, {})
            for dependency in dependencies:
                if not dependency.startswith("@crates//:"):
                    branch[_workspace_edge(dependency, passthrough)] = True
    result = all_crate_deps(normal = True, normal_dev = normal_dev, cargo_only = True)
    result += sorted(shared.keys())
    branches = {
        platform: sorted([dependency for dependency in dependencies if dependency not in shared])
        for platform, dependencies in by_platform.items()
    }
    if branches:
        branches["//conditions:default"] = []
        result += select(branches)
    return result

def hia_gnu_crate(role):
    """Declare one fixed feature-closed variant in its actual owning package.

    Args:
        role: One of bridge, types, cognitive-types, retrieval, apply-patch, or arg0.
    """
    if role not in _ROLES:
        fail("unknown GNU HIA consumer role {}".format(role))
    package, name, crate_name, features, explicit_optional = _ROLES[role]
    if native.package_name() != package:
        fail("GNU HIA role {} belongs to {}, not {}".format(role, package, native.package_name()))
    data = DEP_DATA[package]
    passthrough = {Label(dependency): True for dependency in _ROLE_PASSTHROUGH.get(role, [])}
    sources = native.glob(["src/**/*.rs"], exclude = data["binaries"].values())
    build_deps = []
    if role in ["bridge", "apply-patch"]:
        cargo_build_script(
            name = name + "-build-script",
            srcs = ["build.rs"],
            crate_features = features,
            aliases = crate_aliases(data, RESOLVED_PLATFORMS, build = True),
            deps = all_crate_deps(build = True),
            compile_data = [
                "//hia:build_helpers",
                "//hia:cargo_fd_build.rs",
                "//hia:cargo_fd_elf.rs",
            ],
            data = [
                "//hia:build_inputs",
                "//hia:toolchain.json",
                "//hia:native_artifacts_gnu",
            ],
            build_script_env = {
                "CODEX_HIA_TOOLCHAIN_JSON": "$(execpath //hia:toolchain.json)",
                "CODEX_HIA_NATIVE_LIB_DIR": "$(execpath //hia:native_artifacts_gnu)/native",
            },
            version = "0.0.0",
            target_compatible_with = _GNU,
            tags = ["manual"],
            visibility = ["//visibility:private"],
        )
        build_deps.append(":" + name + "-build-script")
    rust_library(
        name = name,
        crate_name = crate_name,
        crate_root = "src/lib.rs",
        srcs = sources,
        crate_features = features,
        aliases = crate_aliases(data, RESOLVED_PLATFORMS, replacements = _REPLACEMENTS),
        deps = _dependencies(data, explicit_optional, passthrough = passthrough) + build_deps,
        edition = "2024",
        rustc_env = {"BAZEL_PACKAGE": package},
        target_compatible_with = _GNU,
        tags = ["manual"],
        visibility = ["//visibility:public"],
    )
    if role == "arg0":
        # Compile the complete owner's tests with the native feature, including
        # its Rust-oracle comparisons. These tests have no source-tree fixtures.
        rust_test(
            name = name + "-owner-tests",
            crate = ":" + name,
            crate_features = features,
            aliases = crate_aliases(data, RESOLVED_PLATFORMS, normal = True, normal_dev = True, replacements = _REPLACEMENTS),
            deps = _dependencies(data, explicit_optional, normal_dev = True, passthrough = passthrough),
            args = ["--include-ignored"],
            rustc_env = {"BAZEL_PACKAGE": package},
            target_compatible_with = _GNU,
            tags = ["manual"],
            visibility = ["//visibility:public"],
        )
    if role == "retrieval":
        binary = name + "-owner-tests-bin"
        rust_test(
            name = binary,
            crate = ":" + name,
            compile_data = ["//hia:memory_engram_expansion_original_fixture"],
            crate_features = features,
            aliases = crate_aliases(data, RESOLVED_PLATFORMS, normal = True, normal_dev = True, replacements = _REPLACEMENTS),
            deps = _dependencies(data, explicit_optional, normal_dev = True),
            rustc_flags = [
                "--remap-path-prefix=../codex-rs=",
                "--remap-path-prefix=codex-rs=",
            ],
            rustc_env = {
                "BAZEL_PACKAGE": package,
                # The original launcher changes cwd to the declared snapshot.
                "CARGO_MANIFEST_DIR": "./hepta-memory-retrieval",
            },
            target_compatible_with = _GNU,
            tags = ["manual"],
            visibility = ["//visibility:private"],
        )
        hia_owner_source_runner(
            name = name + "-source-guard",
            testonly = True,
            test_bin = ":" + binary,
            manifest = "@hia_owner_audit_sources//:snapshot.json",
            sources = "@hia_owner_audit_sources//:rust_sources",
            target_compatible_with = _GNU,
            tags = ["manual"],
        )
        workspace_root_test(
            name = name + "-owner-tests",
            test_bin = ":" + name + "-source-guard",
            workspace_root_marker = "@hia_owner_audit_sources//:codex-rs/utils/cargo-bin/repo_root.marker",
            data = ["@hia_owner_audit_sources//:rust_sources"],
            env = {
                "INSTA_WORKSPACE_ROOT": ".",
                "INSTA_SNAPSHOT_PATH": "src",
            },
            args = ["--include-ignored"],
            target_compatible_with = _GNU,
            tags = ["manual"],
            visibility = ["//visibility:public"],
        )
