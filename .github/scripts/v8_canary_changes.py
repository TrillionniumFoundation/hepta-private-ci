#!/usr/bin/env python3

"""Decide which V8 canary work is needed for a commit range.

The workflow deliberately has no trigger-level path filters because it is both
directly triggered for pull requests and called by postmerge-ci. Keeping the
patterns here gives those entrypoints one source of truth; unrelated events
still run metadata but skip the expensive build matrices.
"""

import argparse
import re
import subprocess
import tomllib
from fnmatch import fnmatchcase
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
# These patterns replace the old pull_request/push path filters. Include parent
# workflow changes because they can alter whether the canary is invoked.
CANARY_PATH_PATTERNS = {
    ".bazelrc",
    ".github/actions/setup-bazel-ci/**",
    ".github/actions/setup-ci/**",
    ".github/scripts/run_bazel_with_buildbuddy.py",
    ".github/scripts/rusty_v8_bazel.py",
    ".github/scripts/rusty_v8_module_bazel.py",
    ".github/scripts/setup-dev-drive.ps1",
    ".github/scripts/v8_canary_changes.py",
    ".github/workflows/postmerge-ci.yml",
    ".github/workflows/rusty-v8-release.yml",
    ".github/workflows/v8-canary.yml",
    "MODULE.bazel",
    "MODULE.bazel.lock",
    # Explicit Source adapter coverage is also retained beside the package glob.
    "codex-rs/v8-poc/BUILD.bazel",
    "codex-rs/Cargo.toml",
    "codex-rs/v8-poc/**",
    "patches/BUILD.bazel",
    "patches/llvm_*.patch",
    "patches/rules_cc_*.patch",
    "patches/v8_*.patch",
    "third_party/v8/**",
}
# Windows source builds are a narrower, more expensive subset of the canary.
# A V8 version change also requires them even when no path below changed.
WINDOWS_SOURCE_BUILD_PATHS = {
    ".github/actions/setup-ci/**",
    ".github/scripts/rusty_v8_bazel.py",
    ".github/scripts/rusty_v8_module_bazel.py",
    ".github/scripts/setup-dev-drive.ps1",
    ".github/scripts/v8_canary_changes.py",
    ".github/workflows/rusty-v8-release.yml",
    ".github/workflows/v8-canary.yml",
    # This adapter selects the sandbox feature linked on Windows.
    "codex-rs/v8-poc/BUILD.bazel",
}


def matching_canary_paths(changed_files: set[str]) -> set[str]:
    """Return changed paths that require the general V8 build matrix."""
    return {
        path
        for path in changed_files
        if any(fnmatchcase(path, pattern) for pattern in CANARY_PATH_PATTERNS)
    }


def canary_required(
    changed_files: set[str],
    base_v8_version: str | None,
    head_v8_version: str,
    *,
    force: bool = False,
) -> bool:
    """Return whether the general V8 build matrix should run."""
    return (
        force
        or base_v8_version != head_v8_version
        or bool(matching_canary_paths(changed_files))
    )


def matching_windows_source_paths(changed_files: set[str]) -> set[str]:
    """Return changed paths that require Windows rusty_v8 source builds."""
    return {
        path
        for path in changed_files
        if any(fnmatchcase(path, pattern) for pattern in WINDOWS_SOURCE_BUILD_PATHS)
    }


def resolved_v8_version(cargo_lock: bytes) -> str:
    packages = tomllib.loads(cargo_lock.decode()).get("package")
    if not isinstance(packages, list):
        raise ValueError("expected a Cargo.lock package list")
    versions: set[str] = set()
    for package in packages:
        if not isinstance(package, dict) or not isinstance(package.get("name"), str):
            raise ValueError("invalid Cargo.lock package entry")
        if package["name"] == "v8":
            version = package.get("version")
            if not isinstance(version, str) or not re.fullmatch(
                r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?",
                version,
            ):
                raise ValueError("invalid v8 version in Cargo.lock")
            versions.add(version)
    if len(versions) != 1:
        raise ValueError(
            f"expected exactly one resolved v8 version, found: {sorted(versions)}"
        )
    return next(iter(versions))


