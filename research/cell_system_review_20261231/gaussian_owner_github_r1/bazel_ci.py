#!/usr/bin/env python3
"""Bound the original two Bazel lock recipes to this gate's private cache."""
import hashlib
import json
import os
from pathlib import Path
import sys

EXPECTED_SHA = "7668a95db1250f12c40407251e4e203b4ec8bf39bc495d2f485b2d8c99048694"
EXPECTED_BYTES = 65942537


def require(value, message):
    if not value:
        raise ValueError(message)


root = Path(os.environ["GAUSSIAN_OWNER_RESOURCE_ROOT"]).resolve(strict=True)
real = Path(os.environ["GAUSSIAN_REAL_BAZEL"]).resolve(strict=True)
require(real == root / "tools/bazel-real", "exact private Bazel executable")
state = real.stat()
require(real.is_file() and state.st_size == EXPECTED_BYTES, "pinned Bazel size")
with real.open("rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
after = real.stat()
require(digest == EXPECTED_SHA and
        (after.st_dev, after.st_ino, after.st_mode, after.st_size, after.st_mtime_ns, after.st_ctime_ns) ==
        (state.st_dev, state.st_ino, state.st_mode, state.st_size, state.st_mtime_ns, state.st_ctime_ns),
        "pinned Bazel bytes")
args = sys.argv[1:]
if args == ["--version"]:
    os.execv(real, [str(real), "--version"])
require("mod" in args, "only original mod-deps lock recipes")
at = args.index("mod")
start, command = args[:at], args[at:]
cache = {
    "--repository_cache": str(root / "bazel-cache/repositories"),
    "--repo_contents_cache": str(root / "bazel-cache/contents"),
    "--disk_cache": str(root / "bazel-cache/disk"),
}
allowed_start = {
    "--batch", "--host_jvm_args=-Xmx1g",
    "--output_user_root=" + str(root / "bazel-cache/output"),
    "--noexperimental_remote_repo_contents_cache",
}
require(all(x in allowed_start for x in start), "original startup options must match finite profile")
require(command[:2] == ["mod", "deps"], "original lock command")
rest = command[2:]
mode = [x for x in rest if x.startswith("--lockfile_mode=")]
require(len(mode) == 1 and mode[0] in ("--lockfile_mode=update", "--lockfile_mode=error"),
        "exact update or error lock mode")
allowed = {mode[0], *(key + "=" + value for key, value in cache.items())}
require(len(rest) == len(set(rest)) and all(x in allowed for x in rest),
        "no alternate lock/build/remote invocation")
argv = [str(real), "--batch", "--host_jvm_args=-Xmx1g",
        "--output_user_root=" + str(root / "bazel-cache/output"),
        "--noexperimental_remote_repo_contents_cache", "mod", "deps", mode[0],
        *(key + "=" + value for key, value in cache.items())]
print(json.dumps({"schema": "hepta.gaussian.bazel-lock-launch.v1",
                  "original_argv": args, "bounded_argv": argv,
                  "tool_sha256": digest, "retry": 0}), flush=True)
os.execv(real, argv)
