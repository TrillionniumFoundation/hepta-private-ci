load("@crates//:data.bzl", "DEP_DATA")
load("@crates//:defs.bzl", "RESOLVED_PLATFORMS", "all_crate_deps")
load("@rules_rust//cargo/private:cargo_build_script_wrapper.bzl", "cargo_build_script")
load("@rules_rust//rust:defs.bzl", "rust_binary", "rust_library", "rust_proc_macro", "rust_test")
load("//bazel/rules:crate_aliases.bzl", "crate_aliases")
load("//bazel/rules/testing:foreign_platform_binary.bzl", "foreign_platform_binary")
load("//bazel/rules/testing:rust_test_dependencies.bzl", "rust_test_dependencies")
load("//bazel/rules/testing/wine:wine_runtime.bzl", "WINE_TEST_TARGET_COMPATIBLE_WITH", "wine_test_runtime")

# Match Cargo's Windows linker behavior so Bazel-built binaries and tests use
# the same stack reserve on both Windows ABIs. The toolchain owns CRT selection;
# forcing dynamic UCRT here conflicts with V8's static allocator shim.
WINDOWS_GNULLVM_RUSTC_LINK_FLAGS = [
    "-C",
    "link-arg=-Wl,--stack,8388608",  # 8 MiB
]

WINDOWS_RUSTC_LINK_FLAGS = select({
    "@llvm//constraints/windows/abi:gnullvm": WINDOWS_GNULLVM_RUSTC_LINK_FLAGS,
    "@llvm//constraints/windows/abi:msvc": [
        "-C",
        "link-arg=/STACK:8388608",  # 8 MiB
    ],
    "//conditions:default": [],
})

WINDOWS_GNULLVM_INCOMPATIBLE = select({
    "@llvm//constraints/windows/abi:gnullvm": ["@platforms//:incompatible"],
    "//conditions:default": [],
})

WINDOWS_GNULLVM_ONLY = select({
    "@llvm//constraints/windows/abi:gnullvm": [],
    "//conditions:default": ["@platforms//:incompatible"],
})

# libwebrtc uses Objective-C categories from native archives. Any Bazel-linked
# macOS binary/test that can pull it in must keep category symbols alive.
MACOS_WEBRTC_RUSTC_LINK_FLAGS = select({
    "@platforms//os:macos": [
        "-C",
        "link-arg=-ObjC",
        "-C",
        "link-arg=-lc++",
    ],
    "//conditions:default": [],
})

def _workspace_root_test_impl(ctx):
    is_windows = ctx.target_platform_has_constraint(ctx.attr._windows_constraint[platform_common.ConstraintValueInfo])
    launcher = ctx.actions.declare_file(ctx.label.name + ".bat" if is_windows else ctx.label.name)
    test_bin = ctx.executable.test_bin
    workspace_root_marker = ctx.file.workspace_root_marker
    launcher_template = ctx.file._windows_launcher_template if is_windows else ctx.file._bash_launcher_template
    runfile_env_exports = _windows_runfile_env_exports(ctx) if is_windows else _bash_runfile_env_exports(ctx)
    workspace_root_setup = _windows_workspace_root_setup(ctx) if is_windows else _bash_workspace_root_setup(ctx)
    ctx.actions.expand_template(
        template = launcher_template,
        output = launcher,
        is_executable = True,
        substitutions = {
            "__RUNFILE_ENV_EXPORTS__": runfile_env_exports,
            "__TEST_BIN__": test_bin.short_path,
            "__WORKSPACE_ROOT_SETUP__": workspace_root_setup,
            "__WORKSPACE_ROOT_MARKER__": workspace_root_marker.short_path,
        },
    )

    runfiles = ctx.runfiles(files = [test_bin, workspace_root_marker]).merge(ctx.attr.test_bin[DefaultInfo].default_runfiles)
    for data_dep in ctx.attr.data:
        runfiles = runfiles.merge(ctx.runfiles(files = data_dep[DefaultInfo].files.to_list()))
        runfiles = runfiles.merge(data_dep[DefaultInfo].default_runfiles)
    for runfile_dep in ctx.attr.runfile_env:
        runfile = _runfile_env_file(runfile_dep)
        runfiles = runfiles.merge(ctx.runfiles(files = [runfile]))
        runfiles = runfiles.merge(runfile_dep[DefaultInfo].default_runfiles)

    location_targets = {}
    for target in (
        ctx.attr.data +
        [ctx.attr.test_bin, ctx.attr.workspace_root_marker] +
        ctx.attr.runfile_env.keys()
    ):
        location_targets[target.label] = target
    env = {
        key: ctx.expand_location(value, targets = location_targets.values())
        for key, value in ctx.attr.env.items()
    }
    if ctx.attr.test_threads:
        env["RUST_TEST_THREADS"] = str(ctx.attr.test_threads)
    if is_windows and ctx.attr.windows_required_test_namespaces:
        for namespace in ctx.attr.windows_required_test_namespaces:
            if not namespace.endswith("::") or "," in namespace or "\n" in namespace or "\r" in namespace:
                fail("Required Windows test namespaces must be comma-free prefixes ending in ::")
        env["CODEX_BAZEL_REQUIRED_TEST_NAMESPACES"] = ",".join(ctx.attr.windows_required_test_namespaces)
        env["RUST_TEST_THREADS"] = "1"

    return [
        DefaultInfo(
            executable = launcher,
            files = depset([launcher]),
            runfiles = runfiles,
        ),
        RunEnvironmentInfo(
            environment = env,
        ),
    ]

