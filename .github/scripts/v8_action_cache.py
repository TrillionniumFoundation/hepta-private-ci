#!/usr/bin/env python3
"""Bind optional Bazel action caches to the checked-out V8 compilation inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Mapping


SCHEMA = "hepta-v8-action-cache-v1"
MANIFEST = "compilation-inputs.json"


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def checked_inputs(root: Path, env: Mapping[str, str]) -> dict[str, object]:
    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("V8 cache inputs require a clean checkout")
    tree = git("rev-parse", "HEAD^{tree}")
    if re.fullmatch(r"[0-9a-f]{40}", tree) is None:
        raise ValueError("Invalid source tree identity")
    required = (
        "RUNNER_OS",
        "RUNNER_ARCH",
        "ImageOS",
        "ImageVersion",
        "V8_CACHE_MATRIX",
    )
    if any(not env.get(key) for key in required):
        raise ValueError("Missing V8 cache runner or matrix identity")
    matrix = json.loads(env["V8_CACHE_MATRIX"])
    if not isinstance(matrix, dict) or set(matrix) != {
        "runner",
        "bazel_config",
        "platform",
        "sandbox",
        "target",
        "v8_cpu",
        "variant",
    }:
        raise ValueError("Unexpected V8 cache matrix schema")
    generator = env.get("V8_MKSNAPSHOT_CONFIG")
    if generator not in ("", "v8-native-mksnapshot"):
        raise ValueError("Missing or unsupported V8 generator configuration")
    return {
        "schema": SCHEMA,
        # The complete tree deliberately invalidates even unrelated source edits.
        # It cannot omit a new .bzl file, patch, toolchain, or build input.
        "source_tree": tree,
        "declared_bazel_version": (root / ".bazelversion").read_text().strip(),
        "runner_os": env["RUNNER_OS"],
        "runner_arch": env["RUNNER_ARCH"],
        "image_os": env["ImageOS"],
        "image_version": env["ImageVersion"],
        "matrix": matrix,
        "generator_config": generator,
    }


def namespace(inputs: Mapping[str, object]) -> str:
    return f"{SCHEMA}-{hashlib.sha256(canonical(inputs)).hexdigest()}-"


def verify_manifest(path: Path, inputs: Mapping[str, object]) -> None:
    if path.is_symlink():
        raise ValueError("V8 cache root must not be a symbolic link")
    manifest = path / MANIFEST
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("Restored V8 cache has no regular input manifest")
    if manifest.read_bytes() != canonical(inputs):
        raise ValueError("Restored V8 cache manifest does not match current inputs")


def admit_cache(path: Path, inputs: Mapping[str, object], matched_key: str) -> None:
    if path.is_symlink():
        raise ValueError("V8 cache root must not be a symbolic link")
    if matched_key:
        suffix = matched_key.removeprefix(namespace(inputs))
        if suffix == matched_key or re.fullmatch(r"[0-9]+-[0-9]+", suffix) is None:
            raise ValueError("Restored V8 cache key has a different input identity")
        verify_manifest(path, inputs)
    else:
        if path.exists() and any(path.iterdir()):
            raise ValueError("Unidentified V8 cache bytes exist after a cache miss")
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        (path / MANIFEST).write_bytes(canonical(inputs))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "admit", "check"))
    args = parser.parse_args()
    env = os.environ
    root = Path(env["GITHUB_WORKSPACE"])
    temp = Path(env["RUNNER_TEMP"])
    cache = temp / "hepta-v8-action-cache"
    expected_file = temp / "hepta-v8-action-cache-inputs.json"
    inputs = checked_inputs(root, env)
    if args.operation == "prepare":
        for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
            if re.fullmatch(r"[0-9]+", env.get(key, "")) is None:
                raise ValueError("Missing V8 cache execution identity")
        expected_file.write_bytes(canonical(inputs))
        prefix = namespace(inputs)
        primary = f"{prefix}{env['GITHUB_RUN_ID']}-{env['GITHUB_RUN_ATTEMPT']}"
        with Path(env["GITHUB_OUTPUT"]).open("a") as output:
            output.write(
                f"cache_path={cache}\nkey={primary}\nrestore_prefix={prefix}\n"
            )
    else:
        if expected_file.is_symlink() or expected_file.read_bytes() != canonical(
            inputs
        ):
            raise ValueError("V8 compilation inputs changed after cache preparation")
        if args.operation == "admit":
            admit_cache(cache, inputs, env.get("V8_CACHE_MATCHED_KEY", ""))
        else:
            verify_manifest(cache, inputs)
    print(
        json.dumps({"operation": args.operation, "input_namespace": namespace(inputs)})
    )


if __name__ == "__main__":
    main()
