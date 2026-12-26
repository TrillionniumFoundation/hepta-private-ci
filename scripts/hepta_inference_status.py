#!/usr/bin/env python3
"""Retain exact-candidate observations; never infer qualification from source presence.

Write to an artifact directory, not the source tree (a commit cannot contain its
own SHA). These are repository CI observations, not independent acceptance.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

REQUIRED = (
    "candidate",
    "setup",
    "format",
    "infer_core",
    "worker",
    "agentd",
    "binary",
    "binary_smoke",
    "experimental",
    "all_targets",
    "clippy",
    "clean_tree",
)
RESULTS = {"success", "failure", "cancelled", "skipped", "not_run"}
OWNERS = ("infer_core", "worker", "agentd")
PACKAGE_STEPS = ("candidate", "workspace", "setup", "tests", "clean_tree")
BOUNDARY_STEPS = ("candidate", "workspace", "setup", "tests", "clippy", "clean_tree")
SCOPED_OWNERS = ("binary", "contracts", "native_core", "runtime_owner")
STATIC_STEPS = (
    "candidate",
    "workspace",
    "setup",
    "format",
    "binary_tests",
    "binary",
    "binary_smoke",
    "check_default",
    "experimental",
    "all_targets",
    "clippy",
    "clippy_default",
    "clippy_experimental",
    "contract_tests",
    "local_owner_lint",
    "clean_tree",
)


def scope_requirements(scope: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Select an explicit partial lane; it never certifies another owner."""
    if scope == "owners":
        return REQUIRED, OWNERS
    if scope in OWNERS:
        return PACKAGE_STEPS, (scope,)
    if scope == "static":
        return STATIC_STEPS, ("binary", "contracts")
    if scope in ("native_core", "runtime_owner"):
        return BOUNDARY_STEPS, (scope,)
    raise ValueError("unknown qualification scope")


def junit_paths(
    workspace: Path, target_directory: str | None = None
) -> tuple[Path, ...]:
    paths = [workspace / "target" / "nextest" / "local" / "junit.xml"]
    if target_directory:
        target = Path(target_directory)
        if not target.is_absolute():
            target = workspace / target
        candidate = target / "nextest" / "local" / "junit.xml"
        if candidate not in paths:
            paths.append(candidate)
    return tuple(paths)


def clear_junit(workspace: Path, target_directory: str | None = None) -> None:
    """Retire only the runner's two exact previous report locations."""
    for path in junit_paths(workspace, target_directory):
        path.unlink(missing_ok=True)


def retain_junit(
    workspace: Path,
    directory: Path,
    owner: str,
    target_directory: str | None = None,
) -> None:
    if owner not in (*OWNERS, *SCOPED_OWNERS):
        raise ValueError("unknown JUnit owner")
    raw_receipts = []
    for path in junit_paths(workspace, target_directory):
        if path.is_file():
            with path.open("rb") as stream:
                raw = stream.read(32 * 1024 * 1024 + 1)
            if len(raw) > 32 * 1024 * 1024:
                raise ValueError("JUnit receipt exceeds 32 MiB")
            raw_receipts.append(raw)
    if not raw_receipts:
        raise ValueError("the executed command did not produce JUnit")
    if any(raw != raw_receipts[0] for raw in raw_receipts[1:]):
        raise ValueError("runner report locations disagree")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{owner}.xml").write_bytes(raw_receipts[0])


def summarize(
    outcomes: dict, required: tuple[str, ...] = REQUIRED
) -> tuple[dict, bool]:
    if not isinstance(outcomes, dict):
        outcomes = {}
    normalized = {}
    for name in required:
        entry = outcomes.get(name, {})
        value = (
            entry.get("outcome", "not_run") if isinstance(entry, dict) else "not_run"
        )
        normalized[name] = (
            value if isinstance(value, str) and value in RESULTS else "failure"
        )
    return normalized, all(value == "success" for value in normalized.values())