def _bash_runfile_env_exports(ctx):
    lines = []
    for runfile_dep, env_var in ctx.attr.runfile_env.items():
        runfile = _runfile_env_file(runfile_dep)
        lines.append('RUNFILE_ENV_ARGS+=("{}=$(resolve_runfile "{}")")'.format(env_var, _runfile_logical_path(runfile)))
    return "\n".join(lines)

def _windows_runfile_env_exports(ctx):
    lines = []
    for runfile_dep, env_var in ctx.attr.runfile_env.items():
        runfile = _runfile_env_file(runfile_dep)
        lines.append('call :resolve_runfile "{}"'.format(_runfile_logical_path(runfile)))
        lines.append("if errorlevel 1 exit /b 1")
        lines.append('set "{}=!resolve_runfile_result!"'.format(env_var))
    return "\n".join(lines)

def _runfile_env_file(target):
    executable = target[DefaultInfo].files_to_run.executable
    if executable != None:
        return executable

    files = target[DefaultInfo].files.to_list()
    if len(files) != 1:
        fail("{} must provide an executable or exactly one file for runfile_env".format(target.label))
    return files[0]

def _runfile_logical_path(file):
    return file.short_path.removeprefix("../")

def _bash_workspace_root_setup(ctx):
    if not ctx.attr.chdir_workspace_root:
        return ""
    return 'export INSTA_WORKSPACE_ROOT="${workspace_root}"\ncd "${workspace_root}"'

def _windows_workspace_root_setup(ctx):
    if not ctx.attr.chdir_workspace_root:
        return ""
    return """set "INSTA_WORKSPACE_ROOT=%workspace_root%"
cd /d "%workspace_root%" || exit /b 1"""

workspace_root_test = rule(
    implementation = _workspace_root_test_impl,
    test = True,
    toolchains = ["@bazel_tools//tools/test:default_test_toolchain_type"],
    attrs = {
        "chdir_workspace_root": attr.bool(
            default = True,
        ),
        "data": attr.label_list(
            allow_files = True,
        ),
        "env": attr.string_dict(),
        "runfile_env": attr.label_keyed_string_dict(
            cfg = "target",
        ),
        "test_bin": attr.label(
            cfg = "target",
            executable = True,
            mandatory = True,
        ),
        "test_threads": attr.int(),
        "windows_required_test_namespaces": attr.string_list(),
        "workspace_root_marker": attr.label(
            allow_single_file = True,
            mandatory = True,
        ),
        "_windows_constraint": attr.label(
            default = "@platforms//os:windows",
            providers = [platform_common.ConstraintValueInfo],
        ),
        "_bash_launcher_template": attr.label(
            allow_single_file = True,
            default = "//:workspace_root_test_launcher.sh.tpl",
        ),
        "_windows_launcher_template": attr.label(
            allow_single_file = True,
            default = "//:workspace_root_test_launcher.bat.tpl",
        ),
    },
)

