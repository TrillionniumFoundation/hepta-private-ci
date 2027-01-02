"""One test-only CognitiveStore identity for the lease-expiry qualifications."""

load("@crates//:data.bzl", "DEP_DATA")
load("@crates//:defs.bzl", "RESOLVED_PLATFORMS")
load("@rules_rust//rust:defs.bzl", "rust_library")
load("//bazel/rules:crate_aliases.bzl", "crate_aliases")
load(":rust_test_dependencies.bzl", "rust_test_dependencies")

# This is the normal dependency closure from the two qualification roots,
# including Agentd's infer-worker-host dev dependency. Product targets keep
# their original dependencies and features; existing test-lib names stay intact.
LEASE_CLOCK_TEST_DEPENDENCIES = {
    "//codex-rs/app-server": "//codex-rs/app-server:app-server-qualification-clock-lib",
    "//codex-rs/app-server-client": "//codex-rs/app-server-client:app-server-client-qualification-clock-lib",
    "//codex-rs/ext/hepta-memory": "//codex-rs/ext/hepta-memory:hepta-memory-qualification-clock-lib",
    "//codex-rs/hepta-agent-components": "//codex-rs/hepta-agent-components:hepta-agent-components-qualification-clock-lib",
    "//codex-rs/hepta-agentd": "//codex-rs/hepta-agentd:hepta-agentd-qualification-clock-lib",
    "//codex-rs/hepta-codex-adapter": "//codex-rs/hepta-codex-adapter:hepta-codex-adapter-qualification-clock-lib",
    "//codex-rs/hepta-cognitive-store": "//codex-rs/hepta-cognitive-store:hepta-cognitive-store-qualification-clock-lib",
    "//codex-rs/hepta-infer-worker-host": "//codex-rs/hepta-infer-worker-host:hepta-infer-worker-host-qualification-clock-lib",
    "//codex-rs/hepta-memory": "//codex-rs/hepta-memory:hepta-memory-qualification-clock-lib",
    "//codex-rs/hepta-supervisor": "//codex-rs/hepta-supervisor:hepta-supervisor-qualification-clock-lib",
}

def qualification_lease_clock_library(
        name,
        crate_name,
        build_script = None,
        compile_data = [],
        crate_features = [],
        extra_srcs = [],
        rustc_flags = [],
        base_replacements = {}):
    """Add a distinct qualification library without mutating the normal graph."""
    if "//" + native.package_name() not in LEASE_CLOCK_TEST_DEPENDENCIES:
        fail("lease-clock variant is outside the reviewed type closure")
    has_build_script = bool(native.glob(["build.rs"], allow_empty = True))
    if has_build_script != (build_script != None):
        fail("lease-clock variant requires its reviewed existing build-script target")
    replacements = base_replacements | LEASE_CLOCK_TEST_DEPENDENCIES
    crate_data = DEP_DATA[native.package_name()]
    rust_library(
        name = name + "-qualification-clock-lib",
        testonly = True,
        srcs = native.glob(
            ["src/**/*.rs"],
            exclude = crate_data["binaries"].values(),
        ) + extra_srcs,
        aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, replacements = replacements),
        compile_data = compile_data,
        crate_features = crate_features,
        crate_name = crate_name,
        crate_root = "src/lib.rs",
        edition = "2024",
        rustc_flags = rustc_flags,
        rustc_env = {"BAZEL_PACKAGE": native.package_name()},
        deps = rust_test_dependencies(replacements) + ([build_script] if build_script != None else []),
        visibility = ["//visibility:public"],
    )
