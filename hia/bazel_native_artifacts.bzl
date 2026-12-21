"""Explicit native producer action; execution tools must be registered separately."""

_TOOLCHAIN = Label("//hia:native_producer_toolchain_type")
_TRANSITION = "caller-supplied-transition-v1"
HIA_NATIVE_SUBDIRECTORY = "native"
HiaNativeArtifactsInfo = provider(fields = ["directory", "native_subdirectory"])
_ROLES = {
    "python": "python",
    "git": "git",
    "ld": "linker",
    "objcopy": "objcopy",
    "ar": "archiver",
    "as": "assembler",
}

def _native_tools_impl(ctx):
    executables = {}
    runnable = []
    inputs = [target[DefaultInfo].files for target in ctx.attr.runtime_files]
    for role, attribute in _ROLES.items():
        target = getattr(ctx.attr, attribute)
        provider = target[DefaultInfo].files_to_run
        executable = provider.executable
        if executable == None:
            fail("HIA producer tool {} must be an executable target".format(role))
        if role != "python" and executable.basename != role:
            fail("HIA producer tool {} must retain its actual command basename".format(role))
        executables[role] = executable
        runnable.append(provider)
        inputs.append(target[DefaultInfo].files)
        inputs.append(target[DefaultInfo].default_runfiles.files)
    declared_inputs = depset(transitive = inputs)
    if any([file.is_directory for file in declared_inputs.to_list()]):
        fail("Caller-supplied runtime inputs must enumerate files, not opaque tree artifacts")
    return [platform_common.ToolchainInfo(
        registration_mode = _TRANSITION,
        identity_manifest = ctx.file.identity_manifest,
        executables = executables,
        runnable = runnable,
        inputs = declared_inputs,
    )]

hia_native_tools = rule(
    implementation = _native_tools_impl,
    attrs = {
        attribute: attr.label(executable = True, cfg = "exec", mandatory = True)
        for attribute in _ROLES.values()
    } | {
        "identity_manifest": attr.label(
            allow_single_file = True,
            mandatory = True,
            doc = "Exact role/file/bytes/SHA-256/mode inventory for this explicit transitional registration.",
        ),
        "runtime_files": attr.label_list(
            cfg = "exec",
            allow_files = True,
            doc = "Complete declared runtime closure for the selected executables, including Python's standard library.",
        ),
    },
    doc = "Describe real, fixed execution tools. No host PATH or fallback implementation is supplied.",
)

def _file_path(file):
    return file.path

def _source_rows(files, prefix):
    rows = []
    seen = {}
    for file in sorted(files, key = _file_path):
        if not file.path.startswith(prefix):
            fail("HIA source input escapes its declared root: {}".format(file.path))
        relative = file.path[len(prefix):]
        if not relative or relative.startswith("/") or ".." in relative.split("/") or relative in seen:
            fail("HIA source input has an invalid or duplicate relative path: {}".format(relative))
        seen[relative] = True
        rows.append({"source": file.path, "relative": relative})
    return rows

