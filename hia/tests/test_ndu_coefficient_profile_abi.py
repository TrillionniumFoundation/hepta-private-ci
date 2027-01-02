#!/usr/bin/env python3
"""Both real HIA exports versus the exact frozen coefficient helper and errors."""
import sys

if sys.flags.optimize:
    raise RuntimeError("NDU qualification requires non-optimized Python")

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import time

from ndu_coefficient_profile_cases import REPLY_BYTES, U32, malformed_frames, records
from ndu_coefficient_profile_oracle import (
    CORPUS_CASES, EXPECTED_STATUSES, original_answer, run_originals,
)
from intuition_request_admission_dependencies import command, identity, track, write_json
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID, SHORT = U32, U32 - 1
EXPECTED_CALLS = 4694


class CompactTranscript:
    """Retain every call identity; Probe retains its original full byte assertions."""

    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        row = json.loads(text)
        for field in ("request_hex", "workspace_hex", "output_hex"):
            raw = bytes.fromhex(row.pop(field))
            row[field.removesuffix("_hex")] = {
                "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.stream.write(json.dumps(row, sort_keys=True) + "\n")

    def flush(self):
        self.stream.flush()


def reply(source, status, payload):
    return (struct.pack("<8Q", 1, status, len(source), len(payload), 0, 0, 0, 0)
            + source + (payload if status == 0 else bytes(249)))


def native_worker(args):
    report = dict(schema="codex.hia.ndu-coefficient-profile-native-entry.v1", passed=False,
                  symbol=args.symbol, attempted={}, verified={}, skipped=0, retries=0)
    transcript = args.worker_report.with_suffix(".jsonl")
    probe, failure = None, None
    started = time.monotonic()
    try:
        representatives, concurrent_cases = {}, []
        statuses = Counter()
        with transcript.open("x") as stream:
            probe = Probe(args.library, args.symbol, CompactTranscript(stream))
            count = 0
            for source, answer in zip(records(args.bound_input), records(args.expected_output), strict=True):
                status, payload = original_answer(answer)
                body = reply(source, status, payload)
                if len(body) != REPLY_BYTES:
                    raise ValueError("complete original coefficient reply width differs")
                probe.call(source, REPLY_BYTES, body, f"original/{count}",
                           capacity=REPLY_BYTES, workspace=b"")
                representatives.setdefault(status, (source, body))
                if len(concurrent_cases) < 32:
                    concurrent_cases.append((source, body))
                statuses[status] += 1
                count += 1
            if (count != CORPUS_CASES or statuses != Counter(EXPECTED_STATUSES)
                    or set(representatives) != {0, 1, 2, 3, 4}):
                raise ValueError("complete original/native outcome inventory differs")
            for status, (source, body) in sorted(representatives.items()):
                for capacity in range(REPLY_BYTES):
                    probe.call(source, SHORT, None, f"capacity/status-{status}/{capacity}",
                               capacity=capacity)
                for capacity in (REPLY_BYTES + 1, REPLY_BYTES + 16, 1_048_576):
                    probe.call(source, REPLY_BYTES, body, f"capacity/status-{status}/{capacity}",
                               capacity=capacity)
                probe.call(source, INVALID, None, f"capacity/oversize-{status}",
                           capacity=1_048_577)
                for length in (1, 8, 128):
                    for capacity in (0, REPLY_BYTES - 1, REPLY_BYTES):
                        probe.call(source, INVALID, None,
                                   f"workspace/status-{status}/{length}-{capacity}",
                                   capacity=capacity, workspace=bytes([0x57]) * length)
                probe.call(source, INVALID, None, f"workspace/oversize-{status}",
                           capacity=REPLY_BYTES, workspace=bytes(1_048_577))
            malformed_count = 0
            for label, source in malformed_frames(representatives[0][0]):
                for capacity in (0, REPLY_BYTES - 1, REPLY_BYTES):
                    probe.call(source, INVALID, None, f"malformed/{label}/{capacity}",
                               capacity=capacity)
                malformed_count += 1
            if malformed_count != 15:
                raise ValueError("fixed malformed frame inventory differs")

            def concurrent(index):
                source, body = concurrent_cases[index * 7 % len(concurrent_cases)]
                probe.call(source, REPLY_BYTES, body, f"concurrent/{index}",
                           capacity=REPLY_BYTES)

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
            stream.flush()
        if sum(probe.verified.values()) != EXPECTED_CALLS:
            raise ValueError("complete fixed native call inventory differs")
        report.update(passed=True, original_cases=count, original_statuses=dict(statuses),
                      malformed_frames=malformed_count, maximum_reply_bytes=REPLY_BYTES,
                      full_original_usize_and_u64_exercised=True,
                      original_error_order_preserved=True,
                      standard_hash_algorithm_unchanged=True)
    except BaseException as error:
        failure = error
        report.update(error=f"{type(error).__name__}: {error}")
    finally:
        if probe is not None:
            report.update(attempted=dict(probe.counts), verified=dict(probe.verified))
            if report["attempted"] != report["verified"]:
                report["passed"] = False
        if transcript.exists():
            report["transcript"] = identity(transcript)
        report["elapsed_seconds"] = time.monotonic() - started
        write_json(args.worker_report, report)
    if failure is not None:
        raise failure
    if not report["passed"]:
        raise RuntimeError("not every attempted native call was verified")


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia, directory = HERE.parent, args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta",
                  args.build_profile, report)
    if "ndu_coefficient_profile" not in json.loads((directory / "build.json").read_bytes())["modules"]:
        raise ValueError("current complete build is missing the coefficient module")
    contract_path = hia / "ndu_coefficient_profile.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    kernel = track(report, hia / "ndu_coefficient_profile.hepta")
    if (contract["schema"] != "codex.hia.ndu-coefficient-profile-buffer-contract.v1"
            or contract["source_sha256"] != kernel["sha256"]
            or contract["source_bytes"] != kernel["bytes"]
            or contract["request"]["bytes"] != 392 or contract["reply"]["bytes"] != REPLY_BYTES):
        raise ValueError("current HIA coefficient source/contract differs")
    track(report, contract_path)
    for row in contract["qualification_inputs"]:
        track(report, hia.parent / row["path"], row)
    bound, expected = run_originals(work, args.rustc, report)
    report["native_symbols"] = []
    for filename, symbol in (
        ("ndu_coefficient_profile.so", "f0"),
        ("libcodex_hia_ndu_coefficient_profile.so", "codex_hia_ndu_coefficient_profile"),
    ):
        library = directory / filename
        track(report, library)
        result = work / (symbol + ".json")
        try:
            command([sys.executable, "-B", Path(__file__), "--native-worker",
                     "--library", library, "--symbol", symbol, "--bound-input", bound,
                     "--expected-output", expected, "--worker-report", result],
                    work, "native-" + symbol, report, group="native")
        finally:
            if result.exists():
                track(report, result)
                report["native_symbols"].append(json.loads(result.read_bytes()))
        if not report["native_symbols"][-1]["passed"]:
            raise ValueError("actual native ABI entry failed")
    if len(report["native_symbols"]) != 2 or len(report["native_commands"]) != 2:
        raise ValueError("actual native export/process inventory differs")
    if sum(sum(row["verified"].values()) for row in report["native_symbols"]) != 2 * EXPECTED_CALLS:
        raise ValueError("complete two-export call inventory differs")
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native-worker", action="store_true")
    parser.add_argument("--library", type=Path)
    parser.add_argument("--symbol")
    parser.add_argument("--bound-input", type=Path)
    parser.add_argument("--expected-output", type=Path)
    parser.add_argument("--worker-report", type=Path)
    parser.add_argument("--library-dir", type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.native_worker:
        if any(value is None for value in (
                args.library, args.symbol, args.bound_input, args.expected_output, args.worker_report)):
            parser.error("native worker requires its explicit library, symbol and original files")
        native_worker(args)
        return
    if args.report is None or args.rustc is None or args.library_dir is None:
        parser.error("--library-dir, --rustc and --report are required")
    if args.report.exists() or args.report.with_suffix(".originals").exists():
        raise ValueError("fresh independent evidence paths are required")
    report = dict(schema="codex.hia.ndu-coefficient-profile-abi.v1", passed=False, inputs={},
                  original_cases=0, native_calls=0, skipped=0, retries=0,
                  original_rust_oracle_executed=False, whole_product_qualified=False,
                  random_stream_manifest_implemented=False, ndu_owner_migrated=False,
                  scope="Original coefficient-profile admission and exact preimage encoding. "
                        "Public covariance/conversion admission, projection, hashing, RNG, "
                        "artifact authentication and runtime authority retain their existing owners.")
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
            report["inputs_unchanged"] = recheck_inputs(report)
            if not report["inputs_unchanged"]:
                raise ValueError("qualification input changed")
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        write_json(args.report, report)
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))


if __name__ == "__main__":
    main()

