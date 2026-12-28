#!/usr/bin/env python3
"""Build the full Cargo feature graph once, then prove all four test partitions.

This path applies only to the conservative full-workspace fallback. Native
owner selection stays in hepta_ci_dependencies; per-test policy stays in
nextest.toml and execution stays behind just test.
"""

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess

import hepta_ci_dependencies as dependencies
import hepta_ci_exec as executor
import hepta_ci_runtime_binaries as runtime

COUNT = 4
SCHEMA = "hepta.scoped-archive.v1"
ARCHIVE = "tests.tar.zst"
MANIFEST = "manifest.json"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")


def identity(root, tested):
    if not dependencies.OID.fullmatch(tested):
        raise ValueError("expected an exact tested SHA")
    if dependencies.git(root, "rev-parse", "HEAD").decode().strip() != tested:
        raise ValueError("checkout differs from the archived source")
    dependencies.git(root, "diff", "--no-ext-diff", "--quiet", "HEAD", "--")
    return dependencies.git(root, "rev-parse", "HEAD^{tree}").decode().strip()


def external_directory(root, directory):
    directory = directory.resolve()
    if directory.is_relative_to(root.resolve()):
        raise ValueError("archive and execution records must be outside the checkout")
    return directory


def inventory(value):
    """Use nextest's actual filter results, including the unchanged ignore policy."""
    result = []
    for binary, suite in value["rust-suites"].items():
        for name, case in suite["testcases"].items():
            if case["filter-match"]["status"] == "matches" and not case["ignored"]:
                result.append([binary, name])
    return sorted(result)


def validate_coverage(whole, parts):
    if len(parts) != COUNT or not whole or any(not part for part in parts):
        raise ValueError("all four partitions must contain runnable tests")
    flattened = [tuple(test) for part in parts for test in part]
    if len(flattened) != len(set(flattened)):
        raise ValueError("test partitions overlap")
    if sorted(flattened) != sorted(tuple(test) for test in whole):
        raise ValueError("test partitions do not cover the complete inventory")


def list_tests(workspace, arguments):
    result = subprocess.run(
        [
            "cargo",
            "nextest",
            "list",
            "--profile",
            "local",
            "--message-format",
            "json",
            *arguments,
        ],
        cwd=workspace,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return json.loads(result.stdout)


def prepare(root, base, tested, directory):
    tree = identity(root, tested)
    directory = external_directory(root, directory)
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / MANIFEST).exists() or (directory / ARCHIVE).exists():
        raise ValueError("refusing to replace an existing archive")
    selected = dependencies.plan(root, base, tested)
    if not selected["full_workspace"]:
        raise ValueError("archive preparation requires the full-workspace fallback")
    workspace = root / dependencies.WORKSPACE
    helpers = runtime.build_binaries(
        workspace, runtime.binary_plan(selected["packages"])
    )
    includes = []
    for helper in helpers:
        relative = Path(helper["path"]).relative_to(helper["target_directory"])
        helper["relative_path"] = relative.as_posix()
        includes.append(
            "{ path = "
            + json.dumps(relative.as_posix())
            + ', relative-to = "target", on-missing = "error" }'
        )
    config = directory / "archive-includes.toml"
    config.write_text(
        "[profile.local]\narchive.include = [\n" + ",\n".join(includes) + "\n]\n"
    )
    # Archive the intact workspace. No --package, --exclude, or test filter is
    # applied to compilation, so Cargo's workspace feature unification survives.
    subprocess.run(
        [
            "cargo",
            "nextest",
            "archive",
            "--locked",
            "--workspace",
            "--profile",
            "local",
            "--timings",
            "--tool-config-file",
            f"hepta-scoped:{config}",
            "--archive-file",
            str(directory / ARCHIVE),
        ],
        cwd=workspace,
        check=True,
    )
    whole = inventory(list_tests(workspace, ["--locked", "--workspace"]))
    parts = [
        inventory(
            list_tests(
                workspace,
                ["--locked", "--workspace", "--partition", f"hash:{index + 1}/{COUNT}"],
            )
        )
        for index in range(COUNT)
    ]
    validate_coverage(whole, parts)
    # A workspace build can unify more features than a helper-only build. Bind
    # the final archived bytes, not the earlier helper-only compiler output.
    for helper in helpers:
        helper["sha256"] = runtime.file_digest(Path(helper["path"]))
    manifest = {
        "schema": SCHEMA,
        "tested_sha": tested,
        "base_sha": base,
        "tree": tree,
        "packages": selected["packages"],
        "inventory": whole,
        "partitions": parts,
        "helpers": helpers,
        "archive_sha256": runtime.file_digest(directory / ARCHIVE),
        "archive_bytes": (directory / ARCHIVE).stat().st_size,
    }
    if identity(root, tested) != tree:
        raise ValueError("source changed while preparing the archive")
    write_json(directory / MANIFEST, manifest)
    print(
        json.dumps(
            {
                "archive_bytes": manifest["archive_bytes"],
                "tests": len(whole),
                "partition_tests": [len(part) for part in parts],
            },
            sort_keys=True,
        )
    )


def load_manifest(root, base, tested, directory):
    tree = identity(root, tested)
    manifest = json.loads((directory / MANIFEST).read_text())
    if (
        manifest["schema"],
        manifest["tested_sha"],
        manifest["base_sha"],
        manifest["tree"],
    ) != (
        SCHEMA,
        tested,
        base,
        tree,
    ):
        raise ValueError("archive identity does not match this exact candidate")
    validate_coverage(manifest["inventory"], manifest["partitions"])
    return manifest


