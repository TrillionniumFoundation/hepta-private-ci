#!/usr/bin/env python3
"""Resume only fix/fmt for the exact archived 19c Agentd source; run no tests."""

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import hepta_cell_ubuntu_qualification as full
import hepta_ci_exec as execution


REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
BRANCH = "refs/heads/research/hepta-agentd-postprocess-20261231-b949"
CONTROL_PARENT = "6fec25dedb550ddb4dd90821d057feab31dd2c3e"
PRODUCTION = "19c13aa380ad337943be7a5924effd766420032a"
PRODUCTION_TREE = "9f3329fbd0198e4968abe551876d750880ed8b89"
FORMAT_BASE = "cd2e213602ab13db218fd2ca5eb43e29c934fc1c"
PREFIX = "research/decentralized_cell_continual_20261229_b949/integration/external_mcp_observation_20261230/qualification_19c13aa"
REQUEST = PREFIX + "/postprocess_only/REQUEST.json"
ADDED_PATHS = frozenset((
    ".github/workflows/hepta-agentd-postprocess-ubuntu.yml",
    "scripts/hepta_agentd_postprocess_ubuntu.py",
    "scripts/test_hepta_agentd_postprocess_ubuntu.py",
    REQUEST,
    PREFIX + "/postprocess_only/SCOPE_ZH.md",
))
CONTROL_PINS = {
    "scripts/hepta_ci_exec.py": "c9434b3a4afb31f80e323d543936386a2fa738de",
    "scripts/hepta_cell_ubuntu_qualification.py": "b381dec2c2dc57ca1ba8085709172495ee9673dd",
    "scripts/hepta_cell_components_ubuntu_qualification.py": "ef05ee35d249363e27b76b88ed9dfd094dcd527a",
    "scripts/test_hepta_nextest_count_noun.py": "896850e326288409bd5145ffb4de06fcb1337019",
    PREFIX + "/singular_count_fix/SOURCE_MANIFEST.json": "8d25e8420598abf85a8ff7f1a8a02651708c7b68",
}
PRODUCTION_PINS = {
    "codex-rs/Cargo.lock": "4f6811961617b3aae4add73e3d1ac53d844937e7",
    "MODULE.bazel.lock": "f936f3864e540dd8e6b80fe80274bfd77b31a08a",
    "justfile": "a215a76cf407ace9715bca39c20497014e7dd4dc",
    "scripts/format.py": "4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb",
    "codex-rs/.config/nextest.toml": "b4d157a15341bce7a32d6a1eb7003787d3ede138",
    "codex-rs/rust-toolchain.toml": "917d2492264a35bc9c0feaef41878d8825870866",
}
FIX = ["just", "fix", "--locked", "-p", "codex-hepta-neuron", "-p", "codex-hepta-agentd",
       "-p", "codex-hepta-infer-worker-host", "-p", "codex-app-server-client"]
FMT = ["just", "fmt", "--base", FORMAT_BASE]


def context(environment, system):
    if (system != "linux" or environment.get("GITHUB_REPOSITORY") != REPOSITORY
            or environment.get("GITHUB_REF") != BRANCH
            or environment.get("GITHUB_EVENT_NAME") != "push"
            or environment.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or environment.get("GITHUB_RUN_ATTEMPT") != "1"
            or re.fullmatch(r"[0-9a-f]{40}", environment.get("GITHUB_SHA", "")) is None):
        raise ValueError("one original hosted push qualification is required")
    return environment["GITHUB_SHA"]


def production_identity(value):
    expected = {"commit": PRODUCTION, "tree": PRODUCTION_TREE,
                "parents": ["6b2307479b6213e1b64a1da1e2cd11a25d4557c6"], "dirty": False}
    if value != expected:
        raise ValueError("postprocessing needs the clean original 19c source")


