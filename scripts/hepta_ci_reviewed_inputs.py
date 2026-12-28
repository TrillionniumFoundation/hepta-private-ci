"""Reviewed, exact-body contracts for build and embedded repository inputs.

Unknown scripts retain the dependency planner's opaque-input fallback. These
contracts describe the reviewed programs and finite macro callsites below.
Cargo rerun-if-changed declarations are not accepted as proof, and no build
program is executed.
"""

import hashlib


BUILD_SCRIPT_CONTRACTS = {
    "codex-rs/third_party/native-tls-0.2.14-source-chain/build.rs": {
        "sha256": "c4cdf8820eca239a9176527fb1f6918f4439560fb7b3d3d9ec3a727f72c4330b",
        # Both values are Cargo-provided outputs of the locked openssl-sys
        # dependency. This complete program parses them and emits rustc cfgs;
        # it does not read a repository file or invoke another program.
        "environment": (
            "DEP_OPENSSL_VERSION_NUMBER",
            "DEP_OPENSSL_LIBRESSL_VERSION_NUMBER",
        ),
        "commands": (),
    },
    "codex-rs/third_party/starlark-0.14.2-blake3-backport/build.rs": {
        "sha256": "03b17dc7ca19ed3a576133fdbafa93a52fe4894c470696582d34dff883b2c0a8",
        # Cargo supplies RUSTC. The complete script runs only that executable's
        # --version query and emits rust_nightly. Its repository-controlled
        # compiler/environment inputs are the Cargo configs and toolchain below;
        # the caller workflow retains its exact compiler installation/version.
        "environment": ("RUSTC",),
        "commands": (("RUSTC", "--version"),),
        "requires_reviewed_compiler_configuration": True,
    },
}


# The version-probe contract is valid only with the reviewed repository compiler
# configuration. A new/changed Cargo override or toolchain file could turn RUSTC
# into a repository program; retain opacity until that new configuration is read.
COMPILER_CONFIGURATION_CANDIDATES = frozenset(
    {
        ".cargo/config",
        ".cargo/config.toml",
        "codex-rs/.cargo/config",
        "codex-rs/.cargo/config.toml",
        "rust-toolchain",
        "rust-toolchain.toml",
        "codex-rs/rust-toolchain",
        "codex-rs/rust-toolchain.toml",
    }
)
REVIEWED_COMPILER_CONFIGURATION = {
    ".cargo/config.toml": "8364f355b9f7065cfa78a617029eeac9523e5fc5a462b91e898613645b3a892a",
    "codex-rs/.cargo/config.toml": "b8ae1cea341beb2d4a3c8fb81f97a96f4aee1fd53f769c57f140dfe949806a80",
    "codex-rs/rust-toolchain.toml": "e8b379eaa492bf59d35187de269afd1c4f55d85e0322f6fea32803a3fec1a380",
}


# Preserve the original complete configuration and the two reviewed 1.99
# compositions. A mixed profile is not a reviewed compiler configuration.
# The additional env entries are literal typed-successor fixture paths, not
# compiler overrides; the complete Starlark script remains the same --version
# probe. Every configuration path is still an explicit input of its consumer.
REVIEWED_COMPILER_CONFIGURATIONS = (
    REVIEWED_COMPILER_CONFIGURATION,
    {
        **REVIEWED_COMPILER_CONFIGURATION,
        "codex-rs/rust-toolchain.toml": "120057ceaec7d45c475e5b2b46c45d989bc608ace1b5d5f9a929ebf87f8aac6a",
    },
    {
        **REVIEWED_COMPILER_CONFIGURATION,
        "codex-rs/.cargo/config.toml": "46955247d8de413f645c77de56efb10018eb7dfa3c924072bf2979913b5a3eb2",
        "codex-rs/rust-toolchain.toml": "120057ceaec7d45c475e5b2b46c45d989bc608ace1b5d5f9a929ebf87f8aac6a",
    },
)

REPOSITORY_BUILD_INPUTS = frozenset(
    {
        "Cargo.toml",
        "Cargo.lock",
        "rust-toolchain",
        "rust-toolchain.toml",
        "codex-rs/Cargo.toml",
        "codex-rs/Cargo.lock",
        "codex-rs/rust-toolchain",
        "codex-rs/rust-toolchain.toml",
        "justfile",
    }
)
REPOSITORY_CONFIG_PREFIXES = (".cargo/", "codex-rs/.cargo/")


def reviewed_build_script_inputs(path: str, body: bytes, tracked: set[str], read=None):
    """Return explicit inputs only for an unchanged reviewed script, else None.

    The path and full body must both match. Editing, moving or replacing a
    script invalidates its contract; callers must preserve the opaque fallback.
    Environment/compiler values are build-time inputs, never candidate-supplied
    lists of source files. Their repository configuration is included here and
    their externally pinned values remain the workflow's validation obligation.
    """
    contract = BUILD_SCRIPT_CONTRACTS.get(path)
    if contract is None or hashlib.sha256(body).hexdigest() != contract["sha256"]:
        return None
    if contract.get("requires_reviewed_compiler_configuration"):
        configuration_paths = tracked & COMPILER_CONFIGURATION_CANDIDATES
        if read is None or not any(
            configuration_paths == set(configuration)
            for configuration in REVIEWED_COMPILER_CONFIGURATIONS
        ):
            return None
        actual_configuration = {
            config_path: hashlib.sha256(read(config_path)).hexdigest()
            for config_path in configuration_paths
        }
        if actual_configuration not in REVIEWED_COMPILER_CONFIGURATIONS:
            return None
    return frozenset(
        {path}
        | (tracked & REPOSITORY_BUILD_INPUTS)
        | {
            candidate
            for candidate in tracked
            if candidate.startswith(REPOSITORY_CONFIG_PREFIXES)
        }
    )


EMBEDDED_INPUT_CONTRACTS = {
    "codex-rs/third_party/starlark-0.14.2-blake3-backport/src/tests/go.rs": {
        "sha256": "c099d0c4c2b20662e655f23b1eac064bece68b950482a904c4d2e8694d700355",
        # The reviewed local macro has one include_str! at this character
        # offset. All ten callsites use these fixed literal filenames beneath
        # CARGO_MANIFEST_DIR/testcases/eval/go. No macro or source is executed.
        "includes": {
            865: (
                "include_str",
                tuple(
                    "codex-rs/third_party/starlark-0.14.2-blake3-backport/"
                    "testcases/eval/go/" + name
                    for name in (
                        "assign.star",
                        "bool.star",
                        "builtin.star",
                        "control.star",
                        "dict.star",
                        "set.star",
                        "float.star",
                        "function.star",
                        "misc.star",
                        "tuple.star",
                    )
                ),
            ),
        },
    },
}


def reviewed_embedded_include(
    path: str, body: bytes, offset: int, macro: str, tracked: set[str]
):
    """Resolve one reviewed computed include; every other expression stays opaque."""
    contract = EMBEDDED_INPUT_CONTRACTS.get(path)
    if contract is None or hashlib.sha256(body).hexdigest() != contract["sha256"]:
        return None
    include = contract["includes"].get(offset)
    if include is None or include[0] != macro:
        return None
    inputs = frozenset(include[1])
    return inputs if inputs <= tracked else None
