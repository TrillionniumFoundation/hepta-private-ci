#!/usr/bin/env python3
"""Read preserved C6 logs. Never rerun tests or claim derived data is native JUnit."""
import argparse
import hashlib
import json
import pathlib
import re
import xml.etree.ElementTree as ET

def digest(data):
    return hashlib.sha256(data).hexdigest()

def inspect(root, name):
    folder = root / name
    data = (folder / "gate.log").read_bytes()
    result = json.loads((folder / "RESULT.json").read_bytes())
    start = json.loads((folder / "START.json").read_bytes())
    if digest(data) != result["log_sha256"] or result["source_changes"]:
        raise ValueError("log/source receipt mismatch: " + name)
    text = re.sub(r"\x1b\[[0-9;]*m", "", data.decode())
    pattern = re.compile(
        r"^\s*(?:TRY\s+(?P<attempt>\d+)\s+)?(?P<outcome>PASS|FAIL|SKIP)"
        r"\s+\[\s*(?P<seconds>[0-9.]+)s\]\s+\([^)]*\)"
        r"\s+(?P<binary>\S+)\s+(?P<name>\S+)\s*$"
    )
    attempts = {}
    for line_no, line in enumerate(text.splitlines(), 1):
        match = pattern.fullmatch(line)
        if not match:
            continue
        row = match.groupdict()
        row["attempt"] = int(row["attempt"] or "1")
        key = (row["binary"], row["name"], row["attempt"])
        if key in attempts:
            previous = attempts[key]
            if any(previous[field] != row[field] for field in row):
                raise ValueError("inconsistent repeated attempt summary")
            previous["log_lines"].append(line_no)
        else:
            row["log_lines"] = [line_no]
            attempts[key] = row
    latest = {}
    for row in attempts.values():
        key = row["binary"] + " " + row["name"]
        if key not in latest or row["attempt"] > latest[key]["attempt"]:
            latest[key] = row
    summary_match = re.search(
        r"Summary\s+\[\s*([0-9.]+)s\]\s+(\d+) tests? run:\s*"
        r"(\d+) passed(?:, (\d+) failed)?(?:, (\d+) skipped)?",
        text,
    )
    if summary_match is None:
        raise ValueError("missing real nextest summary")
    elapsed, count, passed, failed, skipped = summary_match.groups()
    summary = {
        "test_seconds": elapsed,
        "run": int(count),
        "passed": int(passed),
        "failed": int(failed or 0),
        "reported_skipped": int(skipped or 0),
    }
    if len(latest) != summary["run"]:
        raise ValueError("case set does not match run count")
    if sum(row["outcome"] == "PASS" for row in latest.values()) != summary["passed"]:
        raise ValueError("PASS set mismatch")
    if sum(row["outcome"] == "FAIL" for row in latest.values()) != summary["failed"]:
        raise ValueError("FAIL set mismatch")
    run_id = re.search(r"Nextest run ID ([0-9a-f-]+)", text).group(1)
    return {
        "source": name + "/gate.log",
        "log_sha256": digest(data),
        "source_manifest_sha256": start["manifest_sha256"],
        "tree": start["tree"],
        "codex_tree": start["codex_tree"],
        "run_id": run_id,
        "exit_code": result["exit_code"],
        "wrapper_elapsed_seconds": result["elapsed_seconds"],
        "summary": summary,
        "attempts": list(attempts.values()),
        "latest_cases": latest,
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    first = inspect(args.root, "gate-attempt1")
    second = inspect(args.root, "gate-attempt2")
    if first["exit_code"] != 100 or first["summary"]["passed"] != 84 or first["summary"]["failed"] != 1:
        raise ValueError("unexpected original qualification")
    if second["exit_code"] != 0 or second["summary"]["passed"] != 1 or second["summary"]["failed"] != 0:
        raise ValueError("unexpected targeted qualification")
    failures = [r for r in first["attempts"] if r["outcome"] == "FAIL"]
    if len(failures) != 2 or {r["attempt"] for r in failures} != {1, 2}:
        raise ValueError("original retries not preserved")
    first_failed = {k for k, r in first["latest_cases"].items() if r["outcome"] == "FAIL"}
    if set(second["latest_cases"]) != first_failed:
        raise ValueError("targeted run did not replace exactly the failed case")
    candidates = [
        json.loads((args.root / version / "MANIFEST.json").read_bytes())
        for version in ("candidate-v1", "candidate-v2")
    ]
    production = [
        {r["path"]: r["sha256"] for r in candidate["files"] if "/src/" in r["path"]}
        for candidate in candidates
    ]
    if production[0] != production[1]:
        raise ValueError("production differs between qualifications")
    native_bytes = (args.root / "gate-attempt2/native-junit.xml").read_bytes()
    native = ET.fromstring(native_bytes)
    native_cases = {
        e.attrib["classname"] + " " + e.attrib["name"]
        for e in native.iter("testcase")
    }
    if native_cases != set(second["latest_cases"]) or native.attrib["uuid"] != second["run_id"]:
        raise ValueError("native JUnit and targeted log mismatch")
    if int(native.attrib["tests"]) != 1 or int(native.attrib["failures"]) != 0:
        raise ValueError("native JUnit result mismatch")
    latest = {}
    for run in (first, second):
        for key, row in run["latest_cases"].items():
            latest[key] = {
                **row, "source_log": run["source"], "log_sha256": run["log_sha256"],
                "run_id": run["run_id"], "source_manifest_sha256": run["source_manifest_sha256"],
            }
    if len(latest) != 85 or any(r["outcome"] != "PASS" for r in latest.values()):
        raise ValueError("latest qualification union mismatch")
    report = {
        "schema": "hepta.c6.case-ledger.DERIVED_FROM_LOG.v1",
        "provenance": "Parsed preserved normal-run stdout; not a native JUnit reconstruction.",
        "single_run_85_pass_claim": False,
        "gate1_native_junit": "Overwritten by gate2 before independent capture; original unavailable.",
        "gate2_native_junit_sha256": digest(native_bytes),
        "production_byte_identical_between_runs": True,
        "original_failed_attempts": 2,
        "original_distinct_failed_cases": 1,
        "latest_distinct_passed_cases": 85,
        "gate1": first,
        "gate2": second,
        "latest_case_qualification": latest,
    }
    with args.output.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    print(json.dumps({
        "output": str(args.output), "sha256": digest(args.output.read_bytes()),
        "bytes": args.output.stat().st_size, "latest_distinct_passed_cases": len(latest),
        "gate1": first["summary"], "gate2": second["summary"],
        "original_failed_attempts": len(failures),
    }))

if __name__ == "__main__":
    main()
