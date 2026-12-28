"""One original subprocess with create-only v2.1 evidence; never relaunch."""
from pathlib import Path
import argparse
import json
import resource
import sys
import time
from bindings import canonical, require, sha, strict_json, unseal, verified
from collector import Collector, write_json


def no_core_dump():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def parsed_stream(path):
    records = []
    errors = []
    for line_number, raw in enumerate(path.read_bytes().splitlines(), 1):
        try:
            row = strict_json(raw)
            if not isinstance(row, dict):
                raise ValueError("not an object")
            records.append(row)
        except Exception as exc:
            errors.append({"line": line_number, "exception": type(exc).__name__,
                           "message": str(exc)})
    return records, errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--result-dir", type=Path, required=True)
    parser.add_argument("--phase", choices=("left", "right", "aggregate"), required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--left-receipt", type=Path)
    parser.add_argument("--right-receipt", type=Path)
    parser.add_argument("--expected-left-sha256")
    parser.add_argument("--expected-right-sha256")
    args = parser.parse_args()
    start = time.perf_counter_ns()
    started_wall = str(time.time_ns())
    verified(args.root, args.phase, args.freeze_sha256)
    args.result_dir.mkdir(parents=False, exist_ok=False)
    output = args.result_dir / ("aggregate.json" if args.phase == "aggregate"
                                else "receipt_" + args.phase + ".json")
    argv = [sys.executable, "-B",
            str(args.root / ("aggregate.py" if args.phase == "aggregate" else "worker.py")),
            "--root", str(args.root), "--output", str(output),
            "--freeze-sha256", args.freeze_sha256]
    if args.phase == "aggregate":
        require(args.left_receipt is not None and args.right_receipt is not None
                and args.expected_left_sha256 is not None
                and args.expected_right_sha256 is not None, "AGGREGATE_RECEIPTS_REQUIRED")
        argv += ["--left-receipt", str(args.left_receipt),
                 "--right-receipt", str(args.right_receipt),
                 "--expected-left-sha256", args.expected_left_sha256,
                 "--expected-right-sha256", args.expected_right_sha256]
    else:
        argv += ["--side", args.phase]
    kind = "native_finalize" if args.phase == "aggregate" else "native_partial"
    summary_kind = "aggregate_summary" if args.phase == "aggregate" else "worker_summary"
    def validate(stdout, stderr):
        records, errors = parsed_stream(stdout)
        calls = [row for row in records if row.get("kind") == kind]
        summaries = [row for row in records if row.get("kind") == summary_kind]
        require(not errors and len(calls) == 300 and len(summaries) == 1
                and len(records) == 301, "CHILD_RECORD_COUNTS")
        require(stderr.read_bytes() == b"", "UNEXPECTED_CHILD_STDERR")
        summary = summaries[0]
        require(summary["passed"] is True and summary["phase"] == args.phase
                and summary["freeze_sha256"] == args.freeze_sha256
                and summary["observed_native_calls"] == summary["expected_native_calls"] == 300,
                "CHILD_SUMMARY")
        raw = output.read_bytes()
        require(summary["receipt"]["sha256"] == sha(raw)
                and summary["receipt"]["bytes"] == len(raw), "CHILD_RECEIPT_IDENTITY")
        body = unseal(strict_json(raw))
        require(body["observations"] == calls, "CHILD_OBSERVATIONS_DIFFER")
        return {"passed": True, "observed_native_call_records": len(calls),
                "receipt_sha256": sha(raw), "receipt_bytes": len(raw),
                "phase": args.phase, "native_execution_claim_complete": True}
    collector = Collector(args.result_dir / "collected")
    record = collector.run(args.phase, argv, timeout=60.0, preexec_fn=no_core_dump,
                           validate=validate)
    campaign = collector.finish("one fixed native " + args.phase + " subprocess; no retry")
    stdout_path = args.result_dir / "collected" / args.phase / "stdout.bin"
    records, parse_errors = parsed_stream(stdout_path)
    calls = [row for row in records if row.get("kind") == kind]
    passed = record["passed"] and campaign["all_expected_outcomes"]
    summary = {
        "schema": "pft-native-twohost-phase-driver-v1", "phase": args.phase,
        "freeze_sha256": args.freeze_sha256, "expected_native_calls": 300,
        "observed_native_call_records": len(calls),
        "total_native_calls": 300 if passed else None,
        "cannot_exclude_unlogged_native_call": not passed,
        "all_passed": bool(passed), "native_execution_claim_complete": bool(passed),
        "parse_errors": parse_errors, "collector_case_count": campaign["case_count"],
        "started_unix_ns": started_wall, "finished_unix_ns": str(time.time_ns()),
        "post_driver_import_wall_ns": time.perf_counter_ns() - start,
        "subprocess_collector_elapsed_seconds": record["elapsed_seconds"],
        "timing_scope": "driver after Python imports; excludes upload and operator tool RPC",
        "stdout": record["stdout"], "stderr": record["stderr"],
        "automatic_retry": False, "storage_error_can_prevent_this_summary": True,
    }
    write_json(args.result_dir / "driver_summary.json", summary)
    print(canonical(summary).decode(), flush=True)
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
