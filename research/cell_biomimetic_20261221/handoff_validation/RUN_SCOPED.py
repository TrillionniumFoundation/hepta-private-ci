#!/usr/bin/env python3
"""Run the temporal handoff integration and separate-process cold gates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET


def pin(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def files(root):
    return {str(p.relative_to(root)): pin(p) for p in sorted(root.rglob("*"))
            if p.is_file()} if root.exists() else {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--round", required=True)
    parser.add_argument("--nextest-dir", required=True, type=Path)
    args = parser.parse_args()
    root = args.workspace.resolve()
    evidence = root / "handoff_evidence" / args.round
    evidence.mkdir(parents=True, exist_ok=False)
    retained = evidence / "retained"
    env = dict(os.environ)
    env["PATH"] = str(args.nextest_dir) + os.pathsep + env["PATH"]
    env["RUSTUP_TOOLCHAIN"] = "1.96.0"
    env["CARGO_TARGET_DIR"] = str(root / "target")
    env["HEPTA_TEMPORAL_FIXTURE_ROOT"] = str(retained)
    env["HEPTA_TEMPORAL_COLD_ROOT"] = str(retained)
    source_paths = [p for p in root.rglob("*") if p.is_file()
                    and not {"target", "replay_evidence", "handoff_evidence", ".git"}
                    .intersection(p.relative_to(root).parts)]
    before = {str(p.relative_to(root)): pin(p) for p in sorted(source_paths)}
    (evidence / "SOURCE_MANIFEST.json").write_text(json.dumps(before, indent=2) + "\n")
    receipt = {"schema": "hepta.scalar-credit.handoff-tests.v1", "round": args.round,
               "source_manifest_sha256": pin(evidence / "SOURCE_MANIFEST.json")["sha256"],
               "tool_versions": {}, "commands": [], "started_utc": time.strftime(
                   "%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "scope": "temporal crate only"}
    for tool, prefix in [("cargo", "cargo 1.96.0 "), ("rustc", "rustc 1.96.0 "),
                         ("just", "just 1.58.0"), ("cargo-nextest", "cargo-nextest 0.9.154 ")]:
        command = ["cargo", "nextest", "--version"] if tool == "cargo-nextest" else [tool, "--version"]
        run = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True)
        receipt["tool_versions"][tool] = {"path": shutil.which(tool, path=env["PATH"]),
                                            "exit_code": run.returncode, "stdout": run.stdout,
                                            "stderr": run.stderr}
        if run.returncode or not run.stdout.startswith(prefix):
            (evidence / "RESULT.json").write_text(json.dumps(receipt, indent=2) + "\n")
            raise SystemExit("Unexpected pinned tool version: " + tool)
    common = ["just", "test", "--locked", "--offline", "--config-file",
              "../evidence/nextest-selected-workspace.toml", "--test-threads", "3",
              "--success-output", "final", "-p", "codex-hepta-temporal-durable-research"]
    cold_filter = "test(=training_cold_tests::retained_original_journals_cold_read_without_live_objects) | test(=handoff_tests::retained_candidate_handoff_without_training_or_authority_owners)"
    # Both cold tests reopen the same retained journal; serialize their file locks.
    cold = list(common)
    cold[cold.index("--test-threads") + 1] = "1"
    commands = [("live", common), ("cold", cold + ["--run-ignored", "only", "-E", cold_filter])]
    exit_code = 0
    for phase, command in commands:
        retained_before = files(retained)
        usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter_ns()
        with (evidence / (phase + ".stdout.txt")).open("wb") as out, (evidence / (phase + ".stderr.txt")).open("wb") as err:
            result = subprocess.run(command, cwd=root, env=env, stdout=out, stderr=err)
        elapsed = time.perf_counter_ns() - started
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        item = {"phase": phase, "argv": command, "exit_code": result.returncode,
                "wall_nanos": elapsed, "child_user_seconds": usage_after.ru_utime - usage_before.ru_utime,
                "child_system_seconds": usage_after.ru_stime - usage_before.ru_stime,
                "retained_before": retained_before, "retained_after": files(retained)}
        if phase == "cold":
            item["retained_bytes_unchanged"] = item["retained_before"] == item["retained_after"]
        junit_paths = [root / "target/nextest/local/junit.xml",
                       root / "codex-rs/target/nextest/local/junit.xml"]
        for index, junit in enumerate(junit_paths):
            if not junit.exists():
                continue
            saved = evidence / (phase + ".junit." + str(index) + ".xml")
            shutil.copyfile(junit, saved)
            item["junit"] = pin(saved)
            item["junit_totals"] = ET.fromstring(saved.read_bytes()).attrib
        receipt["commands"].append(item)
        print(json.dumps({"phase": phase, "exit_code": result.returncode,
                          "wall_seconds": elapsed / 1e9, "junit": item.get("junit_totals")}), flush=True)
        if result.returncode:
            exit_code = result.returncode
            break
    after = {str(p.relative_to(root)): pin(p) for p in sorted(source_paths)}
    receipt["source_files_unchanged"] = before == after
    receipt["exit_code"] = exit_code if exit_code else (0 if before == after else 2)
    receipt["all_gates_executed"] = len(receipt["commands"]) == len(commands)
    receipt["completed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (evidence / "RESULT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"result": str(evidence / "RESULT.json"), "exit_code": receipt["exit_code"]}), flush=True)
    raise SystemExit(receipt["exit_code"])


if __name__ == "__main__":
    main()
