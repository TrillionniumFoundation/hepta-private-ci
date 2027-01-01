#!/usr/bin/env python3
"""Exercise both actual Cart exports against the independent exact model.

This gate covers the registered borrowed-buffer ABI and synthetic equations.
The original typed Rust owner tests, calibration integration and production
activation remain separate obligations.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

if sys.flags.optimize:
    raise RuntimeError("Cart qualification requires non-optimized Python")

from control_cart_cases import (
    CAPACITY, INPUT_BYTES, INVALID, OUTPUT_BYTES, SHORT, answer, base,
    canonical, cases, malformed, word,
)

HERE = Path(__file__).resolve().parent
CASE_COUNT, MALFORMED_COUNT, CALLS_PER_EXPORT = 4716, 9799, 35991
REQUESTS_SHA = "4f047177000ed4ab71fd9c29418b4e9017d040ecf71eb4f1998b7614d3bf8ac7"
ANSWERS_SHA = "0aa8d5fae2bdaaec5f84b8f3c364ab76fcf4bef4b1c78ad09cebcb422bda39b2"
LABELS_SHA = "9aac9f58c3549a6954663ddeded2750bf1e68ac0706e4a6196f5c6e536c61810"
STATUSES = {0: 4382, 1: 191, 2: 79, 3: 6, 4: 16, 5: 15, 6: 3, 7: 11,
            8: 1, 9: 5, 10: 5, 11: 2}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def configure(root):
    root = root.resolve(strict=True)
    helpers = root / "hia/tests"
    if not helpers.is_dir():
        raise ValueError("explicit repository test helpers required")
    sys.path.insert(1, str(helpers))
    return root


class CompactTranscript:
    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        row = json.loads(text)
        for key in ("request_hex", "workspace_hex", "output_hex"):
            data = bytes.fromhex(row.pop(key))
            row[key.removesuffix("_hex")] = {"bytes": len(data), "sha256": sha(data)}
        self.stream.write(json.dumps(row, sort_keys=True) + "\n")

    def flush(self):
        self.stream.flush()


def corpus():
    rows = cases()
    requests = b"".join(row.source for row in rows)
    answers = b"".join(answer(row.source) for row in rows)
    labels = [row.label for row in rows]
    if (len(rows) != CASE_COUNT or sha(requests) != REQUESTS_SHA or sha(answers) != ANSWERS_SHA
            or sha(json.dumps(labels, separators=(",", ":")).encode()) != LABELS_SHA):
        raise ValueError("complete fixed Cart corpus changed")
    statuses = Counter(word(answers[i:i + OUTPUT_BYTES], 16)
                       for i in range(0, len(answers), OUTPUT_BYTES))
    if statuses != Counter(STATUSES):
        raise ValueError("complete semantic-status inventory changed")
    return rows, requests, answers, labels


def worker(args):
    configure(args.source_root)
    from test_automation_interval_math_abi import Probe

    report = {"schema": "codex.hia.control-cart-native-entry.v1", "passed": False,
              "symbol": args.symbol, "attempted": {}, "verified": {}, "skipped": 0, "retries": 0}
    started, failure, probe = time.monotonic(), None, None
    transcript = args.worker_report.with_suffix(".jsonl")
    try:
        rows, requests, answers, labels = corpus()
        if args.bound_input.read_bytes() != requests or args.expected_output.read_bytes() != answers:
            raise ValueError("bound model corpus differs")
        representatives = {}
        with transcript.open("x") as stream:
            probe = Probe(args.library, args.symbol, CompactTranscript(stream))
            for index, row in enumerate(rows):
                body = answers[index * OUTPUT_BYTES:(index + 1) * OUTPUT_BYTES]
                probe.call(row.source, OUTPUT_BYTES, body, "semantic/" + row.label, capacity=OUTPUT_BYTES)
                representatives.setdefault(word(body, 16), (row.source, body))
            sample = base(0)
            for capacity in range(OUTPUT_BYTES):
                probe.call(sample, SHORT, None, f"short/{capacity}", capacity=capacity)
            for status, (source, body) in sorted(representatives.items()):
                for capacity in (0, 1, 63, 64, OUTPUT_BYTES - 1, OUTPUT_BYTES, OUTPUT_BYTES + 1, CAPACITY):
                    code = SHORT if capacity < OUTPUT_BYTES else OUTPUT_BYTES
                    probe.call(source, code, None if code == SHORT else body,
                               f"capacity/{status}/{capacity}", capacity=capacity)
            for mode in range(11):
                source = base(mode)
                probe.call(source, INVALID, None, f"oversize-output/{mode}", capacity=CAPACITY + 1)
                for length in (1, 8, 127, 128, 129, 1024):
                    workspace = bytes([0x57]) * length
                    for capacity in (OUTPUT_BYTES - 1, OUTPUT_BYTES, OUTPUT_BYTES + 1):
                        code = SHORT if capacity < OUTPUT_BYTES else OUTPUT_BYTES
                        probe.call(source, code, None if code == SHORT else answer(source),
                                   f"workspace/{mode}/{length}/{capacity}", capacity=capacity, workspace=workspace)
                for capacity in (0, OUTPUT_BYTES - 1, OUTPUT_BYTES):
                    probe.call(source, INVALID, None, f"oversize-workspace/{mode}/{capacity}",
                               capacity=capacity, workspace=bytes(CAPACITY + 1))
            for mode in (0, 3):
                source = base(mode)
                for length in (0, CAPACITY):
                    probe.call(source, OUTPUT_BYTES, answer(source), f"maximum-workspace/{mode}/{length}",
                               capacity=OUTPUT_BYTES, workspace=bytes([0x71]) * length)
            malformed_count = 0
            for label, raw in malformed():
                if canonical(raw):
                    raise ValueError("malformed corpus admits " + label)
                for capacity in (0, OUTPUT_BYTES - 1, OUTPUT_BYTES):
                    probe.call(raw, INVALID, None, "malformed/" + label + f"/{capacity}", capacity=capacity)
                malformed_count += 1
            if malformed_count != MALFORMED_COUNT:
                raise ValueError("complete malformed corpus changed")

            def concurrent(index):
                selected = index * 71 % len(rows)
                body = answers[selected * OUTPUT_BYTES:(selected + 1) * OUTPUT_BYTES]
                probe.call(rows[selected].source, OUTPUT_BYTES, body, f"concurrent/{index}",
                           capacity=OUTPUT_BYTES, workspace=bytes([index % 256]) * 33)

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        if sum(probe.verified.values()) != CALLS_PER_EXPORT:
            raise ValueError("complete native call inventory changed")
        report.update(passed=True, semantic_cases=CASE_COUNT, malformed_cases=malformed_count,
                      statuses=STATUSES, golden_tracking_steps=1000, golden_braking_steps=51)
    except BaseException as error:
        failure = error
        report.update(error=f"{type(error).__name__}: {error}")
    finally:
        if probe is not None:
            report.update(attempted=dict(probe.counts), verified=dict(probe.verified))
            if report["attempted"] != report["verified"]:
                report["passed"] = False
        if transcript.exists():
            report["transcript"] = {"path": str(transcript), "bytes": transcript.stat().st_size,
                                    "sha256": sha(transcript.read_bytes())}
        report["elapsed_seconds"] = time.monotonic() - started
        save(args.worker_report, report)
    if failure is not None:
        raise failure
    if not report["passed"]:
        raise RuntimeError("native call verification incomplete")


def native_command(argv, work, name, report):
    stdout, stderr = work / (name + ".stdout"), work / (name + ".stderr")
    row = {"argv": list(map(str, argv)), "timeout_seconds": 60, "cleanup_seconds": 3,
           "returncode": None, "timed_out": False}
    report.setdefault("native_commands", []).append(row)
    started, process = time.monotonic(), None
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            process = subprocess.Popen(argv, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                                       start_new_session=True)
            row["pid"] = process.pid
            try:
                row["returncode"] = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                raise
    finally:
        if process is not None:
            def present():
                try:
                    os.killpg(process.pid, 0)
                    return True
                except ProcessLookupError:
                    return False
            row["group_alive_after_command"] = present()
            if present():
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=3)
            row["process_group_gone"] = not present()
        row["elapsed_seconds"] = time.monotonic() - started
        for key, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                row[key] = {"path": str(path), "bytes": path.stat().st_size,
                            "sha256": sha(path.read_bytes())}
    if row["returncode"] != 0 or row["timed_out"] or not row.get("process_group_gone"):
        raise RuntimeError("actual native worker failed: " + name)
    if row["group_alive_after_command"]:
        raise RuntimeError("native worker left owned descendants: " + name)


def run(args, report):
    root = configure(args.source_root)
    from test_automation_interval_math_abi import Probe
    from test_network_host_abi import native_inputs

    work = args.report.with_suffix(".evidence")
    work.mkdir(parents=True)
    hia, directory = root / "hia", args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", "current-locked", report)

    def bind(path, expected=None):
        path = path.resolve(strict=True)
        data = path.read_bytes()
        if expected is not None and (len(data), sha(data)) != (expected["bytes"], expected["sha256"]):
            raise ValueError("qualification source differs: " + str(path))
        digest = sha(data)
        previous = report["inputs"].get(str(path))
        if previous is not None and previous != digest:
            raise ValueError("previously admitted input changed: " + str(path))
        report["inputs"][str(path)] = digest
        return data

    build = json.loads(bind(directory / "build.json"))
    if "control_cart" not in build["modules"]:
        raise ValueError("complete current native build lacks Cart")
    source = bind(hia / "control_cart.hepta")
    contract = json.loads(bind(hia / "control_cart.buffer_contract.json"))
    if (contract["schema"] != "codex.hia.control-cart-buffer-contract.v1"
            or (contract["source_bytes"], contract["source_sha256"]) != (len(source), sha(source))
            or (contract["input_bytes"], contract["output_bytes"]) != (INPUT_BYTES, OUTPUT_BYTES)
            or contract["borrowed_buffer_capacity"] != CAPACITY):
        raise ValueError("original Cart source or ABI contract differs")
    for row in contract["qualification_inputs"]:
        bind(root / row["path"], row)
    for row in contract["required_owner_regression_tests"]:
        original = bind(root / row["path"]).decode()
        if "fn " + row["symbol"] + "(" not in original:
            raise ValueError("required original owner test missing")
    bind(Path(__file__))
    bind(HERE / "control_cart_cases.py")
    bind(Path(sys.modules[Probe.__module__].__file__))
    for module in tuple(sys.modules.values()):
        filename = getattr(module, "__file__", None)
        if filename and Path(filename).suffix == ".py":
            path = Path(filename).resolve()
            if path.is_relative_to(root / "hia"):
                bind(path)
    rows, requests, answers, labels = corpus()
    bound, expected = work / "corpus.requests.bin", work / "corpus.replies.bin"
    for path, data in ((bound, requests), (expected, answers)):
        with path.open("xb") as stream:
            stream.write(data)
        bind(path)
    save(work / "corpus.labels.json", labels)
    bind(work / "corpus.labels.json")
    report.update(semantic_cases=len(rows), statuses=STATUSES, malformed_cases=MALFORMED_COUNT,
                  required_original_owner_tests_present=len(contract["required_owner_regression_tests"]),
                  original_rust_owner_tests_executed=False,
                  source_module_sha256=sha(source), native_symbols=[])
    for filename, symbol in (("control_cart.so", "f0"),
                             ("libcodex_hia_control_cart.so", "codex_hia_control_cart")):
        library = directory / filename
        bind(library)
        result = work / (symbol + ".json")
        try:
            native_command([sys.executable, "-B", str(Path(__file__).resolve()), "--native-worker",
                            "--source-root", str(root), "--library", str(library), "--symbol", symbol,
                            "--bound-input", str(bound), "--expected-output", str(expected),
                            "--worker-report", str(result)], work, "native-" + symbol, report)
        finally:
            if result.exists():
                report["native_symbols"].append(json.loads(bind(result)))
        if not report["native_symbols"][-1]["passed"]:
            raise RuntimeError("actual Cart export failed")
    if (len(report["native_symbols"]) != 2 or len(report["native_commands"]) != 2
            or sum(sum(row["verified"].values()) for row in report["native_symbols"]) != 2 * CALLS_PER_EXPORT):
        raise ValueError("complete two-export inventory differs")
    report["passed"] = True


def interrupted(signum, frame):
    raise InterruptedError("Cart qualification received signal " + str(signum))


def main():
    signal.signal(signal.SIGTERM, interrupted)
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=HERE.parent.parent)
    parser.add_argument("--library-dir", type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, help="Accepted for the common gate interface; typed Rust tests remain separate.")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--native-worker", action="store_true")
    parser.add_argument("--library", type=Path)
    parser.add_argument("--symbol")
    parser.add_argument("--bound-input", type=Path)
    parser.add_argument("--expected-output", type=Path)
    parser.add_argument("--worker-report", type=Path)
    args = parser.parse_args()
    if args.native_worker:
        if any(value is None for value in (args.library, args.symbol, args.bound_input,
                                          args.expected_output, args.worker_report)):
            parser.error("explicit native worker inputs required")
        worker(args)
        return
    if args.library_dir is None or args.report is None:
        parser.error("--library-dir and --report are required")
    if args.report.exists() or args.report.with_suffix(".evidence").exists():
        raise ValueError("fresh independent evidence paths required")
    report = {"schema": "codex.hia.control-cart-abi.v1", "passed": False, "inputs": {},
              "native_calls": 0, "skipped": 0, "retries": 0,
              "reference_kind": "independent Python exact integer/rational synthetic Cart model",
              "original_rust_oracle_executed": False, "whole_owner_qualified": False,
              "whole_product_qualified": False, "hardware_or_authority_qualified": False}
    started, failure = time.monotonic(), None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["native_calls"] = sum(sum(row["verified"].values())
                                     for row in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(row["attempted"].values())
                                                 for row in report.get("native_symbols", []))
        try:
            for path, expected in report["inputs"].items():
                if sha(Path(path).read_bytes()) != expected:
                    raise RuntimeError("qualification input changed: " + path)
            report["inputs_unchanged"] = True
        except BaseException as error:
            report.update(passed=False, inputs_unchanged=False, input_recheck_error=str(error))
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        save(args.report, report)
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ("passed", "semantic_cases", "native_calls")}))


if __name__ == "__main__":
    main()