def relocated_helpers(manifest, target):
    expected = {
        (entry["package"], binary)
        for entry in runtime.binary_plan(manifest["packages"])
        for binary in entry["binaries"]
    }
    actual = [(entry["package"], entry["target"]) for entry in manifest["helpers"]]
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError("archive does not bind every required runtime helper")
    result = []
    for entry in manifest["helpers"]:
        relative = PurePosixPath(entry["relative_path"])
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError("invalid archived helper path")
        path = target.joinpath(*relative.parts).resolve(strict=True)
        if (
            not path.is_relative_to(target)
            or runtime.file_digest(path) != entry["sha256"]
        ):
            raise ValueError("archived runtime helper bytes differ")
        result.append({**entry, "path": str(path), "target_directory": str(target)})
    return result


def run_shard(root, base, tested, directory, results, index):
    if not 0 <= index < COUNT:
        raise ValueError("invalid test partition")
    directory = external_directory(root, directory)
    results = external_directory(root, results)
    manifest = load_manifest(root, base, tested, directory)
    if runtime.file_digest(directory / ARCHIVE) != manifest["archive_sha256"]:
        raise ValueError("archive bytes differ from the manifest")
    extracted = results / f"extracted-{index}"
    extracted.mkdir(parents=True, exist_ok=False)
    partition = f"hash:{index + 1}/{COUNT}"
    listed = list_tests(
        root / dependencies.WORKSPACE,
        [
            "--archive-file",
            str(directory / ARCHIVE),
            "--extract-to",
            str(extracted),
            "--workspace-remap",
            str(root / dependencies.WORKSPACE),
            "--partition",
            partition,
        ],
    )
    expected = manifest["partitions"][index]
    if inventory(listed) != expected:
        raise ValueError("relocated test inventory differs from the planned partition")
    # These two metadata paths are part of nextest's documented archive format.
    # Reuse the extracted build for execution instead of extracting it twice.
    target = (extracted / "target").resolve(strict=True)
    environment = runtime.test_environment(
        relocated_helpers(manifest, target), manifest["packages"], {}
    )
    command = [
        "env",
        *[f"{key}={value}" for key, value in sorted(environment.items())],
        "just",
        "test",
        "--cargo-metadata",
        str(target / "nextest/cargo-metadata.json"),
        "--binaries-metadata",
        str(target / "nextest/binaries-metadata.json"),
        "--target-dir-remap",
        str(target),
        "--workspace-remap",
        str(root / dependencies.WORKSPACE),
        "--partition",
        partition,
    ]
    record_path = results / f"command-{index}.json"
    status = executor.run(
        record_path, command, minimum_tests=len(expected), timeout_seconds=2100
    )
    write_json(
        results / f"shard-{index}.json",
        {
            "index": index,
            "manifest_sha256": runtime.file_digest(directory / MANIFEST),
            "command_record": json.loads(record_path.read_text()),
        },
    )
    return status


def require_jobs(needs):
    if set(needs) != {"prepare", "shard"} or any(
        value.get("result") != "success" for value in needs.values()
    ):
        raise ValueError(
            "both archive preparation and all execution shards must succeed"
        )


def verify_results(root, base, tested, directory, results, needs):
    require_jobs(needs)
    manifest = load_manifest(root, base, tested, directory)
    digest = runtime.file_digest(directory / MANIFEST)
    paths = sorted(results.glob("shard-*.json"))
    if [path.name for path in paths] != [
        f"shard-{index}.json" for index in range(COUNT)
    ]:
        raise ValueError("all four execution receipts are required")
    for index, path in enumerate(paths):
        receipt = json.loads(path.read_text())
        record = receipt["command_record"]
        expected = len(manifest["partitions"][index])
        source = {"commit": tested, "tree": manifest["tree"], "dirty": False}
        if (receipt["index"], receipt["manifest_sha256"]) != (index, digest):
            raise ValueError("shard receipt is bound to another archive or partition")
        if (
            any(
                record.get(key) != value
                for key, value in {
                    "source_sha": tested,
                    "tested_sha": tested,
                    "base_sha": base,
                    "lane": "source-head",
                    "status": "passed",
                    "exit_code": 0,
                    "command_exit_code": 0,
                    "timed_out": False,
                    "output_limit_exceeded": False,
                    "minimum_tests": expected,
                    "observed_failed_tests": 0,
                }.items()
            )
            or type(record.get("observed_passed_tests")) is not int
            or record["observed_passed_tests"] != expected
        ):
            raise ValueError("shard did not complete every selected test")
        for stage in ("before", "after"):
            if any(
                record.get(stage, {}).get(key) != value for key, value in source.items()
            ):
                raise ValueError("shard executed a different or dirty source tree")
        if record["command"][-2:] != ["--partition", f"hash:{index + 1}/{COUNT}"]:
            raise ValueError("execution command used a different partition")
    print(
        f"All {len(manifest['inventory'])} runnable tests covered by four successful partitions."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "run", "verify"))
    parser.add_argument("--base", required=True)
    parser.add_argument("--tested", required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--shard-index", type=int)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if args.mode == "prepare":
        prepare(root, args.base, args.tested, args.directory)
        return 0
    if args.results is None or (args.mode == "run" and args.shard_index is None):
        parser.error("run/verify require results and run requires a shard index")
    if args.mode == "run":
        return run_shard(
            root, args.base, args.tested, args.directory, args.results, args.shard_index
        )
    verify_results(
        root,
        args.base,
        args.tested,
        args.directory,
        args.results,
        json.loads(os.environ["NEEDS"]),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
