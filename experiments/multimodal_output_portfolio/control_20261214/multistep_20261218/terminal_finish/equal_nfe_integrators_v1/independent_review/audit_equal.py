#!/usr/bin/env python3
"""Audit stored equal-NFE outputs once; never execute a model or producer module."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
import numpy as np

from audit_accounts import audit_accounts
from audit_io import Recorder, checked, load_inputs, sha
from audit_paths import audit_paths
from audit_quality import audit_quality


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("results", "source-binding", "original-root", "prefix-bundle", "finish-outputs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("manifest-sha256", "source-binding-sha256", "source-commit"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    for value, length in ((args.manifest_sha256, 64), (args.source_binding_sha256, 64),
                          (args.source_commit, 40)):
        if not re.fullmatch("[0-9a-f]{" + str(length) + "}", value):
            parser.error("Full lowercase immutable input digests and reader commit required")
    args.output = args.output.resolve()
    if any(args.output.is_relative_to(root.resolve()) for root in (args.results, args.original_root)):
        parser.error("Reader output must be outside scientific input/result namespaces")
    here = Path(__file__).resolve().parent
    protocol_bytes = (here / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    args.output.mkdir(parents=True, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    started = datetime.now(timezone.utc).isoformat()
    attempt = {"schema": "equal-nfe-independent-audit-attempt-v1",
               "started_utc": started, "reader_source_commit": args.source_commit,
               "protocol_sha256": sha(protocol_bytes),
               "arguments": {key: str(value) for key, value in vars(args).items()}}
    (args.output / "ATTEMPT.json").write_text(json.dumps(attempt, indent=2) + "\n")
    record = Recorder(args.output, protocol["absolute_metric_tolerance"])
    fatal, findings, binding = None, {}, {}

    def deadline(signum, frame):
        raise TimeoutError("Frozen independent-reader wall limit")

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(protocol["runtime"]["inner_wall_seconds"])
    try:
        for name, digest in protocol["source_sha256"].items():
            checked(here / name, digest)
        if (sys.platform != "linux" or sys.byteorder != "little"
                or platform.python_version() != protocol["runtime"]["python"]
                or np.__version__ != protocol["runtime"]["numpy"]):
            raise ValueError("Exact independent reader environment required")
        if any(name in sys.modules for name in (
                "torch", "integrators", "prefix_cursor", "finish_metrics", "run_equal", "reporting")):
            raise ValueError("Producer or model import is outside the independent reader")
        data = load_inputs(args, protocol)
        binding = data["input_binding"]
        (args.output / "INPUT_BINDING.json").write_text(json.dumps(binding, indent=2) + "\n")
        findings.update(audit_paths(data, record))
        findings.update(audit_accounts(data, protocol, record))
        findings.update(audit_quality(data, record))
        actual_counts = dict(Counter(row["category"] for row in record.rows))
        if actual_counts != protocol["expected_check_counts"]:
            raise ValueError("Registered independent check coverage differs: " + repr(actual_counts))
        for name, digest in protocol["source_sha256"].items():
            checked(here / name, digest)
        checked(here / "PROTOCOL.json", sha(protocol_bytes))
        checked(args.results / "artifact-manifest.json", args.manifest_sha256)
        checked(args.source_binding, args.source_binding_sha256)
    except BaseException:
        fatal = traceback.format_exc()
    finally:
        signal.alarm(0)
    failures = [row["case"] for row in record.rows if not row["passed"]]
    result = {
        "schema": "equal-nfe-independent-review-v1", "source_commit": args.source_commit,
        "generation_source_commit": protocol["generation_source_commit"],
        "protocol_sha256": sha(protocol_bytes), "started_utc": started,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "complete": fatal is None and not failures, "failures": failures, "fatal": fatal,
        "checks": len(record.rows), "check_counts": dict(Counter(row["category"] for row in record.rows)),
        "max_absolute_numeric_error": max((row["absolute_error"] for row in record.rows), default=0.0),
        "model_executed": False, "producer_imported": False, "training_steps": 0,
        "python": sys.version, "numpy": np.__version__,
        "wall_seconds_before_publication": time.perf_counter() - start,
        "cpu_seconds_before_publication": time.process_time() - cpu,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "runtime_scope": "Independent artifact reader after imports; not generation latency.",
        "input_binding": binding, **findings,
    }
    if result["wall_seconds_before_publication"] > protocol["runtime"]["inner_wall_seconds"]:
        result["complete"] = False
        result["failures"].append("Independent reader exceeded the frozen inner wall limit")
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
             for p in sorted(args.output.iterdir()) if p.is_file()]
    (args.output / "artifact-manifest.json").write_text(json.dumps(
        {"complete": result["complete"], "files": files}, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in (
        "complete", "checks", "check_counts", "failures", "fatal", "max_absolute_numeric_error",
        "model_executed", "producer_imported", "wall_seconds_before_publication")}, allow_nan=False), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
