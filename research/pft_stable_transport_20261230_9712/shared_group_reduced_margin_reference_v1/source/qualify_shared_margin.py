"""One new synthetic qualification only. This source has not been executed."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

PINS = {
    "shared_margin.py": (27191, "fe7dc38da1e2e42efc6c3a0da1dab6ff1855e13880691e80039944fee97a4b55"),
    "LITERAL_FIXTURES_V1.json": (23442, "a2beac7ddc8fe3816345946b74459f09be3a6aa2df18364e11393f8baf9094eb"),
}
API_CAP, PER_FIXTURE_WORK, TOTAL_WORK, REPORT_CAP = 32, 4096, 65536, 262144
STATE = {"schema": "pft.shared-reduced-margin.qualification.v1",
         "status": "entered", "api_attempted": 0, "api_returned": 0,
         "api_rejected": 0, "assertions_attempted": 0, "assertions_passed": 0,
         "total_admitted_arithmetic": 0, "records": [],
         "io": {"read_attempted": 0, "read_returned": 0, "read_completed": 0,
                "bytes_read": 0, "write_attempted": 0, "write_returned": 0,
                "bytes_written": 0},
         "scope": {"synthetic_test_only": True, "model_calls": 0,
                   "production_router_or_owner_calls": 0, "old_suite_calls": 0,
                   "historical_weights_identified": False},
         "whole_process_cost": None}


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("ascii")


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def ensure(ok, label):
    STATE["assertions_attempted"] += 1
    if not ok:
        raise AssertionError(label)
    STATE["assertions_passed"] += 1


def read_bound(path, cap):
    STATE["io"]["read_attempted"] += 1
    with open(path, "rb") as stream:
        raw = stream.read(cap + 1)
        STATE["io"]["read_returned"] += 1
        STATE["io"]["bytes_read"] += len(raw)
    if len(raw) > cap:
        raise ValueError("FILE_BYTE_CAP")
    STATE["io"]["read_completed"] += 1
    return raw


def read_sources(base):
    found = {}
    for name, (size, digest) in PINS.items():
        raw = read_bound(base / name, size)
        ensure(len(raw) == size and sha256(raw).hexdigest() == digest, "SOURCE_PIN:" + name)
        found[name] = raw
    own = read_bound(Path(__file__), 16384)
    found[Path(__file__).name] = own
    return found


def deadline(_signum, _frame):
    raise TimeoutError("QUALIFICATION_WALL_30S")


def controls(core, fixture):
    ensure(fixture["expected_api_calls"] == 32
           and fixture["expected_returns"] == 22
           and fixture["expected_rejections"] == 10, "FIXED_COUNTS")

    def call(label, api, problem, cert, expected_error, expected):
        ensure(STATE["api_attempted"] < API_CAP, "API_CAP")
        STATE["api_attempted"] += 1
        raw = canonical(problem)
        cert_raw = None if cert is None else canonical(cert)
        before = identity(raw)
        cert_before = None if cert_raw is None else identity(cert_raw)
        trace = {}
        record = {"label": label, "api": api, "problem_before": before,
                  "certificate_before": cert_before,
                  "expected_error": expected_error, "expected_result": expected}
        try:
            try:
                if api == "solve_group":
                    result = core[api](raw, trace)
                else:
                    result = core[api](raw, cert_raw, trace)
                STATE["api_returned"] += 1
                record["result"] = result
                record["outcome"] = "returned"
            except core["InputRejected"] as error:
                STATE["api_rejected"] += 1
                record.update(outcome="rejected", error_type=type(error).__name__,
                              error=str(error))
                result = None
            if expected_error is not None:
                ensure(record["outcome"] == "rejected"
                       and record["error"] == expected_error, label + ":EXPECTED_ERROR")
            else:
                ensure(record["outcome"] == "returned", label + ":EXPECTED_RETURN")
                if api == "solve_group":
                    ensure(result["status"] == expected["status"], label + ":STATUS")
                    ensure(result["certificate"] == expected["certificate"],
                           label + ":LITERAL_CERTIFICATE")
                else:
                    ensure(result["status"] == "verified"
                           and result["conclusion"] == expected["conclusion"],
                           label + ":VERIFIED")
                    ensure(result["certificate_sha256"] == cert_before["sha256"],
                           label + ":CERTIFICATE_PIN")
                ensure(result["scope"]["actual_model_or_source_ancestry_verified"] is False
                       and result["scope"]["stored_float32_or_native_margin_verified"] is False,
                       label + ":SCOPE")
            ensure(trace["attempted"] == trace["admitted"] == trace["returned"]
                   == trace["validated"], label + ":ARITHMETIC_COUNTS")
            ensure(trace["admitted"] <= PER_FIXTURE_WORK, label + ":FIXTURE_WORK_BOUND")
            STATE["total_admitted_arithmetic"] += trace["admitted"]
            ensure(STATE["total_admitted_arithmetic"] <= TOTAL_WORK, "TOTAL_FIXED_WORK")
            record["passed"] = True
        except Exception as error:
            record.update(passed=False, failure_type=type(error).__name__, failure=str(error))
            raise
        finally:
            record["problem_after"] = identity(raw)
            record["certificate_after"] = None if cert_raw is None else identity(cert_raw)
            record["input_bytes_unchanged"] = (
                record["problem_after"] == before
                and record["certificate_after"] == cert_before)
            record["trace"] = trace
            STATE["records"].append(record)
            ensure(record["input_bytes_unchanged"], label + ":INPUT_IMMUTABLE")

    for case in fixture["positive_or_infeasible"]:
        call(case["id"] + ":solve", "solve_group", case["problem"], None, None,
             {"status": case["expected_status"], "certificate": case["expected_certificate"]})
        call(case["id"] + ":verify_literal", "verify_group", case["problem"],
             case["expected_certificate"], None, {"conclusion": case["expected_status"]})
    for case in fixture["invalid_problems"]:
        call(case["id"], "solve_group", case["problem"], None, case["expected_error"], None)
    for case in fixture["invalid_certificates"]:
        call(case["id"], "verify_group", case["problem"], case["certificate"],
             case["expected_error"], None)
    ensure(STATE["api_attempted"] == API_CAP
           and STATE["api_returned"] == 22 and STATE["api_rejected"] == 10, "FINAL_API_COUNTS")
    ensure(len(STATE["records"]) == API_CAP
           and all(record["passed"] for record in STATE["records"]), "ALL_FIXED_RECORDS")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if sys.platform != "linux":
        raise RuntimeError("LINUX_REQUIRED")
    root = Path(args.out)
    root.mkdir(parents=False, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    available = os.sched_getaffinity(0)
    if not available:
        raise RuntimeError("NO_ALLOWED_CPU")
    os.sched_setaffinity(0, {min(available)})
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(30)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    STATE["runtime"] = {"python": sys.version, "executable": sys.executable,
                        "platform": sys.platform, "affinity": sorted(os.sched_getaffinity(0)),
                        "cpu_soft_seconds": 15, "cpu_hard_seconds": 20,
                        "address_space_bytes": 256 << 20, "wall_alarm_seconds": 30}
    base = Path(__file__).resolve().parent
    sources = None
    exit_code = 1
    try:
        sources = read_sources(base)
        STATE["sources_before"] = {name: identity(raw) for name, raw in sources.items()}
        namespace = {"__name__": "shared_margin_frozen_reference",
                     "__file__": str(base / "shared_margin.py")}
        code = compile(sources["shared_margin.py"], namespace["__file__"], "exec")
        exec(code, namespace)
        fixture = json.loads(sources["LITERAL_FIXTURES_V1.json"].decode("ascii"))
        controls(namespace, fixture)
        STATE["status"] = "passed"
        exit_code = 0
    except Exception as error:
        STATE.update(status="failed", error_type=type(error).__name__, error=str(error))
    finally:
        if sources is not None:
            try:
                after = read_sources(base)
                STATE["sources_after"] = {name: identity(raw) for name, raw in after.items()}
                ensure(STATE["sources_after"] == STATE["sources_before"], "SOURCE_POST_IDENTITY")
            except Exception as error:
                STATE.update(status="failed", post_error_type=type(error).__name__,
                             post_error=str(error))
                exit_code = 1
        STATE["observed_body_wall_seconds"] = time.monotonic() - start_wall
        STATE["observed_body_cpu_seconds"] = time.process_time() - start_cpu
        STATE["cost_scope"] = (
            "Observed body interval includes source reads and controls through post-check; "
            "excludes final JSON encoding/write/stdout and process startup/teardown. "
            "Whole-process CPU/RSS/terminal require an external supervisor.")
    raw = canonical(STATE)
    if len(raw) > REPORT_CAP:
        raise RuntimeError("REPORT_CAP_NO_TRUNCATION")
    STATE["io"]["write_attempted"] += 1
    # The frozen report is a pre-write snapshot; final I/O is not retroactively inserted.
    with open(root / "QUALIFICATION_RESULT.json", "xb") as stream:
        written = stream.write(raw)
        STATE["io"]["write_returned"] += 1
        STATE["io"]["bytes_written"] += written
        if written != len(raw):
            raise OSError("SHORT_REPORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    signal.alarm(0)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