def scope_rows(raw):
    parts = raw.split(b"\0")
    if not parts or parts[-1] != b"" or (len(parts) - 1) % 2:
        raise ValueError("malformed exact source delta")
    rows = list(zip(parts[:-1:2], parts[1:-1:2]))
    if (len(rows) != len(ADDED_PATHS) or any(status != b"A" for status, _ in rows)
            or {os.fsdecode(path) for _, path in rows} != ADDED_PATHS):
        raise ValueError("only five reviewed postprocess-only additions are allowed")


def pin(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"fixed ordinary file missing: {path}")
    with path.open("rb") as stream:
        raw = stream.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise ValueError("fixed input exceeds retained byte limit")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def fixed_files(root, mapping):
    for name, expected in mapping.items():
        if pin(root / name)["git_blob"] != expected:
            raise ValueError(f"fixed original file differs: {name}")


def archived_inputs(control):
    fixed_files(control, CONTROL_PINS)
    manifest = full.read_json(control / PREFIX / "singular_count_fix/SOURCE_MANIFEST.json")
    if len(manifest["files"]) != 40:
        raise ValueError("complete archived input roster required")
    seen = set()
    for row in manifest["files"]:
        name = row["path"]
        if (name in seen or Path(name).is_absolute() or ".." in Path(name).parts
                or pin(control / name) != {key: row[key] for key in ("bytes", "sha256", "git_blob")}):
            raise ValueError(f"archived original input differs: {name}")
        seen.add(name)
    # This imports only after all retained bytes, including the exact function,
    # have been checked. It parses original logs; it does not execute its tests.
    return importlib.import_module("test_hepta_nextest_count_noun").posthoc()


def paths(output, production):
    control = Path(__file__).resolve().parents[1]
    output = output.resolve()
    production = production.resolve()
    if (not output.is_absolute() or output.is_relative_to(control)
            or output.is_relative_to(production) or control == production):
        raise ValueError("evidence and exact production checkout must remain separate")
    return control, output, production


def initialize(output, production, environment):
    source = context(environment, sys.platform)
    control, output, production = paths(output, production)
    os.chdir(control)
    owner = execution.identity()
    if owner["dirty"] or owner["commit"] != source or owner["parents"] != [CONTROL_PARENT]:
        raise ValueError("postprocess controller must be the clean fixed-parent event source")
    fixed_files(control, CONTROL_PINS)
    os.chdir(production)
    original = execution.identity()
    production_identity(original)
    fixed_files(production, PRODUCTION_PINS)
    output.mkdir(parents=True, exist_ok=True)
    full.write_json(output / "SOURCE.json", {
        "schema": "hepta.agentd-postprocess-only.v1", "control_source": owner,
        "source": original, "production_path": str(production), "control_path": str(control),
        "started_monotonic": time.monotonic(), "total_seconds": full.TOTAL_SECONDS,
        "run_id": environment.get("GITHUB_RUN_ID"), "run_attempt": environment.get("GITHUB_RUN_ATTEMPT"),
        "job": environment.get("GITHUB_JOB"), "locks": {name: full.file_identity(production / name)
            for name in ("codex-rs/Cargo.lock", "MODULE.bazel.lock")},
        "original_workflow_conclusion": "failure", "rust_tests_to_execute": 0,
        "cli_builds_to_execute": 0, "commands": [FIX, FMT],
    }, exclusive=True)


