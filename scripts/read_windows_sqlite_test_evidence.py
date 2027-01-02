#!/usr/bin/env python3
"""Read one captured original libtest transcript; never launch a test."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

CASE = ("local_lease_outbox::outcome_tests::store_tests::"
        "real_sqlite_replay_keeps_per_event_decode_owner_and_transition_error_order")
TARGET = "//codex-rs/hepta-memory:hepta-memory-unit-tests"
SELF = "scripts/read_windows_sqlite_test_evidence.py"
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
SUMMARY = re.compile(
    r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; "
    r"(\d+) ignored; (\d+) measured; (\d+) filtered out; finished in .+$"
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git(repo, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(repo), *args],
        stderr=subprocess.PIPE,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo, output = args.repo.resolve(strict=True), args.output.resolve(strict=True)
    report = {
        "schema": "hepta.windows-sqlite-acl-diagnostic.test-evidence.v1",
        "case": CASE, "target": TARGET, "expected_head": args.expected_head,
        "sources": [], "running": [], "named_starts": [], "summaries": [],
        "execution_observed": False, "completion_observed": False,
        "isolated_test_pass_recorded": False, "errors": [],
        "scope": "Original captured libtest output; no test, model or application is run.",
    }
    try:
        if not re.fullmatch(r"[0-9a-f]{40}", args.expected_head):
            raise ValueError("Expected an immutable external source HEAD")
        if Path(__file__).resolve() != repo / SELF:
            raise ValueError("Checker must execute the frozen checkout source")
        head = git(repo, "rev-parse", "HEAD").decode("ascii").strip()
        if head != args.expected_head or git(repo, "status", "--porcelain=v1", "--untracked-files=all"):
            raise ValueError("Source HEAD or clean checkout mismatch")
        own = (repo / SELF).read_bytes()
        if git(repo, "show", args.expected_head + ":" + SELF) != own:
            raise ValueError("Executed checker differs from committed source bytes")
        report["checker_sha256"] = digest(own)
        run_raw = (output / "RUN.json").read_bytes()
        run = json.loads(run_raw.decode("utf-8-sig"))
        report["run_sha256"] = digest(run_raw)
        if run["expected_head"] != args.expected_head:
            raise ValueError("Run source identity mismatch")
        commands = [c for c in run["commands"] if c["name"] == "test"]
        if run["test_command_attempted"] is not True or len(commands) != 1:
            raise ValueError("Exactly one recorded test command is required")
        command = commands[0]
        required = [TARGET, "--test_arg=" + CASE, "--test_arg=--exact",
                    "--nocache_test_results", "--runs_per_test=1",
                    "--flaky_test_attempts=1", "--test_sharding_strategy=disabled"]
        if any(command["arguments"].count(item) != 1 for item in required):
            raise ValueError("Recorded command does not select the frozen single test")
        report["test_command_exit_code"] = command["exit_code"]
        for stream in ("test.stdout", "test.stderr"):
            with (output / stream).open("rb") as source:
                raw = source.read(64 * 1024 * 1024 + 1)
            if len(raw) > 64 * 1024 * 1024:
                report["sources"].append({"path": stream, "reader_rejected": True})
                raise ValueError("Captured stream exceeds the bounded reader")
            report["sources"].append({"path": stream, "bytes": len(raw), "sha256": digest(raw)})
            for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
                normalized = ANSI.sub("", line)
                evidence = {"stream": stream, "line": number, "text": normalized}
                if re.fullmatch(r"running \d+ tests?", normalized):
                    report["running"].append(evidence)
                named = re.match(r"^test (\S+) \.\.\.", normalized)
                if named:
                    report["named_starts"].append({**evidence, "name": named[1]})
                summary = SUMMARY.fullmatch(normalized)
                if summary:
                    report["summaries"].append({
                        **evidence, "status": summary[1],
                        "passed": int(summary[2]), "failed": int(summary[3]),
                        "ignored": int(summary[4]), "measured": int(summary[5]),
                        "filtered": int(summary[6]),
                    })
        report["execution_observed"] = (
            len(report["running"]) == 1
            and report["running"][0]["text"] == "running 1 test"
            and len(report["named_starts"]) == 1
            and report["named_starts"][0]["name"] == CASE
        )
        if report["execution_observed"] and len(report["summaries"]) == 1:
            item = report["summaries"][0]
            report["completion_observed"] = (
                item["passed"] + item["failed"] == 1
                and item["ignored"] == item["measured"] == 0
                and ((item["status"] == "ok") == (item["passed"] == 1))
            )
            report["isolated_test_pass_recorded"] = (
                report["completion_observed"] and item["passed"] == 1
                and command["exit_code"] == 0 and run["exit_code"] == 0
                and run.get("inputs_unchanged") is True
            )
        if not report["completion_observed"]:
            report["errors"].append("The original output does not prove exactly one completed frozen test")
    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
    with (output / "TEST_EXECUTION.json").open("x", encoding="utf-8", newline="\n") as destination:
        json.dump(report, destination, ensure_ascii=False, sort_keys=True, indent=2)
        destination.write("\n")
    return 0 if report["isolated_test_pass_recorded"] and not report["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
