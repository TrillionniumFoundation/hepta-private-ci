#!/usr/bin/env python3
"""Partition the original macOS Bazel build/test roster and verify receipts."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


ORIGINAL_QUERY = (
    "//... except //third_party/v8:all except //codex-rs/v8-poc:v8-poc-unit-tests"
)
PLATFORMS = {
    "aarch64-apple-darwin": ("xcode-27", "arm64", 4),
    "x86_64-apple-darwin": ("macos-15-intel", "x86_64", 2),
}


def parse_rules(data):
    root = ET.fromstring(data)
    if root.tag != "query":
        raise ValueError("Bazel query did not return a query document")
    rules = {}
    for rule in root:
        if rule.tag != "rule":
            raise ValueError(f"Unexpected target kind in rule roster: {rule.tag}")
        label = rule.attrib["name"]
        if label in rules or "\n" in label or "\r" in label:
            raise ValueError(f"Invalid or duplicate target: {label!r}")
        rules[label] = {
            "kind": rule.attrib["class"],
            "tags": [
                tag.attrib["value"] for tag in rule.findall("list[@name='tags']/string")
            ],
        }
    return rules


def query_rules(repository, directory, name, expression):
    query_file = directory / f"{name}.query"
    query_file.write_text(expression + "\n", encoding="utf-8")
    # Query files keep large workspaces below the host's argument-size limit.
    result = subprocess.run(
        [
            sys.executable,
            str(repository / ".github/scripts/run_bazel_with_buildbuddy.py"),
            "--noexperimental_remote_repo_contents_cache",
            "query",
            "--output=xml",
            f"--query_file={query_file}",
        ],
        cwd=repository,
        stdout=subprocess.PIPE,
        check=True,
    )
    (directory / f"{name}.xml").write_bytes(result.stdout)
    return parse_rules(result.stdout)


def effective_roster(rules, expanded_tests):
    # Bazel wildcard patterns drop the exact manual tag. Query does not.
    active = {
        label: rule for label, rule in rules.items() if "manual" not in rule["tags"]
    }
    # test_suite expansion is delegated to Bazel's tests() operator. A manual
    # child explicitly included by a non-manual suite remains effective.
    ordinary_and_tests = {
        label for label, rule in active.items() if rule["kind"] != "test_suite"
    }
    baseline = sorted(ordinary_and_tests | set(expanded_tests))
    if not baseline:
        raise ValueError("The original macOS target roster is empty")
    return baseline, sorted(expanded_tests)


def partitions(targets, count):
    if count < 1 or len(targets) != len(set(targets)):
        raise ValueError("Invalid shard count or duplicate baseline targets")
    shards = [[] for _ in range(count)]
    for target in sorted(targets):
        digest = hashlib.sha256(target.encode("utf-8")).digest()
        shards[int.from_bytes(digest[:8], "big") % count].append(target)
    if any(not shard for shard in shards):
        raise ValueError("An empty shard would provide no validation")
    return shards


def roster_digest(targets):
    return hashlib.sha256(("\n".join(targets) + "\n").encode("utf-8")).hexdigest()


def bazel_options(target, commit, index, temp_root, phase="test"):
    if phase not in ("build", "test"):
        raise ValueError(f"Unexpected macOS shard phase: {phase}")
    options = [
        "--print-failed-action-summary",
        "--print-failed-test-logs",
        "--",
        phase,
        "--skip_incompatible_explicit_targets",
        "--test_tag_filters=-argument-comment-lint",
        "--test_verbose_timeout_warnings",
        f"--build_metadata=COMMIT_SHA={commit}",
        f"--build_metadata=TAG_macos_test_shard={index}",
        f"--test_env=CODEX_BAZEL_MAC_TEST_TMPDIR={temp_root}",
        f"--sandbox_writable_path={temp_root}",
        f"--local_test_jobs={PLATFORMS[target][2]}",
        "--",
    ]
    if phase == "build":
        # Bazel registers timeout reporting only for the test command.
        options.remove("--test_verbose_timeout_warnings")
    return options


def make_plan(repository, directory, count):
    directory.mkdir(parents=True, exist_ok=True)
    rules = query_rules(repository, directory, "original", ORIGINAL_QUERY)
    active = sorted(
        label for label, rule in rules.items() if "manual" not in rule["tags"]
    )
    if not active:
        raise ValueError("No non-manual targets in the original macOS roster")
    expression = "tests(set(" + " ".join(json.dumps(label) for label in active) + "))"
    tests = query_rules(repository, directory, "expanded-tests", expression)
    baseline, test_targets = effective_roster(rules, tests)
    shards = partitions(baseline, count)
    plan = {
        "query": ORIGINAL_QUERY,
        "baseline": baseline,
        "test_targets": test_targets,
        "ordinary_build_targets": sorted(set(baseline) - set(test_targets)),
        "baseline_sha256": roster_digest(baseline),
        "shards": shards,
    }
    (directory / "plan.json").write_text(
        json.dumps(plan, indent=2) + "\n", encoding="utf-8"
    )
    (directory / "baseline.txt").write_text(
        "\n".join(baseline) + "\n", encoding="utf-8"
    )
    for index, selected in enumerate(shards, 1):
        (directory / f"shard-{index}.txt").write_text(
            "\n".join(selected) + "\n", encoding="utf-8"
        )
    print(
        json.dumps(
            {
                "baseline": len(baseline),
                "tests": len(test_targets),
                "ordinary_build_targets": len(plan["ordinary_build_targets"]),
                "shards": [len(shard) for shard in shards],
                "baseline_sha256": plan["baseline_sha256"],
            }
        ),
        flush=True,
    )
    return plan


def disk_usage(directory, phase):
    paths = [
        os.environ.get(name)
        for name in (
            "BAZEL_OUTPUT_BASE",
            "BAZEL_REPOSITORY_CACHE",
            "BAZEL_REPO_CONTENTS_CACHE",
            "RUNNER_TEMP",
        )
    ]
    paths = sorted({path for path in paths if path and Path(path).exists()})
    commands = [["df", "-Pk", "."], *([["du", "-sk", *paths]] if paths else [])]
    lines = []
    for command in commands:
        lines.append("$ " + " ".join(command))
        try:
            result = subprocess.run(
                command,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=60,
                check=False,
            )
            lines.append(result.stdout)
            lines.append(f"diagnostic exit code: {result.returncode}")
        except (OSError, subprocess.TimeoutExpired) as error:
            lines.append(f"Disk diagnostic unavailable: {error}")
    report = "\n".join(lines) + "\n"
    (directory / f"disk-{phase}.txt").write_text(report, encoding="utf-8")
    print(f"::group::macOS shard disk usage {phase}\n{report}::endgroup::", flush=True)


def run_shard(repository, directory, target, commit, index, count):
    if count != 4 or not 1 <= index <= count:
        raise ValueError("macOS validation requires shard 1..4 of exactly four shards")
    runner, machine, _ = PLATFORMS[target]
    if platform.system() != "Darwin" or platform.machine() != machine:
        raise ValueError(f"The {target} shard must execute on its native macOS host")
    checkout = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    if checkout != commit:
        raise ValueError(f"Checkout {checkout} differs from requested commit {commit}")
    directory.mkdir(parents=True, exist_ok=True)
    disk_usage(directory, "before")
    plan = make_plan(repository, directory, count)
    selected = plan["shards"][index - 1]
    temp_root = str(Path(tempfile.mkdtemp(prefix="bz.", dir="/private/tmp")).resolve())
    command = [
        str(repository / ".github/scripts/run-bazel-ci.sh"),
        *bazel_options(target, commit, index, temp_root),
        *selected,
    ]
    # Finish every selected build before starting time-bounded native tests.
    # The wrapper records build and test invocations in separate execution logs.
    build_command = [
        str(repository / ".github/scripts/run-bazel-ci.sh"),
        *bazel_options(target, commit, index, temp_root, phase="build"),
        *selected,
    ]
    receipt = {
        "commit": commit,
        "target": target,
        "runner": runner,
        "shard": index,
        "shard_count": count,
        "baseline": plan["baseline"],
        "baseline_sha256": plan["baseline_sha256"],
        "selected": selected,
        "command": command,
        "build_command": build_command,
        "temp_root": temp_root,
        "build_exit_code": None,
        "test_started": False,
        "exit_code": None,
    }
    receipt_path = directory / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(
        f"::group::macOS shard {index}/{count}: {len(selected)} targets\n"
        + "\n".join(selected)
        + "\n::endgroup::",
        flush=True,
    )
    try:
        receipt["build_exit_code"] = subprocess.run(
            build_command, cwd=repository, check=False
        ).returncode
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        if receipt["build_exit_code"] != 0:
            return receipt["build_exit_code"]
        receipt["test_started"] = True
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        receipt["exit_code"] = subprocess.run(
            command, cwd=repository, check=False
        ).returncode
    finally:
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        disk_usage(directory, "after")
    return receipt["exit_code"]


def verify_receipts(receipts, target, commit, count):
    if count != 4 or len(receipts) != count:
        raise ValueError(f"Expected {count} receipts, found {len(receipts)}")
    baseline = receipts[0]["baseline"]
    if baseline != sorted(set(baseline)):
        raise ValueError("The baseline must contain sorted, unique targets")
    expected = partitions(baseline, count)
    seen = set()
    all_selected = []
    for receipt in receipts:
        index = receipt["shard"]
        if type(index) is not int or not 1 <= index <= count or index in seen:
            raise ValueError("Missing, duplicate or out-of-range shard identity")
        seen.add(index)
        if (
            receipt["target"] != target
            or receipt["commit"] != commit
            or receipt["runner"] != PLATFORMS[target][0]
            or receipt["shard_count"] != count
        ):
            raise ValueError("Receipt platform, commit or shard count mismatch")
        if receipt["baseline"] != baseline or receipt[
            "baseline_sha256"
        ] != roster_digest(baseline):
            raise ValueError("The shards did not use the same original target roster")
        if receipt["selected"] != expected[index - 1]:
            raise ValueError("A shard omitted, duplicated or added targets")
        command = receipt["command"]
        temp_root = receipt["temp_root"]
        if (
            not temp_root.startswith("/private/tmp/bz.")
            or ".." in Path(temp_root).parts
        ):
            raise ValueError("Unexpected native macOS test temporary directory")
        if (
            not command
            or Path(command[0]).name != "run-bazel-ci.sh"
            or command[1:]
            != [*bazel_options(target, commit, index, temp_root), *receipt["selected"]]
        ):
            raise ValueError(
                "Executed test command differs from the required flags or recorded shard"
            )
        build_command = receipt.get("build_command")
        if (
            not build_command
            or Path(build_command[0]).name != "run-bazel-ci.sh"
            or build_command[1:]
            != [
                *bazel_options(target, commit, index, temp_root, phase="build"),
                *receipt["selected"],
            ]
        ):
            raise ValueError("Build command differs from the complete recorded shard")
        if (
            type(receipt.get("build_exit_code")) is not int
            or receipt["build_exit_code"] != 0
            or receipt.get("test_started") is not True
        ):
            raise ValueError("A shard did not finish its build before starting tests")
        if type(receipt["exit_code"]) is not int or receipt["exit_code"] != 0:
            raise ValueError("A shard did not finish Bazel successfully")
        all_selected.extend(receipt["selected"])
    if sorted(all_selected) != baseline:
        raise ValueError("Shard union differs from the original target roster")
    return {
        "commit": commit,
        "target": target,
        "targets": len(baseline),
        "shards": count,
        "baseline_sha256": roster_digest(baseline),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "run", "verify"))
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--target", choices=PLATFORMS)
    parser.add_argument("--commit")
    parser.add_argument("--shard", type=int)
    parser.add_argument("--shard-count", type=int, choices=(4,), default=4)
    args = parser.parse_args()
    if args.mode == "plan":
        make_plan(args.repository.resolve(), args.directory.resolve(), args.shard_count)
        return 0
    if args.target is None or args.commit is None:
        parser.error("run and verify require --target and --commit")
    if args.mode == "run":
        if args.shard is None:
            parser.error("run requires --shard")
        return run_shard(
            args.repository.resolve(),
            args.directory.resolve(),
            args.target,
            args.commit,
            args.shard,
            args.shard_count,
        )
    receipts = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(args.directory.rglob("receipt.json"))
    ]
    print(
        json.dumps(
            verify_receipts(receipts, args.target, args.commit, args.shard_count)
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (
        ValueError,
        KeyError,
        ET.ParseError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"macOS shard validation failed: {error}", file=sys.stderr)
        raise SystemExit(1)