def read_junit(directory: Path, owners: tuple[str, ...] = OWNERS) -> tuple[dict, bool]:
    evidence = {}
    for name in owners:
        path = directory / f"{name}.xml"
        item = {"status": "missing", "tests": 0, "failures": 0, "skipped": 0}
        if path.is_file():
            try:
                with path.open("rb") as stream:
                    raw = stream.read(32 * 1024 * 1024 + 1)
                if len(raw) > 32 * 1024 * 1024:
                    raise ValueError("JUnit receipt exceeds 32 MiB")
                root = ET.fromstring(raw)
                for suite in (root, *root.iter("testsuite")):
                    for field in ("failures", "errors", "skipped"):
                        declared = int(suite.get(field, "0"))
                        if declared < 0:
                            raise ValueError("negative JUnit counter")
                        if declared > 0:
                            raise ValueError("JUnit declares non-passing cases")
                cases = list(root.iter("testcase"))
                item = {
                    "status": "observed",
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "tests": len(cases),
                    "failures": sum(
                        case.find("failure") is not None
                        or case.find("error") is not None
                        for case in cases
                    ),
                    "skipped": sum(case.find("skipped") is not None for case in cases),
                }
                if (
                    next(root.iter("error"), None) is not None
                    or next(root.iter("failure"), None) is not None
                ):
                    item["status"] = "failed"
            except (OSError, ValueError, ET.ParseError):
                item["status"] = "invalid"
        evidence[name] = item
    passed = all(
        item["status"] == "observed"
        and item["tests"] > 0
        and item["failures"] == 0
        and item["skipped"] == 0
        for item in evidence.values()
    )
    return evidence, passed


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--junit-dir", type=Path, required=True)
    parser.add_argument(
        "--scope",
        choices=("owners", *OWNERS, "static", "native_core", "runtime_owner"),
        default="owners",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    required, owners = scope_requirements(args.scope)
    outcomes, passed = summarize(
        json.loads(os.environ.get("STEP_RESULTS", "{}")), required
    )
    junit, junit_passed = read_junit(args.junit_dir, owners)
    source = os.environ["SOURCE_SHA"]
    tested = git(root, "rev-parse", "HEAD")
    base = os.environ["BASE_SHA"]
    lane = os.environ["LANE"]
    for sha in (source, base, tested):
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("candidate identities must be complete commit SHAs")
    if lane not in ("source-head", "merge-candidate"):
        raise ValueError("unknown candidate lane")
    tested_tree = git(root, "rev-parse", "HEAD^{tree}")
    if lane == "source-head":
        identity_ok = tested == source
    else:
        identity_ok = tested_tree == git(
            root, "merge-tree", "--write-tree", base, source
        )
    tracked_clean = not git(root, "status", "--porcelain", "--untracked-files=no")
    blob_rows = git(root, "ls-tree", "-r", source).splitlines()
    blobs = {}
    for row in blob_rows:
        metadata, path = row.split("\t", 1)
        mode, kind, sha = metadata.split()
        if kind == "blob":
            blobs[path] = {"git_blob": sha, "mode": mode}
    run = {
        "id": os.environ.get("GITHUB_RUN_ID"),
        "attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "job": os.environ.get("GITHUB_JOB"),
    }
    platform = os.environ.get("RUNNER_OS", "unknown")
    passed = passed and junit_passed and identity_ok and tracked_clean
    result = "success" if passed else "failure"
    record = {
        "schema": "hepta.inference-worker.current-status.v1",
        "qualification_scope": args.scope,
        "scope_completeness": "all three owners"
        if args.scope == "owners"
        else "partial; other jobs remain required",
        "source_head": source,
        "source_tree": git(root, "rev-parse", f"{source}^{{tree}}"),
        "base_head": base,
        "tested_head": tested,
        "tested_tree": tested_tree,
        "source_blob_digests": blobs,
        "blob_digest_scope": "source tree; Git content-addressed blob identity, not SHA-256",
        "lane": lane,
        "candidate_identity_verified": identity_ok,
        "tracked_tree_clean": tracked_clean,
        "last_exact_head_run": run if lane == "source-head" else None,
        "last_merge_candidate_run": run if lane == "merge-candidate" else None,
        "linux_result": result if platform == "Linux" else "not_observed",
        "macos_result": result if platform == "macOS" else "not_observed",
        "lib_test_result": {
            name: outcomes.get(
                name,
                outcomes.get("tests", "not_observed")
                if args.scope == name
                else "not_observed",
            )
            for name in OWNERS
        },
        "binary_test_result": outcomes.get("binary_smoke", "not_observed"),
        "binary_test_scope": "CLI help/argument/deny-path smoke only; not provider execution",
        "experimental_feature_result": outcomes.get("experimental", "not_observed"),
        "binary_compile_result": outcomes.get("binary", "not_observed"),
        "all_target_check_result": outcomes.get("all_targets", "not_observed"),
        "clippy_result": outcomes.get("clippy", "not_observed"),
        "step_results": outcomes,
        "junit_evidence": junit,
        "repository_lane_result": result,
        "real_hardware_result": "not_observed",
        "composition_result": "not_observed_by_this_workflow",
        "independent_acceptance_result": "not_observed",
        "production_implementation": False,
        "activation": False,
        "release": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
