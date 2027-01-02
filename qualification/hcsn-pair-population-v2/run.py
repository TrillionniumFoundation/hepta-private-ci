#!/usr/bin/env python3
"""One exact-source Pair population qualification; never retry or publish."""

import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def digest(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def snapshot(output, paths, label):
    result = {}
    for path in paths:
        source = ROOT / path
        if not source.is_file():
            result[path] = {"missing": True}
            continue
        target = output / label / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        result[path] = digest(source)
    write_json(output / (label + ".json"), result)
    return result


def summary_counts(record, folder):
    if not record.get("log_file"):
        return {"summary": None}
    raw = (folder / record["log_file"]).read_text(errors="replace")
    text = re.sub(r"\x1b\[[0-9;]*m", "", raw)
    summaries = re.findall(r"Summary[^\n]*?(\d+) tests? run: ([^\n]+)", text)
    if not summaries:
        return {"summary": None}
    total, summary = summaries[-1]
    skipped = re.search(r"(\d+) skipped", summary)
    return {
        "tests_run": int(total),
        "passed": record.get("observed_passed_tests"),
        "failed": record.get("observed_failed_tests"),
        "skipped": int(skipped[1]) if skipped else 0,
        "summary": summary,
        "skip_lines": [line for line in text.splitlines() if re.search(r"\bSKIP\b", line)],
    }


def test_once(ci, output, label, extra):
    folder = output / label
    folder.mkdir()
    os.environ["HCSN_PHASE_PAIR_EVIDENCE_DIR"] = str(folder / "evidence")
    junit = Path(os.environ["CARGO_TARGET_DIR"]) / "nextest/local/junit.xml"
    junit.unlink(missing_ok=True)
    command = [
        "just", "test", "--locked", "-p", "codex-hepta-neuron",
        "--retries", "0", "--status-level", "skip", "--success-output", "immediate",
        *extra,
    ]
    result_file = folder / "command.json"
    timeout = 1800 if label == "targeted" else 900
    code = ci.run(
        result_file, command, minimum_tests=7, timeout_seconds=timeout,
    )
    record = json.loads(result_file.read_text())
    counts = summary_counts(record, folder)
    if junit.is_file():
        shutil.copyfile(junit, folder / "junit.xml")
        counts["junit"] = digest(folder / "junit.xml")
    write_json(folder / "counts.json", counts)
    if label == "targeted" and counts.get("passed") != 7:
        code = code or 1
    return {"exit_code": code, "record": record, "counts": counts}


def quality_once(ci, output, label, command):
    log = output / (label + ".log")
    timeout = 1200 if label == "fix" else 300
    result = ci.execute_logged(command, log, timeout_seconds=timeout)
    result.update(command=command, log_file=log.name, streams="merged stdout and stderr")
    write_json(output / (label + ".json"), result)
    return result


def quality_ok(result):
    return result["returncode"] == 0 and not (
        result["timed_out"] or result["output_limit_exceeded"]
    )


def format_scope(base, allowed):
    formatter = load_module("pair_population_formatter", ROOT / "scripts/format.py")
    groups = formatter.scoped_formatter_groups(
        formatter.changed_paths(base), check=False, base=base,
    )
    selected = []
    for group in groups:
        if group.name != "Rust":
            raise ValueError("format scope contains another language owner: " + group.name)
        for command in group.commands:
            path = Path(command.args[-1]).relative_to(ROOT).as_posix()
            if path not in allowed:
                raise ValueError("format scope leaves the candidate: " + path)
            selected.append(path)
    if set(selected) != set(allowed):
        raise ValueError("formatter did not select all twelve candidate Rust files")
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    frozen = json.loads((HERE / "inputs.json").read_text())
    paths = sorted(frozen["files"])
    output = args.output.resolve()
    if output.is_relative_to(ROOT) or len(paths) != 12:
        parser.error("output must be external and the input set must contain twelve files")
    output.mkdir(parents=True, exist_ok=True)
    with (output / "RUN_STARTED.json").open("x") as stream:
        json.dump({"source": args.source, "status": "running"}, stream)
    report = {"status": "running", "source": args.source, "native_tests_passed": False}
    exit_code = 2
    os.chdir(ROOT)
    try:
        if os.environ.get("GITHUB_RUN_ATTEMPT", "1") != "1":
            raise ValueError("automatic rerun refused; retain the original attempt")
        if not re.fullmatch(r"[0-9a-f]{40}", args.source):
            raise ValueError("source must be an exact commit")
        if git("rev-parse", "HEAD").decode().strip() != args.source:
            raise ValueError("checkout differs from exact source")
        if git("status", "--porcelain", "--untracked-files=normal"):
            raise ValueError("qualification starts only from a clean checkout")
        for path, expected in frozen["files"].items():
            if digest(ROOT / path) != expected:
                raise ValueError("candidate bytes differ: " + path)
        report["tree"] = git("rev-parse", "HEAD^{tree}").decode().strip()
        report["base"] = frozen["base_commit"]
        (output / "tracked-tree.ls-tree.z.gz").write_bytes(
            gzip.compress(git("ls-tree", "-r", "-z", args.source))
        )
        before = snapshot(output, paths, "tested-source")
        snapshot(output, frozen["support_files"], "support-inputs")
        versions = {}
        for name, command in [
            ("rustc", ["rustc", "--version", "--verbose"]),
            ("cargo", ["cargo", "--version"]),
            ("just", ["just", "--version"]),
            ("nextest", ["cargo", "nextest", "--version"]),
        ]:
            result = subprocess.run(
                command, cwd=ROOT / "codex-rs", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
            versions[name] = {"command": command, "exit_code": result.returncode,
                              "output": result.stdout.decode(errors="replace")}
            write_json(output / "tool-versions.json", versions)
            if result.returncode:
                raise RuntimeError("tool version query failed: " + name)
        (output / "candidate-from-base.patch").write_bytes(
            git("diff", "--binary", frozen["base_commit"], args.source, "--", *paths)
        )
        report["formatter_scope"] = format_scope(frozen["base_commit"], paths)
        os.environ.update(
            SOURCE_SHA=args.source, TESTED_SHA=args.source,
            BASE_SHA=frozen["base_commit"], HEPTA_CI_LANE="source-head",
        )
        ci = load_module("pair_population_ci_exec", ROOT / "scripts/hepta_ci_exec.py")
        report["targeted"] = test_once(
            ci, output, "targeted", ["-E", "test(phase_pair_population)"],
        )
        if report["targeted"]["exit_code"]:
            exit_code = report["targeted"]["exit_code"]
            raise RuntimeError("targeted gate failed; no retry or package execution")
        report["package"] = test_once(ci, output, "package", [])
        if report["package"]["exit_code"]:
            exit_code = report["package"]["exit_code"]
            raise RuntimeError("package gate failed; no retry or quality mutation")
        report["native_tests_passed"] = True
        report["fix"] = quality_once(
            ci, output, "fix", ["just", "fix", "-p", "codex-hepta-neuron"],
        )
        format_scope(frozen["base_commit"], paths)
        report["fmt"] = quality_once(
            ci, output, "fmt", ["just", "fmt", "--base", frozen["base_commit"]],
        )
        changed = {
            item.decode() for item in git("diff", "--name-only", "-z", "HEAD", "--").split(b"\0") if item
        }
        if changed - set(paths) or git("ls-files", "--others", "--exclude-standard"):
            raise ValueError("quality edits escaped the twelve-file candidate")
        report["final_bytes_tested"] = all(digest(ROOT / p) == before[p] for p in paths)
        report["quality_commands_succeeded"] = quality_ok(report["fix"]) and quality_ok(report["fmt"])
        exit_code = 0 if report["quality_commands_succeeded"] else 1
        report["status"] = (
            "tests_passed_final_source_unchanged" if report["final_bytes_tested"]
            else "tests_passed_final_source_changed_review_diff"
        ) if exit_code == 0 else "quality_failed"
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
        report["status"] = "failed"
    finally:
        report["exit_code"] = exit_code
        report["final_source"] = snapshot(output, paths, "final-source")
        (output / "post-test-fix-format.patch").write_bytes(git("diff", "--binary", "HEAD", "--"))
        (output / "final-from-base.patch").write_bytes(
            git("diff", "--binary", frozen["base_commit"], "--", *paths)
        )
        report["no_tests_after_quality_commands"] = True
        report["automatically_published"] = False
        write_json(output / "SUMMARY.json", report)
        print(json.dumps(report, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
