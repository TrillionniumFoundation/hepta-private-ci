"""One frozen numerical verification; immutable inputs and append/fsync case records."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import traceback
import mpmath as mp
sys.path.append(str(Path(__file__).resolve().parent.parent))
from edge_comparisons import run_edges
from physical_edges import run_refusals
from path_reference import exact
from verify_profiles import run_profiles


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
        stream.flush()
        os.fsync(stream.fileno())


class Recorder:
    def __init__(self, path, tolerance):
        self.stream = path.open("x", encoding="utf-8")
        self.tolerance = mp.mpf(tolerance)
        self.counts, self.maximum_errors = Counter(), {}
        self.failures, self.identities = [], set()
        self.numerical_comparisons, self.predicates, self.paths = 0, 0, 0

    def emit(self, kind, name, observed, pairs=None, exact_checks=None):
        identity = (kind, name)
        if identity in self.identities:
            raise ValueError("Duplicate case identity")
        self.identities.add(identity)
        comparisons, failed = {}, []
        for label, (actual, expected) in (pairs or {}).items():
            actual, expected = exact(actual), exact(expected)
            finite = bool(mp.isfinite(actual) and mp.isfinite(expected))
            error = abs(actual-expected) if finite else mp.inf
            passed = finite and error <= self.tolerance
            comparisons[label] = {"actual": str(actual), "reference": str(expected),
                                  "absolute_error": str(error), "passed": bool(passed)}
            if finite:
                self.maximum_errors[label] = max(self.maximum_errors.get(label, 0.0), float(error))
            if not passed:
                failed.append(label)
            self.numerical_comparisons += 1
        predicates = {key: bool(value) for key, value in (exact_checks or {}).items()}
        failed.extend(key for key, passed in predicates.items() if not passed)
        self.predicates += len(predicates)
        row = {"kind": kind, "id": name, "passed": not failed, "failed_checks": failed,
               "observed": observed, "comparisons": comparisons, "predicates": predicates}
        self.stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False)+"\n")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.counts[kind] += 1
        self.paths += len(observed.get("paths", []))
        if failed:
            self.failures.append({"kind": kind, "id": name, "checks": failed})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=False, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    recorder = None
    try:
        protocol_bytes = args.protocol.read_bytes()
        actual_protocol_sha = hashlib.sha256(protocol_bytes).hexdigest()
        if actual_protocol_sha != args.protocol_sha256:
            raise ValueError("Protocol identity mismatch")
        protocol = json.loads(protocol_bytes)
        folder = Path(__file__).resolve().parent
        before = {name: digest(folder/name) for name in protocol["source_sha256"]}
        save(args.output/"ATTEMPT.json",
             {"started_utc": started, "source_commit": args.source_commit,
              "protocol_sha256": actual_protocol_sha, "source_before": before,
              "python": platform.python_version(), "mpmath": mp.__version__,
              "pid": os.getpid(), "scientific_retries": 0,
              "model_calls": 0, "content_reads": 0, "fit_calls": 0})
        if before != protocol["source_sha256"]:
            raise ValueError("Source identity mismatch")
        if platform.python_version() != protocol["python"] or mp.__version__ != protocol["mpmath"]:
            raise ValueError("Required numerical environment is not present")
        with mp.workdps(protocol["decimal_precision"]):
            recorder = Recorder(args.output/"CASES.jsonl", protocol["absolute_tolerance"])
            run_profiles(recorder)
            run_edges(recorder)
            run_refusals(recorder)
        after = {name: digest(folder/name) for name in protocol["source_sha256"]}
        counts = dict(recorder.counts)
        counts_match = (counts == protocol["expected_kinds"] and
                        recorder.paths == protocol["expected_full_paths"] and
                        recorder.numerical_comparisons == protocol["expected_numerical_comparisons"] and
                        recorder.predicates == protocol["expected_predicates"])
        result = {"schema": "direct-ce-logmoment-independent-reference-v1",
                  "complete": counts_match, "passed": counts_match and
                  not recorder.failures and before == after,
                  "record_count": sum(counts.values()), "kinds": counts,
                  "numerical_comparisons": recorder.numerical_comparisons,
                  "boolean_predicates": recorder.predicates, "full_paths": recorder.paths,
                  "failures": recorder.failures, "maximum_absolute_errors": recorder.maximum_errors,
                  "source_commit": args.source_commit, "source_before": before,
                  "source_after": after, "protocol_sha256": actual_protocol_sha,
                  "started_utc": started, "ended_utc": datetime.now(timezone.utc).isoformat(),
                  "absolute_tolerance": protocol["absolute_tolerance"],
                  "model_calls": 0, "content_reads": 0, "fit_calls": 0,
                  "scope": "Finite known-law CE/logmoment profiles; no content, fit, or uniform float guarantee"}
        save(args.output/"RESULT.json", result)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False), flush=True)
        return 0 if result["passed"] else 1
    except Exception as exc:
        failure = {"started_utc": started, "ended_utc": datetime.now(timezone.utc).isoformat(),
                   "exception": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc(),
                   "partial_records": 0 if recorder is None else sum(recorder.counts.values()),
                   "automatic_retry": False}
        save(args.output/"FAILURE.json", failure)
        print(json.dumps(failure, ensure_ascii=False), file=sys.stderr, flush=True)
        return 1
    finally:
        if recorder is not None:
            recorder.stream.close()


if __name__ == "__main__":
    raise SystemExit(main())