def windows_source_required(
    changed_files: set[str],
    base_v8_version: str | None,
    head_v8_version: str,
    *,
    force: bool = False,
) -> bool:
    """Return whether Windows must rebuild rusty_v8 from source."""
    return (
        force
        or base_v8_version != head_v8_version
        or bool(matching_windows_source_paths(changed_files))
    )


def git_output(*args: str, root: Path = ROOT) -> bytes:
    return subprocess.check_output(["git", *args], cwd=root)


def v8_version_at_revision(revision: str, *, root: Path = ROOT) -> str:
    return resolved_v8_version(
        git_output("show", f"{revision}:codex-rs/Cargo.lock", root=root)
    )


def historical_v8_version(revision: str, *, root: Path = ROOT) -> str | None:
    # An old tree may predate the lockfile or contain a malformed lock.
    # A Git/object failure is different and must still fail the workflow.
    if not git_output(
        "ls-tree", "--name-only", revision, "--", "codex-rs/Cargo.lock", root=root
    ):
        return None
    lock = git_output("show", f"{revision}:codex-rs/Cargo.lock", root=root)
    try:
        return resolved_v8_version(lock)
    except ValueError:
        return None


def historical_v8_version_at_revision(
    revision: str, *, root: Path = ROOT
) -> str | None:
    """Preserve the Source entrypoint through the strict historical-lock reader.

    An absent or malformed historical lock forces full canaries. Git/object
    failures still propagate, and the candidate HEAD is parsed independently.
    """
    return historical_v8_version(revision, root=root)


def merge_base(base: str, head: str, *, root: Path = ROOT) -> str:
    return git_output("merge-base", base, head, root=root).decode().strip()


def changed_files(base: str, head: str, *, root: Path = ROOT) -> set[str]:
    # Three-dot diff gives PRs merge-base semantics while remaining equivalent
    # to before/after for ordinary linear pushes to main.
    output = git_output(
        "diff",
        "--name-only",
        "--no-renames",
        f"{base}...{head}",
        root=root,
    )
    return set(output.decode().splitlines())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.force:
        # workflow_dispatch has no comparison range, and callers use it as a
        # manual retry path, so it intentionally runs every variant.
        canary = True
        canary_reason = "manual workflow dispatch"
        windows_source = True
        windows_source_reason = "manual workflow dispatch"
    elif not args.base or not args.head:
        raise SystemExit("--base and --head are required unless --force is set")
    else:
        head_version = v8_version_at_revision(args.head)
        files = changed_files(args.base, args.head)
        base_version = historical_v8_version_at_revision(
            merge_base(args.base, args.head)
        )

        matched_canary_paths = sorted(matching_canary_paths(files))
        canary = canary_required(files, base_version, head_version)
        windows_source = windows_source_required(files, base_version, head_version)
        if base_version is None:
            canary_reason = "no usable V8 version in merge-base Cargo.lock"
            windows_source_reason = canary_reason
        elif base_version != head_version:
            canary_reason = f"v8 version changed from {base_version} to {head_version}"
            windows_source_reason = canary_reason
        else:
            canary_reason = (
                ", ".join(matched_canary_paths)
                if matched_canary_paths
                else "no relevant changes"
            )
            matched_windows_paths = sorted(matching_windows_source_paths(files))
            windows_source_reason = (
                ", ".join(matched_windows_paths)
                if matched_windows_paths
                else "no relevant changes"
            )

    print(f"canary_required={str(canary).lower()}")
    print(f"canary_reason={canary_reason}")
    print(f"windows_source_required={str(windows_source).lower()}")
    print(f"windows_source_reason={windows_source_reason}")


if __name__ == "__main__":
    main()
