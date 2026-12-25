#!/usr/bin/env python3
"""Current complete-build context ABI versus the exact frozen Rust method."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
from pathlib import Path
import sys
import threading
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from agent_run_context_cases import (CASE_COUNT, SYMBOL_CALLS, SYMBOL_COUNTS, SYMBOLS,
    cases, original_input, parse_original_output, result_bytes, schedule)
from agent_run_context_original import (ROOT, admit_sources, bind, command, compile_original,
    digest, finish_available_toolchain, identity, require)
from agent_run_context_report import native_bindings

GUARD_BEFORE = bytes([0xA5]) * 33
GUARD_AFTER = bytes([0xA5]) * 49


def recheck_inputs(report):
    try:
        return all(identity(Path(path))["sha256"] == expected for path, expected in report["inputs"].items())
    except (OSError, ValueError):
        return False


class Guard:
    def __init__(self, body):
        self.body = bytes(body)
        self.before = GUARD_BEFORE + self.body + GUARD_AFTER
        self.raw = (ctypes.c_ubyte * len(self.before)).from_buffer_copy(self.before)
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)


class Probe:
    def __init__(self, library, symbol, stream):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream = stream
        self.lock = threading.Lock()
        self.attempted = self.completed = self.verified = 0
        self.counts = Counter()

    def call(self, call, answers):
        label, raw, capacity, workspace, code, answer_index = call
        source, output, work = Guard(raw), Guard(bytes([0x6D]) * capacity), Guard(workspace)
        expected = output.before
        if answer_index is not None:
            payload = result_bytes(raw, answers[answer_index])
            expected = GUARD_BEFORE + payload + output.body[len(payload):] + GUARD_AFTER
        with self.lock:
            self.attempted += 1
        actual = self.function(source.pointer, len(raw), output.pointer, capacity,
                               work.pointer, len(workspace))
        with self.lock:
            self.completed += 1
        source_after, output_after, work_after = bytes(source.raw), bytes(output.raw), bytes(work.raw)
        verified = (actual == code and source_after == source.before
                    and work_after == work.before and output_after == expected)
        row = {"label": label, "request_hex": raw.hex(), "capacity": capacity,
               "workspace_hex": workspace.hex(), "actual_code": actual, "verified": verified,
               "source_guard_sha256": digest(source_after),
               "workspace_guard_sha256": digest(work_after),
               "output_guard_sha256": digest(output_after),
               "output_hex": output_after[33:33 + capacity].hex()}
        with self.lock:
            self.stream.write(json.dumps(row, sort_keys=True) + "\n")
            self.stream.flush()
            if verified:
                self.verified += 1
                self.counts[label.split("/", 1)[0]] += 1
        require(verified, "native context reply/guard mismatch: " + label)


def run(args, report):
    require(sys.platform == "linux" and args.build_profile == "current-locked",
            "this raw ABI gate requires the original Linux complete-build profile")
    directory = args.library_dir.resolve(strict=True)
    work = args.report.with_suffix(".originals")
    require(not work.exists(), "original output directory must be new")
    work.mkdir(parents=True, mode=0o700)
    # Existing complete-build admission is retained unchanged. It does not compile.
    source_binding = {}
    admit_sources(source_binding)
    report.update(native_bindings(directory))
    for path, expected in source_binding["inputs"].items():
        require(path not in report["inputs"] or report["inputs"][path] == expected,
                "source/native input admissions disagree")
        report["inputs"][path] = expected
    report.update(source_root=str(ROOT), library_directory=str(directory),
                  source_contract=identity(ROOT / "hia/agent_run_context.buffer_contract.json"))
    rows = cases()
    input_path = work / "original-input.txt"
    with input_path.open("xb") as stream:
        stream.write(original_input(rows))
    bind(report, input_path)
    report["original_input"] = identity(input_path)
    pending_error = None
    try:
        binary, compiler, sysroot, before = compile_original(work, args.rustc, report)
        with input_path.open("rb") as source:
            output_path = command(report, work, "rust-execute", [binary], stdin=source)
        answers = parse_original_output(output_path.read_bytes(), len(rows))
        statuses = Counter(answer[0] for answer in answers)
        require(set(statuses) == set(range(7)), "original did not exercise all seven domain statuses")
        report.update(original_cases=len(rows), original_status_counts=dict(statuses),
                      original_output=identity(output_path), original_rust_oracle_executed=True)
        calls = schedule(rows)
        report["native_symbols"] = []
        for filename, symbol in SYMBOLS:
            path = work / (symbol + ".jsonl")
            row = {"filename": filename, "symbol": symbol, "attempted": 0,
                   "completed": 0, "verified": 0, "counts": {}, "transcript_path": str(path)}
            report["native_symbols"].append(row)
            with path.open("x") as stream:
                probe = Probe(directory / filename, symbol, stream)
                try:
                    for call in calls[:-256]:
                        probe.call(call, answers)
                    with ThreadPoolExecutor(max_workers=8) as pool:
                        list(pool.map(lambda call: probe.call(call, answers), calls[-256:]))
                finally:
                    row.update(attempted=probe.attempted, completed=probe.completed,
                               verified=probe.verified, counts=dict(probe.counts))
            row["transcript"] = identity(path)
            require(row["attempted"] == row["completed"] == row["verified"] == SYMBOL_CALLS
                    and row["counts"] == SYMBOL_COUNTS, "native call coverage differs")
        report["native_dispatch_attempts"] = sum(row["attempted"] for row in report["native_symbols"])
        report["native_calls_completed"] = sum(row["completed"] for row in report["native_symbols"])
        report["native_calls"] = sum(row["verified"] for row in report["native_symbols"])
    except BaseException as error:
        pending_error = error
        report.setdefault("original_primary_error", f"{type(error).__name__}: {error}")
        raise
    finally:
        finish_available_toolchain(work, report, pending_error=pending_error)
    require(report["original_cases"] == CASE_COUNT, "original coverage differs")
    report["inputs_unchanged"] = recheck_inputs(report)
    require(report["inputs_unchanged"], "source or native input changed")
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.parent.resolve(strict=True) / args.report.name
    require(not args.report.exists(), "reports are immutable; preserve previous attempts")
    require(not args.report.is_relative_to(ROOT), "raw gate outputs must be outside source")
    started = time.monotonic()
    report = {"schema": "codex.hia.agent-run-context-abi.v1", "passed": False,
              "original_rust_oracle_executed": False, "python_domain_model_used": False,
              "product_runtime_qualification": False, "historical_result_transferred": False,
              "requested_build_profile": args.build_profile, "skipped": 0, "retries": 0,
              "native_dispatch_attempts": 0, "native_calls_completed": 0, "native_calls": 0}
    try:
        run(args, report)
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        report["passed"] = False
    finally:
        for symbol in report.get("native_symbols", []):
            transcript = Path(symbol.pop("transcript_path"))
            try:
                symbol["transcript"] = identity(transcript)
            except (OSError, ValueError) as error:
                symbol["transcript_identity_error"] = f"{type(error).__name__}: {error}"
                report["passed"] = False
        report["native_dispatch_attempts"] = sum(row["attempted"] for row in report.get("native_symbols", []))
        report["native_calls_completed"] = sum(row["completed"] for row in report.get("native_symbols", []))
        report["native_calls"] = sum(row["verified"] for row in report.get("native_symbols", []))
        if "inputs" in report:
            report["inputs_unchanged"] = recheck_inputs(report)
            report["passed"] &= report["inputs_unchanged"]
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
    print(json.dumps({"passed": report["passed"], "report": str(args.report),
                      "native_calls": report["native_calls"]}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
