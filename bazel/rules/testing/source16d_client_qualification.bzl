"""
Explicit Source16d qualification dependencies for the exec embedding.

Normal product libraries retain their original graph. Only the dedicated
qualification binary and the original Source tests request these variants.
"""

load("@crates//:data.bzl", "DEP_DATA")
load("@crates//:defs.bzl", "RESOLVED_PLATFORMS")
load("@rules_rust//rust:defs.bzl", "rust_library")
load("//bazel/rules:crate_aliases.bzl", "crate_aliases")
load(":rust_test_dependencies.bzl", "rust_test_dependencies")

SOURCE16D_CLIENT_DEPENDENCIES = {
    "//codex-rs/app-server": "//codex-rs/app-server:app-server-source16d-client-v1-lib",
    "//codex-rs/app-server-client": "//codex-rs/app-server-client:app-server-client-source16d-client-v1-lib",
    "//codex-rs/app-server-transport": "//codex-rs/app-server-transport:app-server-transport-source16d-client-v1-lib",
    "//codex-rs/chatgpt": "//codex-rs/chatgpt:chatgpt-source16d-client-v1-lib",
    "//codex-rs/cloud-config": "//codex-rs/cloud-config:cloud-config-source16d-client-v1-lib",
    "//codex-rs/core": "//codex-rs/core:core-source16d-client-v1",
    "//codex-rs/exec": "//codex-rs/exec:exec-source16d-client-v1-lib",
    "//codex-rs/ext/agent": "//codex-rs/ext/agent:agent-source16d-client-v1-lib",
    "//codex-rs/ext/goal": "//codex-rs/ext/goal:goal-source16d-client-v1-lib",
    "//codex-rs/ext/guardian-v2": "//codex-rs/ext/guardian-v2:guardian-v2-source16d-client-v1-lib",
    "//codex-rs/ext/history-notes": "//codex-rs/ext/history-notes:history-notes-source16d-client-v1-lib",
    "//codex-rs/ext/image-generation": "//codex-rs/ext/image-generation:image-generation-source16d-client-v1-lib",
    "//codex-rs/ext/mcp": "//codex-rs/ext/mcp:mcp-source16d-client-v1-lib",
    "//codex-rs/ext/memories": "//codex-rs/ext/memories:memories-source16d-client-v1-lib",
    "//codex-rs/ext/queue": "//codex-rs/ext/queue:queue-source16d-client-v1-lib",
    "//codex-rs/ext/web-search": "//codex-rs/ext/web-search:web-search-source16d-client-v1-lib",
    "//codex-rs/external-agent-migration": "//codex-rs/external-agent-migration:external-agent-migration-source16d-client-v1-lib",
    "//codex-rs/lmstudio": "//codex-rs/lmstudio:lmstudio-source16d-client-v1-lib",
    "//codex-rs/memories/write": "//codex-rs/memories/write:write-source16d-client-v1-lib",
    "//codex-rs/ollama": "//codex-rs/ollama:ollama-source16d-client-v1-lib",
    "//codex-rs/utils/oss": "//codex-rs/utils/oss:oss-source16d-client-v1-lib",
}

def source16d_client_qualification_library(
        name,
        crate_name,
        build_script = None,
        crate_srcs = None,
        crate_root = None,
        crate_features = [],
        compile_data = [],
        lib_data_extra = [],
        rustc_flags_extra = [],
        rustc_env = {},
        rustc_env_files = [],
        deps_extra = [],
        crate_edition = None):
    """Compile the unchanged library with the reviewed Core type identity."""
    package = "//" + native.package_name()
    if package not in SOURCE16D_CLIENT_DEPENDENCIES or package == "//codex-rs/core":
        fail("Source16d qualification variant is outside the reviewed dependency closure")
    has_build_script = bool(native.glob(["build.rs"], allow_empty = True))
    if has_build_script != (build_script != None):
        fail("Source16d qualification requires the existing reviewed build-script target")
    crate_data = DEP_DATA[native.package_name()]
    rust_library(
        name = name + "-source16d-client-v1-lib",
        crate_name = crate_name,
        crate_root = crate_root,
        crate_features = crate_features,
        aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, replacements = SOURCE16D_CLIENT_DEPENDENCIES),
        deps = rust_test_dependencies(SOURCE16D_CLIENT_DEPENDENCIES) + ([build_script] if build_script != None else []) + deps_extra,
        compile_data = compile_data,
        data = lib_data_extra,
        srcs = crate_srcs or native.glob(["src/**/*.rs"], exclude = crate_data["binaries"].values(), allow_empty = True),
        edition = crate_edition,
        rustc_flags = rustc_flags_extra,
        rustc_env = {"BAZEL_PACKAGE": native.package_name()} | rustc_env,
        rustc_env_files = rustc_env_files,
        tags = ["manual"],
        visibility = ["//codex-rs:__subpackages__"],
    )
