"""Retain the real locked Hepta checkout as declared producer input files.

This repository acquisition uses Bazel 9.0.0's Git worker and its host-Git
prerequisite. It is not the native build action or a hermetic Git toolchain.
The future producer must consume :checkout, including its real Git metadata,
and run the unchanged HEAD/clean checks with separately declared action tools.
"""

load("@bazel_tools//tools/build_defs/repo:git_worker.bzl", "git_repo")

_REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
_REMOTE = "https://github.com/TrillionniumFoundation/Hepta"
_TARGET = "x86_64-unknown-linux-gnu"

_BUILD = """# Generated outside the unmodified Git worktree.
package(default_visibility = ["//visibility:public"])

filegroup(
    name = "checkout",
    srcs = glob(
        ["checkout/**", "checkout/.git/**"],
        allow_empty = False,
    ),
    tags = ["manual"],
)
"""

def _hia_hepta_repository_impl(ctx):
    lock = json.decode(ctx.read(ctx.attr.toolchain_lock))
    if lock.get("repository") != _REMOTE or lock.get("revision") != _REVISION or lock.get("target") != _TARGET:
        fail("Hepta source repository must match the exact hia/toolchain.json pin and target")
    if ctx.attr.remote != _REMOTE or ctx.attr.commit != _REVISION:
        fail("Hepta source acquisition cannot override the locked remote or revision")
    if ctx.attr.tag or ctx.attr.branch or ctx.attr.shallow_since or ctx.attr.strip_prefix:
        fail("Hepta source acquisition requires the exact commit without a tag, branch, or stripped checkout")
    if ctx.attr.init_submodules or ctx.attr.recursive_init_submodules:
        fail("The locked Hepta tree has no submodules")

    # The upstream worker creates a genuine repository, fetches the fixed
    # commit, resets its worktree, cleans it, and reads the actual HEAD.
    # Standard git_repository subsequently deletes .git; this rule does not.
    checkout = ctx.path("checkout")
    actual = git_repo(ctx, str(checkout))
    if actual.commit.strip() != _REVISION:
        fail("Fetched Hepta HEAD differs from the locked revision")
    if not ctx.path("checkout/.git/HEAD").exists or not ctx.path("checkout/.git/index").exists:
        fail("Hepta acquisition did not retain a real Git checkout")

    # Neither Bazel bookkeeping nor a generated BUILD file belongs inside the
    # checkout: either would change the producer's untracked-file admission.
    # The fixed tree contains no BUILD/BUILD.bazel package boundaries or links.
    ctx.file("BUILD.bazel", _BUILD)
    ctx.file("source-acquisition.json", json.encode_indent({
        "schema": "codex.hia.bazel-source-acquisition.v1",
        "revision": actual.commit.strip(),
        "remote": _REMOTE,
        "target": _TARGET,
        "checkout": "checkout",
        "git_metadata_retained": True,
        "repository_fetch_uses_host_git": True,
        "native_production_executed": False,
    }) + "\n")
    # Git metadata (for example its index and reflogs) can differ by fetch host.
    # Do not claim byte-reproducible repository output or a native qualification.

hia_hepta_repository = repository_rule(
    implementation = _hia_hepta_repository_impl,
    attrs = {
        "toolchain_lock": attr.label(allow_single_file = True, mandatory = True),
        # These attributes are the pinned upstream Git worker's actual API.
        # The implementation rejects changes to the source/checkout policy.
        "remote": attr.string(default = _REMOTE),
        "commit": attr.string(default = _REVISION),
        "tag": attr.string(default = ""),
        "branch": attr.string(default = ""),
        "shallow_since": attr.string(default = ""),
        "strip_prefix": attr.string(default = ""),
        "init_submodules": attr.bool(default = False),
        "recursive_init_submodules": attr.bool(default = False),
        "verbose": attr.bool(default = False),
    },
    doc = "Acquire the exact Hepta pin with its real Git metadata outside Bazel bookkeeping.",
)
