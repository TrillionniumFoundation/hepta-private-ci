"""Runs an unchanged Rust test harness after initializing a pristine Wine prefix."""

def _initialized_wine_test_impl(ctx):
    executable = ctx.actions.declare_file(ctx.label.name)
    ctx.actions.symlink(
        output = executable,
        target_file = ctx.executable.runner,
        is_executable = True,
    )
    test_environment = ctx.attr.test[RunEnvironmentInfo]
    environment = dict(test_environment.environment)
    environment["CARGO_BIN_EXE_wine-test-body"] = "{}/{}".format(
        ctx.workspace_name,
        ctx.executable.test.short_path,
    )
    runfiles = ctx.runfiles(files = [ctx.executable.runner, ctx.executable.test])
    runfiles = runfiles.merge_all([
        ctx.attr.runner[DefaultInfo].default_runfiles,
        ctx.attr.test[DefaultInfo].default_runfiles,
    ])
    return [
        DefaultInfo(executable = executable, runfiles = runfiles),
        RunEnvironmentInfo(
            environment = environment,
            inherited_environment = test_environment.inherited_environment,
        ),
    ]

initialized_wine_test = rule(
    implementation = _initialized_wine_test_impl,
    attrs = {
        "runner": attr.label(
            default = Label("//bazel/rules/testing/wine:wine-prefix-runner"),
            executable = True,
            cfg = "target",
        ),
        "test": attr.label(
            mandatory = True,
            executable = True,
            cfg = "target",
            providers = [RunEnvironmentInfo],
        ),
    },
    test = True,
)
