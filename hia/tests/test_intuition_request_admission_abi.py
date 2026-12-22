#!/usr/bin/env python3
"""Compare both real request entries with the independently compiled original Rust."""
import sys
sys.dont_write_bytecode = True

from pathlib import Path
import argparse
import hashlib
import json
import time

from intuition_request_admission_dependencies import command, identity, track, write_json
from intuition_request_admission_worker import LIMITS
from intuition_request_admission_oracle import run_originals
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
CALLS_PER_SYMBOL = 3266


def admit_qualification_inputs(root, contract, report):
    rows = contract["qualification_inputs"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("missing complete request qualification inputs")
    seen, actual = set(), []
    for row in rows:
        relative = Path(row["path"])
        if (relative.is_absolute() or not relative.parts or ".." in relative.parts
                or relative.as_posix() != row["path"] or row["path"] in seen):
            raise ValueError("invalid or duplicate request qualification input")
        seen.add(row["path"])
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("request qualification input escapes the source")
        actual.append(track(report, path, row))
        if "git_blob" in row:
            data = path.read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if blob != row["git_blob"]:
                raise ValueError("request qualification Git blob differs")
    report["qualification_inputs"] = actual


def observe_trace(transcript, symbol):
    attempted, completed = 0, 0
    with transcript.open(encoding="ascii") as stream:
        for line in stream:
            value = json.loads(line)
            if value["symbol"] != symbol:
                raise ValueError("native trace contains a different entry")
            if value["event"] == "attempt":
                if value["index"] != attempted or attempted != completed:
                    raise ValueError("native trace attempt order differs")
                attempted += 1
            elif value["event"] == "returned":
                if value["index"] != completed or attempted != completed + 1:
                    raise ValueError("native trace return order differs")
                completed += 1
            else:
                raise ValueError("unknown native trace event")
    if attempted > CALLS_PER_SYMBOL or completed > attempted:
        raise ValueError("native trace exceeds its fixed call budget")
    return attempted, completed


def run_native_entry(work, library, symbol, vectors, report):
    worker = HERE / "intuition_request_admission_worker.py"
    result_path = work / f"{symbol}.result.json"
    transcript = work / f"{symbol}.native.jsonl"
    control_path = work / f"{symbol}.control.json"
    closure = [worker, HERE / "intuition_request_admission_cases.py",
               HERE / "intuition_request_admission_native.py",
               HERE / "intuition_request_admission_dependencies.py",
               library, vectors, work / "original-only-result.json"]
    control = {
        "schema": "codex.hia.intuition-request-native-worker.v1",
        "library": str(library), "symbol": symbol, "vectors": str(vectors),
        "original_result": str(work / "original-only-result.json"),
        "report": str(result_path), "transcript": str(transcript),
        "limits": LIMITS, "inputs": [track(report, path) for path in closure],
    }
    write_json(control_path, control)
    track(report, control_path)
    row = {"library": str(library), "symbol": symbol,
           "attempted": 0, "completed": 0, "verified": 0}
    report["native_symbols"].append(row)
    python = Path(sys.executable).resolve(strict=True)
    track(report, python)
    try:
        command([python, "-B", worker, control_path], work, f"native-{symbol}",
                report, group="native")
        result = json.loads(result_path.read_bytes())
        track(report, result_path)
        if (result["passed"] is not True or result["inputs_unchanged"] is not True
                or result["symbol"] != symbol
                or result["attempted"] != CALLS_PER_SYMBOL
                or result["completed"] != CALLS_PER_SYMBOL
                or result["verified"] != CALLS_PER_SYMBOL):
            raise ValueError("native worker did not complete the fixed comparison")
    finally:
        if transcript.exists():
            row["transcript"] = track(report, transcript)
            row["attempted"], row["completed"] = observe_trace(transcript, symbol)
        if result_path.exists():
            row["worker_result"] = track(report, result_path)
    if row["attempted"] != CALLS_PER_SYMBOL or row["completed"] != CALLS_PER_SYMBOL:
        raise ValueError("partial native request transcript")
    row.update(verified=result["verified"], comparisons=result["comparisons"])


def run(args, report):
    work = args.report.resolve().with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    # The existing admission binds the complete current build, every module's
    # source, raw/namespaced objects and libraries, archives and link receipts.
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    if "intuition_request_admission" not in build["modules"]:
        raise ValueError("the actual current build omits request admission")
    contract_path = hia / "intuition_request_admission.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    if contract["schema"] != "codex.hia.intuition-request-admission-buffer-contract.v3":
        raise ValueError("unknown request admission contract")
    source = track(report, hia / "intuition_request_admission.hepta")
    if (source["bytes"] != contract["source_bytes"]
            or source["sha256"] != contract["source_sha256"]
            or contract["request"]["header_bytes"] != 768
            or contract["request"]["candidate_bytes"] != 216
            or contract["workspace"]["exact_bytes"] != 26048):
        raise ValueError("current request source or borrowed-buffer contract differs")
    admit_qualification_inputs(hia.parent.resolve(), contract, report)
    vectors, _original = run_originals(work, args.rustc, report)
    report.update(original_cases=2850, original_profiles_equal=True,
                  original_count_helper_only=7, native_calls_from_count_helpers=0,
                  native_symbols=[])
    for filename, symbol in [
            ("intuition_request_admission.so", "f0"),
            ("libcodex_hia_intuition_request_admission.so",
             "codex_hia_intuition_request_admission")]:
        run_native_entry(work, directory / filename, symbol, vectors, report)
    if len(report["native_commands"]) != 2:
        raise ValueError("both separately bounded native entries must execute exactly once")
    report["native_calls"] = sum(row["verified"] for row in report["native_symbols"])
    if report["native_calls"] != 6532:
        raise ValueError("both fixed native entries must pass all request/refusal cases")
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists() or args.report.with_suffix(".originals").exists():
        raise ValueError("a fresh qualification report and output directory are required")
    report = {
        "schema": "codex.hia.intuition-request-admission-abi.v3", "passed": False,
        "inputs": {}, "native_calls": 0, "skipped": 0, "retries": 0,
        "whole_product_qualified": False, "consumer_tests_run": False,
        "native_calls_per_symbol_budget": CALLS_PER_SYMBOL,
        "native_calls_total_budget": 6532,
        "original_process_budget": 7, "separate_dependency_process_budget": 2,
        "separate_native_process_budget": 2, "limits_per_native_process": LIMITS,
        "semantic_reference": "Exact 7c8e validator, six original helpers and four complete original type files with real original-lock sha2 0.10.9. Two fresh Rust profiles must reproduce the complete retained vectors before either native entry is called.",
    }
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_dispatch_attempts"] = sum(
            row["attempted"] for row in report.get("native_symbols", []))
        report["native_calls_completed"] = sum(
            row["completed"] for row in report.get("native_symbols", []))
        report["native_calls"] = sum(
            row["verified"] for row in report.get("native_symbols", []))
        report["inputs_unchanged"] = recheck_inputs(report)
        if not report["inputs_unchanged"]:
            report["passed"] = False
            failure = failure or RuntimeError("qualification input changed")
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
