def _rbe_platform_repo_impl(rctx):
    arch = rctx.os.arch
    if arch in ["x86_64", "amd64"]:
        cpu = "x86_64"
        exec_arch = "amd64"
        image_sha = "0a8e56bfaa3b2e5279db0d3bb2d62b44ba5e5d63a37d97eb8790f49da570af70"
    elif arch in ["aarch64", "arm64"]:
        cpu = "aarch64"
        exec_arch = "arm64"
        image_sha = "136487cc4b7cf6f1021816ca18ed00896daed98404ea91dc4d6dd9e9d1cf9564"
    else:
        fail("Unsupported host arch for rbe platform: {}".format(arch))

    image = "docker://docker.io/mbolin491/codex-bazel@sha256:" + image_sha
    private_mode = rctx.os.environ.get("HEPTA_RBE_PRIVATE_REGISTRY", "")
    private_image = rctx.os.environ.get("HEPTA_RBE_PRIVATE_IMAGE", "")
    if private_mode or private_image:
        # A separate, source-bound workflow qualifies this exact ARM image.
        # No AMD image is admitted before its own publication and reader gates.
        expected = "ghcr.io/trillionniumfoundation/hepta-rbe-openssh@sha256:c33cb1ebf3c53d71ad8187ff54370ed9440be8649d17e2d91a1d6b66d6644238"
        if private_mode != "true" or exec_arch != "arm64" or private_image != expected:
            fail("Private RBE image is outside the reviewed architecture and digest")
        image = "docker://" + private_image

    rctx.file("BUILD.bazel", """\
platform(
    name = "rbe_platform",
    constraint_values = [
        "@platforms//cpu:{cpu}",
        "@platforms//os:linux",
        "@bazel_tools//tools/cpp:clang",
        "@llvm//constraints/libc:gnu.2.28",
    ],
    exec_properties = {{
        # Ubuntu-based image that includes git, python3, dotslash, and other
        # tools that various integration tests need.
        # Private qualification is an explicit opt-in; ordinary CI keeps its baseline.
        "container-image": "{image}",
        "Arch": "{arch}",
        "OSFamily": "Linux",
    }},
    visibility = ["//visibility:public"],
)
""".format(
        cpu = cpu,
        arch = exec_arch,
        image = image,
    ))

rbe_platform_repository = repository_rule(
    implementation = _rbe_platform_repo_impl,
    environ = ["HEPTA_RBE_PRIVATE_REGISTRY", "HEPTA_RBE_PRIVATE_IMAGE"],
    doc = "Sets up a platform for remote builds with an Arch exec_property matching the host.",
)