def run(output, production, environment):
    context(environment, sys.platform)
    control, output, production = paths(output, production)
    state = full.read_json(output / "SOURCE.json")
    os.chdir(control)
    if execution.identity() != state["control_source"]:
        raise ValueError("controller changed after initialization")
    scope_rows(subprocess.check_output(["git", "diff", "--name-status", "--no-renames", "-z",
                                      CONTROL_PARENT, "HEAD"], cwd=control))
    prior = archived_inputs(control)
    full.write_json(output / "ORIGINAL_LOG_ADMISSION.json", prior, exclusive=True)
    os.chdir(production)
    production_identity(execution.identity())
    fixed_files(production, PRODUCTION_PINS)
    if execution.git("rev-parse", f"{FORMAT_BASE}^{{commit}}") != FORMAT_BASE:
        raise ValueError("fixed formatter baseline is absent")
    if prior["unchanged_locks"] != state["locks"]:
        raise ValueError("current original locks differ from original tested locks")
    versions = {name: subprocess.check_output(command, text=True).strip()
                for name, command in (("rustc", ["rustc", "-vV"]), ("cargo", ["cargo", "--version"]),
                                      ("just", ["just", "--version"]), ("uv", ["uv", "--version"]))}
    original_tools = full.read_json(control / PREFIX / "terminal/original/TOOLS.json")
    if any(versions[name] != original_tools[name] for name in versions):
        raise ValueError("postprocessing tool versions differ from the original qualification")
    full.write_json(output / "TOOLS.json", versions, exclusive=True)
    os.chdir(production / "codex-rs")
    admitted = {}
    for name, command in (("01-fix", FIX), ("02-fmt", FMT)):
        if name == "02-fmt" and admitted.get("01-fix") != "passed":
            full.blocked(output, (name, command, 0), "original_scoped_fix_not_passed")
            break
        result = full.postprocess(output, name, command, state)
        admitted[name] = result["status"]
        full.write_json(output / "ADMISSIONS.json", admitted)
    if admitted != {"01-fix": "passed", "02-fmt": "passed"}:
        return 1
    full.write_json(output / "RUN_COMPLETE.json", {"postprocess_commands": admitted,
                    "original_workflow_conclusion": "failure", "rust_tests_executed": 0,
                    "cli_builds_executed": 0, "tests_after_fix_or_fmt": False}, exclusive=True)
    return 0


def collect(output, production):
    _, output, production = paths(output, production)
    output.mkdir(parents=True, exist_ok=True)
    if not (output / "SOURCE.json").exists():
        full.write_json(output / "SUMMARY.json", {"status": "not_started", "reason": "no_source_record"})
        return 1
    state = full.read_json(output / "SOURCE.json")
    os.chdir(production)
    after = execution.identity()
    locks = {name: full.file_identity(production / name) for name in state["locks"]}
    patch = subprocess.check_output(["git", "diff", "--binary", "--full-index", "HEAD"])
    (output / "POSTPROCESS.patch").write_bytes(patch)
    changed = {}
    for raw in subprocess.check_output(["git", "diff", "--name-only", "-z", "HEAD"]).split(b"\0"):
        if raw:
            name = os.fsdecode(raw)
            changed[name] = pin(production / name) if (production / name).is_file() else {"exists": False}
    untracked = [os.fsdecode(value) for value in subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard", "-z"]).split(b"\0") if value]
    records = {name: full.read_json(output / f"{name}.json") if (output / f"{name}.json").exists()
               else {"status": "not_started"} for name in ("01-fix", "02-fmt")}
    success = ((output / "RUN_COMPLETE.json").exists() and not untracked
               and after["commit"] == PRODUCTION and locks == state["locks"]
               and all(record.get("status") == "passed" for record in records.values()))
    full.write_json(output / "SUMMARY.json", {
        "schema": "hepta.agentd-postprocess-only.v1", "status": "passed" if success else "failed_or_incomplete",
        "source": state, "after": after, "commands": records, "locks_after": locks,
        "derivative_identity": {"base_commit": PRODUCTION, "base_tree": PRODUCTION_TREE,
            "patch": full.file_identity(output / "POSTPROCESS.patch"), "files": changed,
            "untracked_files": untracked}, "original_workflow_conclusion": "failure",
        "original_rust_tests": 27, "rust_tests_executed": 0, "cli_builds_executed": 0,
        "postprocess_changes_retested": False, "automatic_git_commit_or_push": False,
    })
    return 0 if success else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("initialize", "run", "collect"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--production-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.phase == "initialize":
            initialize(args.output_dir, args.production_dir, os.environ)
            return 0
        if args.phase == "run":
            return run(args.output_dir, args.production_dir, os.environ)
        return collect(args.output_dir, args.production_dir)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        full.write_json(args.output_dir / f"{args.phase}-error.json", {"error": str(error), "phase": args.phase})
        print(f"postprocess-only {args.phase} failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
