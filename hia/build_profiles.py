"""Bind explicit HIA build domains without changing the source checkout.

The closed native producer profile retains every current non-allocator module
and both FD components. The complete GNU profile retains the lock verbatim.
A profile binding is not a native qualification result. Component builders,
preparation/custody readers and Cargo readers keep their original contracts.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

NATIVE_PROFILE = "native-closed-v2"
GNU_PROFILE = "full-selfhost-gnu-v2"
PROFILES = (NATIVE_PROFILE, GNU_PROFILE)
SCHEMA = "codex.hia.build-profile-source.v1"
SOURCE_TOOLCHAIN_SHA256 = (
    "3dc68f59dc03ffe6572e1dbb79791b29f56cca1ea8d8a13285e570f7d61a98a5"
)
OWNED_MODULE = "gaussian_pairwise_frame"
OWNED_MODULES = (OWNED_MODULE, "gaussian_pairwise_forecast")
OWNED_SOURCE_IDENTITIES = {
    OWNED_MODULE: "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4",
    "gaussian_pairwise_forecast": "38bd7789bd7da5d87bab0ffbfd2486f977bca6d0b74ccfa57a6d5ada6394a0a0",
}
OWNED_PROFILE = "libc-calloc-free-v1"
MANIFEST = "source-profile.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def decode(raw):
    def unique(items):
        value = {}
        for key, item in items:
            require(key not in value, "duplicate profile JSON field")
            value[key] = item
        return value

    def finite(value):
        raise ValueError("nonfinite profile JSON value: " + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=finite)


def identity(raw):
    return {
        "bytes": len(raw),
        "sha256": sha(raw),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest(),
    }


def selected_lock(raw, profile):
    require(profile in PROFILES, "unknown HIA build profile")
    require(sha(raw) == SOURCE_TOOLCHAIN_SHA256, "unreviewed source toolchain identity")
    lock = decode(raw)
    require(
        len(lock["modules"]) == 193
        and lock["modules"][-len(OWNED_MODULES) :] == list(OWNED_MODULES),
        "profile requires the complete reviewed source inventory",
    )
    require(
        lock["gaussian_pairwise_allocator_profile"] == OWNED_PROFILE
        and all(
            lock["entry_profiles"][name] == "borrowed-buffers-u32-v1"
            and name not in lock["memory_profiles"]
            for name in OWNED_MODULES
        ),
        "owned profile boundary differs",
    )
    if profile == GNU_PROFILE:
        return raw
    selected = copy.deepcopy(lock)
    for name in reversed(OWNED_MODULES):
        require(selected["modules"].pop() == name, "closed profile exclusion differs")
        del selected["entry_profiles"][name]
    del selected["gaussian_pairwise_allocator_profile"]
    require(len(selected["modules"]) == 191, "closed profile module count differs")
    return (
        json.dumps(selected, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode()


def git(repo, *args):
    environment = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"}
    return subprocess.check_output(
        ["git", "--no-lazy-fetch", "-C", str(repo), *args], env=environment, timeout=60
    )


def regular(path, mode=None):
    path = Path(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        before = os.fstat(source.fileno())
        require(
            stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "profile input is not a single regular file: " + str(path),
        )
        raw = source.read()
        after = os.fstat(source.fileno())
    require(
        (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
            before.st_mode,
        )
        == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_mode)
        and len(raw) == after.st_size,
        "profile input changed during read",
    )
    if mode is not None:
        require(
            bool(after.st_mode & 0o111) == (mode == "100755"),
            "profile input mode differs",
        )
    return raw


def source_state(repo):
    head = git(repo, "rev-parse", "HEAD").decode().strip()
    tree = git(repo, "rev-parse", "HEAD^{tree}").decode().strip()
    rows = {}
    raw_tree = git(repo, "ls-tree", "-rz", "--full-tree", "HEAD", "--", "hia")
    for entry in raw_tree.split(b"\0"):
        if not entry:
            continue
        header, raw_name = entry.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        name = raw_name.decode("utf-8")
        require(
            kind == "blob" and mode in ("100644", "100755"),
            "non-regular tracked HIA input",
        )
        require(
            name.startswith("hia/")
            and ".." not in Path(name).parts
            and name not in rows,
            "invalid tracked HIA path",
        )
        path = repo / name
        require(
            path.resolve(strict=True).is_relative_to(repo),
            "HIA input escapes its source root",
        )
        require(
            all(not parent.is_symlink() for parent in path.parents),
            "linked HIA input directory",
        )
        value = identity(regular(path, mode))
        require(
            value["git_blob"] == blob, "source differs from its exact Git blob: " + name
        )
        rows[name] = {"mode": mode, **value}
    require(
        "hia/toolchain.json" in rows and "hia/build_profiles.py" in rows,
        "profile source is not a complete tracked HIA checkout",
    )
    require(
        rows["hia/build_profiles.py"]["sha256"] == sha(Path(__file__).read_bytes()),
        "profile driver differs from the tracked source",
    )
    for name, expected_sha256 in OWNED_SOURCE_IDENTITIES.items():
        require(
            rows.get("hia/" + name + ".hepta", {}).get("sha256") == expected_sha256,
            "owned source identity differs: " + name,
        )
    lock = decode(regular(repo / "hia/toolchain.json"))
    for name in [*lock["modules"], *lock.get("platform_components", [])]:
        require(
            "hia/" + name + ".hepta" in rows, "missing registered HIA source: " + name
        )
    require(
        git(repo, "rev-parse", "HEAD").decode().strip() == head,
        "source HEAD moved during capture",
    )
    return {"commit": head, "tree": tree, "files": rows}


def manifest(source, selected, profile):
    lock = decode(selected)
    native = profile == NATIVE_PROFILE
    return {
        "schema": SCHEMA,
        "profile": profile,
        "source": source,
        "source_toolchain": source["files"]["hia/toolchain.json"],
        "selected_toolchain": identity(selected),
        "modules": lock["modules"],
        "platform_components": lock.get("platform_components", []),
        "excluded_modules": list(OWNED_MODULES) if native else [],
        "expected_build_mode": "native-selfhost-source-bundle-v1"
        if native
        else "native-selfhost",
        "complete_source_toolchain_selected": not native,
        "all_selected_modules_required": True,
        "source_files_unchanged_except_derived_toolchain": True,
        "historical_qualification_transferred": False,
        "native_qualification_transferred": False,
        "whole_native_delivery_qualified": False,
    }


def expected(repo, profile):
    source = source_state(repo)
    selected = selected_lock(regular(repo / "hia/toolchain.json"), profile)
    return manifest(source, selected, profile), selected


def outside(repo, output):
    require(not output.is_symlink(), "profile output cannot be linked")
    require(
        not output.resolve().is_relative_to(repo),
        "profile output must be outside the source checkout",
    )
    require(
        all(not parent.is_symlink() for parent in output.parents),
        "linked profile output parent",
    )


def prepare(repo, output, profile):
    repo, output = Path(repo).resolve(strict=True), Path(output).absolute()
    outside(repo, output)
    require(not output.exists(), "profile output must be a fresh directory")
    record, selected = expected(repo, profile)
    output.mkdir(mode=0o700, parents=False)
    for name, row in record["source"]["files"].items():
        raw = regular(repo / name, row["mode"])
        require(
            identity(raw) == {key: row[key] for key in ("bytes", "sha256", "git_blob")},
            "source changed before profile copy",
        )
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(selected if name == "hia/toolchain.json" else raw)
        target.chmod(0o755 if row["mode"] == "100755" else 0o644)
    raw = canonical(record)
    (output / MANIFEST).write_bytes(raw)
    verify(repo, output, profile, sha(raw))
    return record


def verify_build(output, record, artifacts):
    build = decode(regular(Path(artifacts) / "build.json"))
    lock = decode(regular(output / "hia/toolchain.json"))
    require(
        build.get("status") == "built" and build.get("compiler_fixed_point") is True,
        "profile needs an actually completed fixed-point build",
    )
    require(
        build.get("build_mode") == record["expected_build_mode"],
        "build used the wrong profile route",
    )
    expected_schema = (
        "codex.hia.native-build.v6"
        if record["profile"] == NATIVE_PROFILE
        else "codex.hia.native-build.v1"
    )
    require(build.get("schema") == expected_schema, "build profile schema differs")
    require(
        canonical(build.get("toolchain")) == canonical(lock)
        and build.get("toolchain_lock_sha256") == record["selected_toolchain"]["sha256"]
        and build.get("compiler_sha256") == lock["bootstrap_sha256"],
        "build/profile lock binding differs",
    )
    require(
        build.get("build_driver_sha256")
        == record["source"]["files"]["hia/build.py"]["sha256"],
        "build/profile driver binding differs",
    )
    require(
        list(build.get("modules", {})) == record["modules"]
        and list(build.get("platform_components", {})) == record["platform_components"],
        "build omitted or added a selected component",
    )
    if record["profile"] == NATIVE_PROFILE:
        require(
            "gaussian_pairwise_allocator_profile" not in build
            and not set(OWNED_MODULES).intersection(build["modules"]),
            "owned component entered the closed build",
        )
        for key, value in (
            ("archive_backend", "native-hia-ar-v1"),
            ("object_naming", "native-hia-elf-name-v2"),
            ("shared_linking", "native-hia-elf-shared-stream-v1"),
            ("source_package_framing", "native-hia-source-package-layout-v1"),
        ):
            require(
                build.get(key) == value,
                "native profile lost its original backend: " + key,
            )
    else:
        require(
            build.get("gaussian_pairwise_allocator_profile") == OWNED_PROFILE,
            "complete GNU profile omitted the owned component",
        )
        for key, value in (
            ("archive_backend", "gnu-ar-crsD"),
            ("object_naming", "gnu-objcopy-f0"),
            ("shared_linking", "gnu-ld-shared"),
        ):
            require(
                build.get(key) == value,
                "complete GNU profile selected another backend: " + key,
            )


def verify(repo, output, profile, expected_sha256, artifacts=None):
    repo, output = Path(repo).resolve(strict=True), Path(output).absolute()
    outside(repo, output)
    require(
        re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None,
        "invalid profile manifest hash",
    )
    raw = regular(output / MANIFEST)
    require(sha(raw) == expected_sha256, "profile manifest identity differs")
    record = decode(raw)
    current, selected = expected(repo, profile)
    require(
        raw == canonical(current),
        "profile differs from the actual current source tuple",
    )
    expected_paths = {*current["source"]["files"], MANIFEST}
    actual_paths = set()
    for path in output.rglob("*"):
        require(not path.is_symlink(), "linked file in profile output")
        if not path.is_dir():
            require(path.is_file(), "non-regular profile output")
            actual_paths.add(path.relative_to(output).as_posix())
    require(actual_paths == expected_paths, "profile output inventory differs")
    for name, row in current["source"]["files"].items():
        content = regular(output / name, row["mode"])
        wanted = identity(selected) if name == "hia/toolchain.json" else row
        require(
            identity(content)
            == {key: wanted[key] for key in ("bytes", "sha256", "git_blob")},
            "projected source bytes differ: " + name,
        )
    if artifacts is not None:
        verify_build(output, record, artifacts)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--expect-manifest-sha256")
    parser.add_argument("--artifacts", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        if args.expect_manifest_sha256 is not None or args.artifacts is not None:
            parser.error("prepare cannot consume a prior manifest or build")
        record = prepare(args.repo, args.output, args.profile)
    else:
        if args.expect_manifest_sha256 is None:
            parser.error("verify requires the exact captured manifest hash")
        record = verify(
            args.repo,
            args.output,
            args.profile,
            args.expect_manifest_sha256,
            args.artifacts,
        )
    print(
        json.dumps(
            {
                "status": "source-profile-bound",
                "profile": record["profile"],
                "source_commit": record["source"]["commit"],
                "manifest_sha256": sha(canonical(record)),
                "module_count": len(record["modules"]),
                "platform_component_count": len(record["platform_components"]),
                "excluded_modules": record["excluded_modules"],
                "whole_native_delivery_qualified": False,
            }
        )
    )


if __name__ == "__main__":
    main()