def _native_artifacts_impl(ctx):
    tools = ctx.toolchains[_TOOLCHAIN]
    sources = ctx.attr.sources[DefaultInfo].files.to_list()
    lock = ctx.file.toolchain_lock
    driver = ctx.file.driver
    if lock not in sources or driver not in sources or driver.dirname != lock.dirname:
        fail("The current producer driver and lock must be in the same declared source group")
    hia = _source_rows(sources, lock.dirname + "/")

    checkout = ctx.attr.hepta_checkout[DefaultInfo].files.to_list()
    heads = [file for file in checkout if file.path.endswith("/checkout/.git/HEAD")]
    if len(heads) != 1:
        fail("The pinned Hepta source must contain one real checkout/.git/HEAD")
    hepta = _source_rows(checkout, heads[0].path[:-len(".git/HEAD")])
    if ".git/index" not in [row["relative"] for row in hepta]:
        fail("The pinned Hepta source must contain its real Git index")

    output = ctx.actions.declare_directory(ctx.label.name)
    report = ctx.actions.declare_file(ctx.label.name + ".action.json")
    plan = ctx.actions.declare_file(ctx.label.name + ".inputs.json")
    ctx.actions.write(plan, json.encode_indent({
        "schema": "codex.hia.bazel-native-action-inputs.v1",
        "hia": hia,
        "hepta": hepta,
        "tools": {role: file.path for role, file in tools.executables.items()},
        "output": output.path,
        "report": report.path,
        "native_subdirectory": HIA_NATIVE_SUBDIRECTORY,
        "registration_mode": tools.registration_mode,
        "tool_identity_manifest": tools.identity_manifest.path,
        "tool_inputs": sorted([file.path for file in tools.inputs.to_list()]),
    }) + "\n")
    ctx.actions.run(
        executable = tools.executables["python"],
        arguments = [ctx.file._launcher.path, plan.path],
        inputs = depset(
            direct = sources + checkout + [ctx.file._launcher, plan, tools.identity_manifest],
            transitive = [tools.inputs],
        ),
        tools = tools.runnable,
        toolchain = _TOOLCHAIN,
        outputs = [output, report],
        use_default_shell_env = False,
        mnemonic = "HiaNativeArtifacts",
        progress_message = "Building locked HIA bootstrap and all native components",
    )
    return [
        DefaultInfo(files = depset([output])),
        OutputGroupInfo(action_manifest = depset([plan, report])),
        HiaNativeArtifactsInfo(directory = output, native_subdirectory = HIA_NATIVE_SUBDIRECTORY),
    ]

hia_native_artifacts = rule(
    implementation = _native_artifacts_impl,
    toolchains = [_TOOLCHAIN],
    attrs = {
        "sources": attr.label(mandatory = True),
        "hepta_checkout": attr.label(mandatory = True),
        "toolchain_lock": attr.label(allow_single_file = True, mandatory = True),
        "driver": attr.label(allow_single_file = True, mandatory = True),
        "_launcher": attr.label(
            allow_single_file = True,
            default = "//hia:bazel_native_action.py",
        ),
    },
    doc = "Build the complete original native-selfhost output with declared source and tools; no seed-only or backend substitution.",
)


def _prebuilt_tool_impl(ctx):
    executable = ctx.actions.declare_file(ctx.label.name)
    ctx.actions.symlink(
        output = executable,
        target_file = ctx.file.src,
        is_executable = True,
    )
    runfiles = ctx.runfiles(files = [ctx.file.src] + ctx.files.runtime_files)
    for target in [ctx.attr.src] + ctx.attr.runtime_files:
        runfiles = runfiles.merge(target[DefaultInfo].default_runfiles)
    return [DefaultInfo(executable = executable, runfiles = runfiles)]

hia_prebuilt_native_tool = rule(
    implementation = _prebuilt_tool_impl,
    executable = True,
    attrs = {
        "src": attr.label(allow_single_file = True, mandatory = True),
        "runtime_files": attr.label_list(allow_files = True),
    },
    doc = "Expose an already supplied real executable and its runtime files; this rule neither finds nor downloads a host tool.",
)

def hia_caller_tools_registration(name, python, git, linker, objcopy, archiver, assembler, identity_manifest, runtime_files):
    """Declare an opt-in transition. The caller must explicitly register this target.

    All executable labels and the complete runtime inventory are required.
    This does not claim hermetic acquisition or exit from the Python/GNU host.
    Nothing here changes the default toolchain registrations or release routes.
    """
    inputs_name = name + "_inputs"
    hia_native_tools(
        name = inputs_name,
        python = python,
        git = git,
        linker = linker,
        objcopy = objcopy,
        archiver = archiver,
        assembler = assembler,
        identity_manifest = identity_manifest,
        runtime_files = runtime_files,
        tags = ["manual"],
    )
    native.toolchain(
        name = name,
        toolchain = ":" + inputs_name,
        toolchain_type = _TOOLCHAIN,
        exec_compatible_with = [
            Label("@platforms//cpu:x86_64"),
            Label("@platforms//os:linux"),
        ],
        target_compatible_with = [
            Label("@llvm//constraints/libc:gnu.2.28"),
            Label("@platforms//cpu:x86_64"),
            Label("@platforms//os:linux"),
        ],
        tags = ["manual"],
        visibility = ["//visibility:public"],
    )