def codex_rust_crate(
        name,
        crate_name,
        crate_features = [],
        crate_srcs = None,
        crate_edition = None,
        proc_macro = False,
        build_script_enabled = True,
        build_script_data = [],
        compile_data = [],
        binary_compile_data_extra = {},
        binary_feature_groups = {},
        binary_library_targets = {},
        opt_in_binary_features = {},
        lib_data_extra = [],
        rustc_flags_extra = [],
        binary_rustc_flags_extra = {},
        rustc_env = {},
        rustc_env_files = [],
        deps_extra = [],
        integration_compile_data_extra = [],
        integration_binary_overrides = {},
        integration_test_dependency_replacements = {},
        integration_test_library_targets = {},
        integration_test_runfile_env = {},
        integration_test_args = [],
        unit_test_args = [],
        unit_test_dependency_replacements = {},
        unit_test_deps_extra = [],
        unit_test_features = [],
        binary_test_target_compatible_with = [],
        integration_test_timeout = None,
        integration_test_timeout_overrides = {},
        integration_test_tags = {},
        integration_test_use_workspace_launcher = False,
        test_data_extra = [],
        test_data_windows_extra = [],
        test_shard_counts = {},
        test_tags = [],
        test_threads = 0,
        windows_unit_test_namespaces = [],
        unit_test_timeout = None,
        unit_test_extra_binaries = [],
        unit_test_extra_srcs = [],
        extra_binaries = [],
        extra_binaries_non_windows = [],
        run_tests_with_wine_exec = False,
        library_enabled = True):
    """Defines a Rust crate with library, binaries, and tests wired for Bazel + Cargo parity.

    The macro mirrors Cargo conventions: it builds a library when `src/` exists,
    wires build scripts, exports `CARGO_BIN_EXE_*` for integration tests, and
    creates unit + integration test targets. Dependency buckets map to the
    Cargo.lock resolution in `@crates`.

    Args:
        name: Bazel target name for the library, should be the directory name.
            Example: `app-server`.
        crate_name: Cargo crate name from Cargo.toml
            Example: `codex_app_server`.
        crate_features: Cargo features to enable for this crate.
            Crates are only compiled in a single configuration across the workspace, i.e.
            with all features in this list enabled. So use sparingly, and prefer to refactor
            optional functionality to a separate crate.
        unit_test_dependency_replacements: Test-only workspace dependency variants.
            Replace the complete transitive closure when public types cross crates.
        unit_test_deps_extra: Dependencies required only by the test-only library and harness.
        unit_test_features: Additional features for the test-only library and harness.
        crate_srcs: Optional explicit srcs; defaults to `src/**/*.rs`.
        crate_edition: Rust edition override, if not default.
            You probably don't want this, it's only here for a single caller.
        library_enabled: Whether to emit library targets. Set False for a binary-only
            package whose binaries share Rust modules under src/.
        proc_macro: Whether this crate builds a proc-macro library.
        build_script_data: Data files exposed to the build script at runtime.
        compile_data: Non-Rust compile-time data for the library target.
        binary_compile_data_extra: Mapping from binary names to extra non-Rust
            compile-time data for those binary targets.
        binary_feature_groups: Named groups with binaries and features lists.
            Each group shares a private library variant used by its binaries and
            their unit tests. Supply the complete local Cargo feature closure;
            dependency features and build-script configuration are unchanged.
        binary_library_targets: Explicit own-library variant per binary name.
            Replaces only this crate's library dependency for that binary; all
            build-script and other dependency edges retain their normal targets.
        opt_in_binary_features: Feature names mapped to opt-in binary names.
            Each binary must name its explicit feature-enabled own-library
            variant in binary_library_targets. Its binary and outer unit test
            are manual, and default integration test runfiles omit it.
        lib_data_extra: Extra runtime data for the library target.
        binary_rustc_flags_extra: Mapping from binary names to extra rustc
            flags for those binary targets.
        rustc_env: Extra rustc_env entries to merge with defaults.
        rustc_env_files: Generated compiler environment files for the library target.
        deps_extra: Extra normal deps beyond @crates resolution.
            Typically only needed when features add additional deps.
        integration_compile_data_extra: Extra compile_data for integration tests.
        integration_binary_overrides: Product labels used for generated binaries
            in integration-test data and CARGO_BIN_EXE variables only.
        integration_test_dependency_replacements: Test-only workspace library
            replacements keyed by generated integration test target name.
        integration_test_library_targets: Own-library variants keyed by generated
            integration test target name. Only the dependency on this crate's
            library changes; build scripts and other dependencies are preserved.
        integration_test_runfile_env: Runtime file labels mapped to environment
            variables, keyed by generated integration test target name. Matching
            tests use the workspace launcher to resolve absolute runfile paths.
        integration_test_args: Optional args for integration test binaries.
        unit_test_args: Optional args for the unit test binary.
        binary_test_target_compatible_with: Platform constraints for binary unit tests.
        integration_test_timeout: Optional default Bazel timeout for
            integration test targets generated from `tests/*.rs`.
        integration_test_timeout_overrides: Bazel timeouts keyed by generated
            integration test target name.
        integration_test_tags: Extra native integration test tags keyed by
            generated test target name.
        integration_test_use_workspace_launcher: Use the native workspace launcher
            for unsharded integration tests that need the launcher's environment.
        test_data_extra: Extra runtime data for tests.
        test_data_windows_extra: Extra runtime data for tests on Windows.
        test_shard_counts: Mapping from generated test target name to Bazel
            shard count. Matching tests use native Bazel sharding on the outer
            workspace-root launcher, not rules_rust's inner sharding wrapper.
            The launcher resolves the real Rust test binary through runfiles
            and then assigns each libtest case to a stable bucket by hashing
            the test name. Matching tests are also marked flaky, which gives
            them Bazel's default three attempts.
        test_tags: Tags applied to unit + integration test targets.
            Typically used to disable the sandbox, but see https://bazel.build/reference/be/common-definitions#common.tags
        test_threads: Optional Rust test thread limit for sharded integration tests.
        windows_unit_test_namespaces: Nonempty namespace prefixes required in the full
            Windows unit-test roster. Opted-in wrappers default to one test thread;
            explicit libtest arguments retain their normal precedence.
        unit_test_timeout: Optional Bazel timeout for the unit-test target
            generated from `src/**/*.rs`.
        unit_test_extra_binaries: Additional binary labels to surface as
            unit-test runfiles and `CARGO_BIN_EXE_*` environment variables.
        unit_test_extra_srcs: Additional source files required only by the
            test-only library, such as shared test support imported with #[path].
        extra_binaries: Additional binary labels to surface as test data and
            `CARGO_BIN_EXE_*` environment variables. These are only needed for binaries from a different crate.
        extra_binaries_non_windows: Like `extra_binaries`, but omitted from
            Windows test data and environment variables. Tests using these
            binaries must be excluded when targeting Windows.
        run_tests_with_wine_exec: Boolean, defaults to False. Whether to emit a
            Wine-exec variant for each integration test. Variants inherit the
            native test's timeout, tags, and shard count.
    """
    test_env = {
        # The launcher resolves an absolute workspace root at runtime so
        # manifest-only platforms like macOS still point Insta at the real
        # `codex-rs` checkout.
        "INSTA_WORKSPACE_ROOT": ".",
        "INSTA_SNAPSHOT_PATH": "src",
    }

    native.filegroup(
        name = "package-files",
        srcs = native.glob(
            ["**"],
            exclude = [
                "**/BUILD.bazel",
                "BUILD.bazel",
                "target/**",
            ],
            allow_empty = True,
        ),
        visibility = ["//visibility:public"],
    )

    rustc_env = {
        "BAZEL_PACKAGE": native.package_name(),
    } | rustc_env

    manifest_relpath = native.package_name()
    if manifest_relpath.startswith("codex-rs/"):
        manifest_relpath = manifest_relpath[len("codex-rs/"):]
    manifest_path = manifest_relpath + "/Cargo.toml"

    crate_data = DEP_DATA.get(native.package_name())
    binaries = crate_data["binaries"]
    windows_test_data = select({
        "@platforms//os:windows": test_data_windows_extra,
        "//conditions:default": [],
    }) if test_data_windows_extra else []

    unit_test_cargo_env_runfiles = {}
    for binary_label in unit_test_extra_binaries:
        binary = Label(binary_label).name
        unit_test_cargo_env_runfiles[binary_label] = "CARGO_BIN_EXE_" + binary

    lib_srcs = crate_srcs or native.glob(["src/**/*.rs"], exclude = binaries.values(), allow_empty = True)

    if binary_library_targets and (not library_enabled or not lib_srcs):
        fail("binary_library_targets requires this crate's library sources")
    for binary in binary_library_targets:
        if binary not in binaries:
            fail("binary_library_targets names an unknown binary: {}".format(binary))

    opt_in_features_by_binary = {}
    for feature, feature_binaries in opt_in_binary_features.items():
        for binary in feature_binaries:
            if binary not in binaries:
                fail("opt_in_binary_features names an unknown binary: {}".format(binary))
            if binary not in binary_library_targets:
                fail("opt-in binary requires an explicit feature library: {}".format(binary))
            opt_in_features_by_binary[binary] = opt_in_features_by_binary.get(binary, []) + [feature]

    maybe_deps = []

    if build_script_enabled and native.glob(["build.rs"], allow_empty = True):
        cargo_build_script(
            name = name + "-build-script",
            srcs = ["build.rs"],
            aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, build = True),
            deps = all_crate_deps(build = True),
            data = build_script_data,
            # Some build script deps sniff version-related env vars...
            version = "0.0.0",
        )

        maybe_deps += [name + "-build-script"]

    binary_build_deps = list(maybe_deps)

    if library_enabled and lib_srcs:
        lib_rule = rust_proc_macro if proc_macro else rust_library
        lib_rule(
            name = name,
            crate_name = crate_name,
            crate_features = crate_features,
            aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS),
            deps = all_crate_deps() + maybe_deps + deps_extra,
            compile_data = compile_data,
            data = lib_data_extra,
            srcs = lib_srcs,
            edition = crate_edition,
            rustc_flags = rustc_flags_extra,
            rustc_env = rustc_env,
            rustc_env_files = rustc_env_files,
            visibility = ["//visibility:public"],
        )

        unit_test_name = name + "-unit-tests"
        unit_test_binary = name + "-unit-tests-bin"
        unit_test_shard_count = _test_shard_count(test_shard_counts, unit_test_name)

        unit_test_library = name
        if unit_test_dependency_replacements or unit_test_features or unit_test_extra_srcs:
            unit_test_library = name + "-test-lib"
            lib_rule(
                name = unit_test_library,
                testonly = True,
                crate_name = crate_name,
                crate_features = crate_features + unit_test_features,
                aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, replacements = unit_test_dependency_replacements),
                deps = rust_test_dependencies(unit_test_dependency_replacements) + maybe_deps + deps_extra + unit_test_deps_extra,
                compile_data = compile_data,
                data = lib_data_extra,
                srcs = lib_srcs + unit_test_extra_srcs,
                edition = crate_edition,
                rustc_flags = rustc_flags_extra,
                rustc_env = rustc_env,
                rustc_env_files = rustc_env_files,
                visibility = ["//visibility:public"],
            )

        # Shard at the workspace_root_test layer. rules_rust's sharding wrapper
        # expects to run from its own runfiles cwd, while workspace_root_test
        # deliberately changes cwd so Insta sees Cargo-like snapshot paths.
        rust_test(
            name = unit_test_binary,
            crate = unit_test_library,
            crate_features = crate_features + unit_test_features,
            aliases = crate_aliases(
                crate_data,
                RESOLVED_PLATFORMS,
                normal = True,
                normal_dev = True,
                replacements = unit_test_dependency_replacements,
            ),
            deps = rust_test_dependencies(unit_test_dependency_replacements, normal_dev = True) + maybe_deps + deps_extra + unit_test_deps_extra,
            # Unit tests also compile to standalone Windows executables, so
            # keep their stack reserve aligned with binaries and integration
            # tests under gnullvm.
            # Bazel has emitted both `codex-rs/<crate>/...` and
            # `../codex-rs/<crate>/...` paths for `file!()`. Strip either
            # prefix so the workspace-root launcher sees Cargo-like metadata
            # such as `tui/src/...`.
            rustc_flags = rustc_flags_extra + WINDOWS_RUSTC_LINK_FLAGS + [
                "--remap-path-prefix=../codex-rs=",
                "--remap-path-prefix=codex-rs=",
            ],
            rustc_env = rustc_env,
            data = test_data_extra + windows_test_data + unit_test_extra_binaries,
            tags = test_tags + ["manual"],
        )

        unit_test_kwargs = {}
        if unit_test_args:
            unit_test_kwargs["args"] = unit_test_args
        if unit_test_timeout:
            unit_test_kwargs["timeout"] = unit_test_timeout
        if unit_test_shard_count:
            unit_test_kwargs["shard_count"] = unit_test_shard_count
            unit_test_kwargs["flaky"] = True

        workspace_root_test(
            name = unit_test_name,
            env = test_env,
            runfile_env = unit_test_cargo_env_runfiles,
            test_bin = ":" + unit_test_binary,
            windows_required_test_namespaces = windows_unit_test_namespaces,
            workspace_root_marker = "//codex-rs/utils/cargo-bin:repo_root.marker",
            tags = test_tags,
            **unit_test_kwargs
        )

        maybe_deps += [name]

    binary_features = {}
    binary_library_deps = {}
    for group_name, group in binary_feature_groups.items():
        if not library_enabled or not lib_srcs or proc_macro:
            fail("binary_feature_groups requires an ordinary library")
        if not group["binaries"] or not group["features"]:
            fail("binary feature groups require binaries and features")
        features = crate_features + group["features"]
        library = name + "-" + group_name + "-lib"
        for binary in group["binaries"]:
            if binary not in binaries:
                fail("unknown binary in feature group: " + binary)
            if binary in binary_library_targets:
                fail("binary cannot select both a feature group and an explicit library: " + binary)
            if binary in binary_features:
                fail("binary appears in multiple feature groups: " + binary)
            binary_features[binary] = features
            binary_library_deps[binary] = binary_build_deps + [library]
        rust_library(
            name = library,
            crate_name = crate_name,
            crate_features = features,
            aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS),
            deps = all_crate_deps() + binary_build_deps + deps_extra,
            compile_data = compile_data,
            data = lib_data_extra,
            srcs = lib_srcs,
            edition = crate_edition,
            rustc_flags = rustc_flags_extra,
            rustc_env = rustc_env,
            rustc_env_files = rustc_env_files,
            visibility = ["//visibility:private"],
        )

    sanitized_binaries = []
    cargo_env = {}
    cargo_env_runfiles = {}
    for binary, main in binaries.items():
        # Cargo can share a library/binary spelling; emitted Bazel labels cannot.
        binary_target = binary + "-bin" if library_enabled and lib_srcs and binary == name else binary
        binary_library = binary_library_targets.get(binary, name)
        opt_in_features = opt_in_features_by_binary.get(binary, [])
        binary_kwargs = {"crate_features": binary_features.get(binary, crate_features) + opt_in_features}
        if opt_in_features:
            binary_kwargs["tags"] = ["manual"]
        binary_maybe_deps = binary_library_deps.get(binary, [
            binary_library if dependency == name else dependency
            for dependency in maybe_deps
        ])

        # Opt-in tools remain directly buildable without becoming implicit
        # dependencies of every ordinary integration test.
        if not opt_in_features:
            integration_binary = integration_binary_overrides.get(binary, ":" + binary_target)
            sanitized_binaries.append(integration_binary_overrides.get(binary, binary_target))
            cargo_env_runfiles[integration_binary] = "CARGO_BIN_EXE_" + binary
            cargo_env["CARGO_BIN_EXE_" + binary] = "$(rlocationpath %s)" % integration_binary
        rust_binary(
            name = binary_target,
            crate_name = binary.replace("-", "_"),
            crate_root = main,
            aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS),
            deps = all_crate_deps() + binary_maybe_deps + deps_extra,
            edition = crate_edition,
            # Keep per-binary Cargo link behavior scoped to the matching
            # generated rust_binary instead of leaking it to sibling binaries.
            compile_data = binary_compile_data_extra.get(binary, []),
            rustc_flags = rustc_flags_extra + binary_rustc_flags_extra.get(binary, []) + WINDOWS_RUSTC_LINK_FLAGS,
            # rules_rust substitutes workspace status values only for stamped
            # actions, so pass the existing key through to final binaries.
            rustc_env = rustc_env | {
                "CARGO_BIN_NAME": binary,
                "STABLE_GIT_COMMIT": "{STABLE_GIT_COMMIT}",
            },
            srcs = native.glob(["src/**/*.rs"]),
            stamp = 1,
            visibility = ["//visibility:public"],
            **binary_kwargs
        )

        binary_unit_test_name = binary + "-bin-unit-tests"
        binary_unit_test_binary = binary_unit_test_name + "-bin"
        binary_unit_test_shard_count = _test_shard_count(test_shard_counts, binary_unit_test_name)

        # Keep the Rust test manual so the repo-root wrapper owns filtering and
        # sharding while Clippy can still discover the underlying test crate.
        rust_test(
            name = binary_unit_test_binary,
            crate = ":" + binary_target,
            crate_features = binary_features.get(binary, crate_features) + opt_in_features,
            aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, normal_dev = True),
            deps = all_crate_deps(normal_dev = True),
            rustc_flags = rustc_flags_extra + WINDOWS_RUSTC_LINK_FLAGS + [
                "--remap-path-prefix=../codex-rs=",
                "--remap-path-prefix=codex-rs=",
            ],
            rustc_env = rustc_env,
            data = test_data_extra + windows_test_data + unit_test_extra_binaries,
            tags = test_tags + ["manual"],
        )

        binary_unit_test_kwargs = {}
        if unit_test_args:
            binary_unit_test_kwargs["args"] = unit_test_args
        if unit_test_timeout:
            binary_unit_test_kwargs["timeout"] = unit_test_timeout
        if binary_unit_test_shard_count:
            binary_unit_test_kwargs["shard_count"] = binary_unit_test_shard_count
            binary_unit_test_kwargs["flaky"] = True

        workspace_root_test(
            name = binary_unit_test_name,
            env = test_env,
            runfile_env = unit_test_cargo_env_runfiles,
            test_bin = ":" + binary_unit_test_binary,
            workspace_root_marker = "//codex-rs/utils/cargo-bin:repo_root.marker",
            target_compatible_with = binary_test_target_compatible_with,
            tags = test_tags + (["manual"] if opt_in_features else []),
            **binary_unit_test_kwargs
        )

    for binary_label in extra_binaries:
        sanitized_binaries.append(binary_label)
        binary = Label(binary_label).name
        cargo_env_runfiles[binary_label] = "CARGO_BIN_EXE_" + binary
        cargo_env["CARGO_BIN_EXE_" + binary] = "$(rlocationpath %s)" % binary_label

    integration_test_binaries = sanitized_binaries
    integration_test_cargo_env = cargo_env
    integration_test_cargo_env_runfiles = cargo_env_runfiles
    integration_test_data_extra = [
        data
        for data in test_data_extra
        if data not in cargo_env_runfiles
    ] + windows_test_data
    non_windows_sanitized_binaries = []
    non_windows_cargo_env = {}
    non_windows_cargo_env_runfiles = {}
    if extra_binaries_non_windows:
        for binary_label in extra_binaries_non_windows:
            non_windows_sanitized_binaries.append(binary_label)
            binary = Label(binary_label).name
            non_windows_cargo_env_runfiles[binary_label] = "CARGO_BIN_EXE_" + binary
            non_windows_cargo_env["CARGO_BIN_EXE_" + binary] = "$(rlocationpath %s)" % binary_label

        integration_test_binaries = sanitized_binaries + select({
            "@platforms//os:windows": [],
            "//conditions:default": non_windows_sanitized_binaries,
        })
        integration_test_cargo_env = select({
            "@platforms//os:windows": cargo_env,
            "//conditions:default": cargo_env | non_windows_cargo_env,
        })
        integration_test_cargo_env_runfiles = select({
            "@platforms//os:windows": cargo_env_runfiles,
            "//conditions:default": cargo_env_runfiles | non_windows_cargo_env_runfiles,
        })

    wine_host_binaries = {
        env_var.removeprefix("CARGO_BIN_EXE_"): binary_label
        for binary_label, env_var in (cargo_env_runfiles | non_windows_cargo_env_runfiles).items()
    }

    integration_test_kwargs = {}
    if integration_test_args:
        integration_test_kwargs["args"] = integration_test_args

    integration_tests = native.glob(["tests/*.rs"], allow_empty = True)
    integration_test_names = [_integration_test_target_name(name, test) for test in integration_tests]
    for test_name in integration_test_dependency_replacements:
        if test_name not in integration_test_names:
            fail("unknown integration_test_dependency_replacements key: {}".format(test_name))
    if integration_test_library_targets and (not library_enabled or not lib_srcs):
        fail("integration_test_library_targets requires a crate library")
    for test_name, library_target in integration_test_library_targets.items():
        if test_name not in integration_test_names:
            fail("unknown integration_test_library_targets key: {}".format(test_name))
        if type(library_target) != "string" or not library_target:
            fail("integration_test_library_targets[{}] must name a library target".format(test_name))

    for test_name in integration_test_runfile_env:
        if test_name not in integration_test_names:
            fail("unknown integration_test_runfile_env key: {}".format(test_name))

    for test in integration_tests:
        test_file_stem = test.removeprefix("tests/").removesuffix(".rs")
        test_crate_name = test_file_stem.replace("-", "_")
        test_name = _integration_test_target_name(name, test)
        windows_cross_test_binary = test_name + "-windows-cross-bin"
        test_file_env = integration_test_runfile_env.get(test_name, {})
        test_cargo_env_runfiles = integration_test_cargo_env_runfiles
        if test_file_env:
            test_cargo_env_runfiles = cargo_env_runfiles | test_file_env
            if extra_binaries_non_windows:
                test_cargo_env_runfiles = select({
                    "@platforms//os:windows": cargo_env_runfiles | test_file_env,
                    "//conditions:default": cargo_env_runfiles | non_windows_cargo_env_runfiles | test_file_env,
                })

        replacements = integration_test_dependency_replacements.get(test_name, {})
        local_test_deps = [
            integration_test_library_targets.get(test_name, name) if dep == name else dep
            for dep in maybe_deps
        ]
        test_deps = rust_test_dependencies(replacements, normal_dev = True) + local_test_deps + deps_extra

        test_kwargs = {}
        test_kwargs.update(integration_test_kwargs)
        test_kwargs["tags"] = test_tags + integration_test_tags.get(test_name, [])
        test_timeout = integration_test_timeout_overrides.get(test_name, integration_test_timeout)
        if test_timeout:
            test_kwargs["timeout"] = test_timeout
        test_shard_count = _test_shard_count(test_shard_counts, test_name)
        if test_shard_count:
            # Put Bazel sharding on the label users/CI invoke. Do not set
            # rules_rust's experimental_enable_sharding on the Rust test
            # binary: that creates an intermediate wrapper that expects a
            # symlink runfiles tree, while this repo intentionally runs with
            # --noenable_runfiles and usually has only a runfiles manifest.
            test_kwargs["shard_count"] = test_shard_count
            test_kwargs["flaky"] = True

        integration_test_binary = test_name + "-bin"
        use_workspace_launcher = test_shard_count or integration_test_use_workspace_launcher or bool(test_file_env)

        # There are four generated integration-test shapes:
        #
        # 1. Unsharded native tests normally remain plain rust_test targets.
        # 2. Sharded and opted-in native tests split into a manual rust_test
        #    binary and an outer workspace_root_test. The outer test action receives Bazel's
        #    sharding environment, resolves the real binary through the
        #    runfiles manifest, and implements stable libtest sharding itself.
        # 3. Windows cross tests always use the workspace_root_test wrapper so
        #    runfile env vars become Windows-native absolute paths before the
        #    Rust process starts.
        # 4. Wine-exec tests reuse the native Rust test binary behind a shared
        #    Linux runner. The runner starts the cross-built Windows exec server
        #    under pinned Wine, injects its URL into the test environment, and
        #    owns cleanup. The outer workspace_root_test resolves the runner,
        #    test, and server from runfiles, sets a Cargo-like cwd, and applies
        #    the native test's shard count.
        if use_workspace_launcher:
            # This target is intentionally a binary-like helper, not the public
            # test target. The wrapper below owns cwd setup, runfile env
            # materialization, sharding, and flaky retry behavior.
            rust_test(
                name = integration_test_binary,
                crate_name = test_crate_name,
                crate_features = crate_features,
                crate_root = test,
                srcs = [test],
                data = native.glob(["tests/**"], allow_empty = True) + integration_test_binaries + integration_test_data_extra,
                compile_data = native.glob(["tests/**"], allow_empty = True) + integration_compile_data_extra,
                aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, normal = True, normal_dev = True, replacements = replacements),
                deps = test_deps,
                # Bazel has emitted both `codex-rs/<crate>/...` and
                # `../codex-rs/<crate>/...` paths for `file!()`. Strip either
                # prefix so Insta records Cargo-like metadata such as `core/tests/...`.
                rustc_flags = rustc_flags_extra + WINDOWS_RUSTC_LINK_FLAGS + [
                    "--remap-path-prefix=../codex-rs=",
                    "--remap-path-prefix=codex-rs=",
                ],
                rustc_env = rustc_env,
                target_compatible_with = WINDOWS_GNULLVM_INCOMPATIBLE,
                tags = test_tags + ["manual"],
            )

            workspace_root_test(
                name = test_name,
                chdir_workspace_root = bool(test_shard_count),
                env = test_env,
                # CARGO_BIN_EXE_* values are rlocation paths at analysis time.
                # The launcher rewrites them to absolute paths at execution
                # time so tests keep working after chdir_workspace_root and on
                # manifest-only platforms.
                runfile_env = test_cargo_env_runfiles,
                test_bin = ":" + integration_test_binary,
                test_threads = test_threads,
                workspace_root_marker = "//codex-rs/utils/cargo-bin:repo_root.marker",
                target_compatible_with = WINDOWS_GNULLVM_INCOMPATIBLE,
                **test_kwargs
            )
        else:
            # For unsharded tests, the direct rust_test rule is still fine:
            # there is no rules_rust sharding wrapper to bypass, and env can
            # use rlocation paths directly because the test starts under
            # Bazel's normal test environment.
            rust_test(
                name = test_name,
                crate_name = test_crate_name,
                crate_features = crate_features,
                crate_root = test,
                srcs = [test],
                data = native.glob(["tests/**"], allow_empty = True) + integration_test_binaries + integration_test_data_extra,
                compile_data = native.glob(["tests/**"], allow_empty = True) + integration_compile_data_extra,
                aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, normal = True, normal_dev = True, replacements = replacements),
                deps = test_deps,
                # Bazel has emitted both `codex-rs/<crate>/...` and
                # `../codex-rs/<crate>/...` paths for `file!()`. Strip either
                # prefix so Insta records Cargo-like metadata such as `core/tests/...`.
                rustc_flags = rustc_flags_extra + WINDOWS_RUSTC_LINK_FLAGS + [
                    "--remap-path-prefix=../codex-rs=",
                    "--remap-path-prefix=codex-rs=",
                ],
                rustc_env = rustc_env,
                env = integration_test_cargo_env,
                target_compatible_with = WINDOWS_GNULLVM_INCOMPATIBLE,
                **test_kwargs
            )

        if run_tests_with_wine_exec:
            wine_test_name = test_name.removesuffix("-test") + "-wine-exec-test"
            native_test_binary = ":" + (integration_test_binary if use_workspace_launcher else test_name)
            wine_test_binaries = dict(wine_host_binaries)

            wine_exec_server = wine_test_name + "-windows-exec-server"
            foreign_platform_binary(
                name = wine_exec_server,
                binary = "//codex-rs/exec-server/testing:exec-server",
                extra_rustc_flags = WINDOWS_GNULLVM_RUSTC_LINK_FLAGS,
                platform = "//:windows_x86_64_gnullvm",
                tags = ["manual"],
                target_compatible_with = [
                    "@platforms//cpu:x86_64",
                    "@platforms//os:linux",
                ],
                testonly = True,
                visibility = ["//visibility:private"],
            )
            wine_test_binaries["wine-windows-exec-server"] = ":" + wine_exec_server
            wine_runtime = wine_test_runtime(wine_test_binaries)
            wine_runfile_env = dict(wine_runtime.runfile_env)
            wine_runfile_env.update(test_file_env)
            wine_runfile_env[native_test_binary] = "CODEX_WINE_EXEC_TEST_BINARY"

            wine_test_kwargs = {}
            wine_test_kwargs.update(integration_test_kwargs)
            if test_shard_count:
                wine_test_kwargs["shard_count"] = test_shard_count
                wine_test_kwargs["flaky"] = True

            # The Wine runner is a binary rather than a rust_test, but it still
            # needs a Cargo-like cwd, Bazel sharding, and absolute runfile paths.
            # `workspace_root_test` establishes all three before Wine starts.
            workspace_root_test(
                name = wine_test_name,
                data = wine_runtime.data,
                env = test_env,
                runfile_env = wine_runfile_env,
                test_bin = "//codex-rs/exec-server/testing:wine-exec-test-runner",
                workspace_root_marker = "//codex-rs/utils/cargo-bin:repo_root.marker",
                target_compatible_with = WINE_TEST_TARGET_COMPATIBLE_WITH,
                # This wrapper has no Rust sources and transitions a data
                # dependency to a Windows toolchain the lint does not register.
                tags = test_tags + ["no-argument-comment-lint"],
                **wine_test_kwargs
            )

        windows_cross_test_kwargs = {}
        windows_cross_test_kwargs.update(integration_test_kwargs)
        if test_shard_count:
            windows_cross_test_kwargs["shard_count"] = test_shard_count
            windows_cross_test_kwargs["flaky"] = True

        rust_test(
            name = windows_cross_test_binary,
            crate_name = test_crate_name,
            crate_features = crate_features,
            crate_root = test,
            srcs = [test],
            data = native.glob(["tests/**"], allow_empty = True) + integration_test_binaries + integration_test_data_extra,
            compile_data = native.glob(["tests/**"], allow_empty = True) + integration_compile_data_extra,
            aliases = crate_aliases(crate_data, RESOLVED_PLATFORMS, normal = True, normal_dev = True, replacements = replacements),
            deps = test_deps,
            rustc_flags = rustc_flags_extra + WINDOWS_RUSTC_LINK_FLAGS + [
                "--remap-path-prefix=../codex-rs=",
                "--remap-path-prefix=codex-rs=",
            ],
            rustc_env = rustc_env,
            env = integration_test_cargo_env,
            target_compatible_with = WINDOWS_GNULLVM_ONLY,
            tags = test_tags + ["manual"],
        )

        workspace_root_test(
            name = test_name + "-windows-cross",
            chdir_workspace_root = False,
            env = integration_test_cargo_env,
            runfile_env = test_cargo_env_runfiles,
            test_bin = ":" + windows_cross_test_binary,
            workspace_root_marker = "//codex-rs/utils/cargo-bin:repo_root.marker",
            target_compatible_with = WINDOWS_GNULLVM_ONLY,
            tags = test_tags,
            **windows_cross_test_kwargs
        )

def _integration_test_target_name(name, test_path):
    test_file_stem = test_path.removeprefix("tests/").removesuffix(".rs")
    test_name = name + "-" + test_file_stem.replace("/", "-")
    return test_name if test_name.endswith("-test") else test_name + "-test"

def _test_shard_count(test_shard_counts, test_name):
    shard_count = test_shard_counts.get(test_name)
    if shard_count == None:
        return None

    if shard_count < 1:
        fail("test_shard_counts[{}] must be a positive integer".format(test_name))

    return shard_count
