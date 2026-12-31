#!/usr/bin/env python3
"""Compare both current NDU native symbols against the actual original Rust crate."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time
import traceback

sys.dont_write_bytecode = True
from ndu_fixed_cases import INVALID, MASK, SHORT, Probe, cases, request
from ndu_fixed_oracle import LOCK_SHA, OWNER, OWNER_SHA, REVISION, TREE, build_original, recheck_original
from ndu_fixed_support import execute, record, require, save

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SOURCE_SHA = "39dcc1c2179abff55de975d0cc5147c581cca79985f7e50eef7e4d60a5729c8e"
CORPUS_SHA = "f42d04560616bc1acd5862785c55bd8400d9b7bbd6fd15b0c3c2e919bf614c76"


def admit_contract(hia, report):
    path = hia / "ndu_fixed.buffer_contract.json"
    raw = path.read_bytes()
    contract = json.loads(raw)
    source = hia / "ndu_fixed.hepta"
    require(contract["schema"] == "codex.hia.ndu-fixed-buffer-contract.v1"
            and contract["source_sha256"] == SOURCE_SHA == record(source)["sha256"]
            and contract["source_bytes"] == source.stat().st_size == 7845
            and contract["arithmetic_profile"] == "fixed-q32-nearest-ties-even-v1"
            and contract["byte_order"] == "little", "NDU source or numeric profile differs")
    require(contract["source_authority"] == {
        "revision": REVISION, "tree": TREE, "path": OWNER,
        "git_blob": "eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a", "sha256": OWNER_SHA,
        "bytes": 935, "public_api": "codex_hepta_ndu::mul_q32_ties_even",
        "type": "codex_hepta_types::FixedQ32", "error": "codex_hepta_ndu::NduError::Arithmetic",
        "oracle_requires_original_compiled_crate": True}, "original crate authority differs")
    require(contract["input"]["bytes"] == 32 and contract["input"]["words"] ==
            ["protocol=1", "operation=0", "left_signed_i64_bits", "right_signed_i64_bits"]
            and set(contract["input"]["operations"]) == {"0"}
            and contract["output"]["bytes"] == 24
            and contract["output"]["words"] == ["protocol=1", "tag", "value"]
            and set(contract["output"]["tags"]) == {"0", "1"}, "NDU wire layout differs")
    require(contract["abi"] == {"entry_profile": "borrowed-buffers-u32-v1",
        "success_return": 24, "invalid_return": INVALID, "short_return": SHORT,
        "invalid_before_short": True, "request_length_exact": True, "source_unchanged": True,
        "workspace_unchanged": True, "workspace_required_bytes": 0,
        "output_unchanged_on_abi_rejection": True, "output_suffix_unchanged": True,
        "unaligned_buffers_supported": True}, "NDU ABI guarantees differ")
    report["inputs"][str(path)] = hashlib.sha256(raw).hexdigest()
    report["inputs"][str(source)] = SOURCE_SHA
    report["buffer_contract"] = contract


def decode_answers(raw, count):
    require(len(raw) == count * 24, "original Rust answer stream is incomplete")
    result = []
    for start in range(0, len(raw), 24):
        body = raw[start:start + 24]
        version, status, bits = struct.unpack("<3Q", body)
        require(version == 1 and status in (0, 1) and (status == 0 or bits == 0),
                "original Rust returned a malformed arithmetic result")
        result.append(body)
    require({struct.unpack("<3Q", row)[1] for row in result} == {0, 1},
            "original answer stream lacks success or overflow")
    return result


def compare(directory, rows, answers, work, report):
    valid = request(3, 1 << 31)
    expected = answers[rows.index((3, 1 << 31))]
    malformed = []
    for length in list(range(32)) + [33, 40, 64, 96]:
        malformed.append(("length-" + str(length), valid[:length] + bytes(max(0, length - 32))))
    for word, values in ((0, (0, 2, MASK)), (1, (1, 2, MASK))):
        for value in values:
            data = list(struct.unpack("<4Q", valid))
            data[word] = value
            malformed.append((f"word-{word}-{value}", struct.pack("<4Q", *data)))
    for filename, symbol in (("ndu_fixed.so", "f0"), ("libcodex_hia_ndu_fixed.so", "codex_hia_ndu_fixed")):
        transcript = work / (symbol + ".jsonl.gz")
        with gzip.open(transcript, "xt") as stream:
            probe = Probe(directory / filename, symbol, stream)
            try:
                for index, (pair, body) in enumerate(zip(rows, answers, strict=True)):
                    probe.call(request(*pair), 24, body, f"original-rust/{index}")
                for capacity in range(24):
                    probe.call(valid, SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in (25, 32, 64, 257):
                    probe.call(valid, 24, expected, f"capacity/{capacity}", capacity=capacity)
                for label, raw in malformed:
                    for capacity in (0, 23, 24, 64):
                        probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                for length in (1, 8, 33, 256, 4096):
                    for capacity in (0, 23, 24, 64):
                        probe.call(valid, SHORT if capacity < 24 else 24, None if capacity < 24 else expected,
                                   f"workspace/{length}-{capacity}", capacity=capacity,
                                   workspace=bytes([0x57]) * length)
                def concurrent(index):
                    chosen = index * 71 % len(rows)
                    probe.call(request(*rows[chosen]), 24, answers[chosen], f"concurrent/{index}",
                               workspace=bytes([index % 256]) * 33)
                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                report["native_symbols"].append({"filename": filename, "symbol": symbol,
                    "counts": dict(probe.counts), "transcript": str(transcript)})
                report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
        with transcript.open("rb") as stream:
            os.fsync(stream.fileno())
        report["native_symbols"][-1]["transcript_identity"] = record(transcript)
        report["inputs"][str(transcript)] = record(transcript)["sha256"]
    require(len(report["native_symbols"]) == 2 and all(row["counts"] == {
        "original-rust": 17697, "capacity": 28, "malformed": 168, "workspace": 20, "concurrent": 256}
        for row in report["native_symbols"]), "original semantic/ABI case set was reduced")
    report["native_calls"] = sum(sum(row["counts"].values()) for row in report["native_symbols"])
    require(report["native_calls"] == 36338, "formal native call set differs")


def run(args, report):
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True, exist_ok=False)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    require(build["modules"].get("ndu_fixed", {}).get("source_sha256") == SOURCE_SHA,
            "the complete current build does not contain this NDU module")
    admit_contract(ROOT / "hia", report)
    for path in [Path(__file__).resolve(), *HERE.glob("ndu_fixed_*.py"),
                 HERE / "fixtures/ndu_fixed_original_cli.rs", HERE / "fixtures/ndu_fixed_original.manifest.json"]:
        report["inputs"][str(path)] = record(path)["sha256"]
    rows = cases()
    raw_input = b"".join(struct.pack("<qq", *pair) for pair in rows)
    require(len(rows) == 17697 and len(raw_input) == 283152
            and hashlib.sha256(raw_input).hexdigest() == CORPUS_SHA, "the exact original input corpus changed")
    original = None
    try:
        original = build_original(work, args.rustc, report, args.original_workspace)
        input_path = work / "original-inputs.bin"
        with input_path.open("xb") as stream:
            stream.write(raw_input)
            stream.flush()
            os.fsync(stream.fileno())
        actual = execute("original-rust", [str(original["binary"])], work, report, original["env"],
                         stdin=input_path, timeout=30)
        raw_answers = Path(actual["stdout"]["path"]).read_bytes()
        require(actual["stderr"]["bytes"] == 0, "original Rust oracle unexpectedly wrote stderr")
        answers = decode_answers(raw_answers, len(rows))
        report["original_cases"] = len(rows)
        report["actual_original_rust_executed"] = True
        report["oracle_input"] = record(input_path)
        report["oracle_output"] = actual["stdout"]
        for row in (report["oracle_input"], actual["stdout"], actual["stderr"],
                    record(work / "original-rust.command.json")):
            report["inputs"][row["path"]] = row["sha256"]
        compare(directory, rows, answers, work, report)
        recheck_original(original, report)
        require(recheck_inputs(report), "current native/source/oracle bytes changed")
        report["inputs_unchanged"] = True
        report["passed"] = True
    finally:
        if original is not None:
            original["lease"].close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--original-workspace", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(not args.report.exists() and not args.report.is_relative_to(ROOT.resolve()),
            "preserve old reports and keep output outside the current source")
    if args.original_workspace is not None:
        require(not args.report.is_relative_to(args.original_workspace.resolve(strict=True)),
                "report must be outside the original workspace")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    report = {"schema": "codex.hia.ndu-fixed-abi.v1", "passed": False,
              "semantic_reference": "Actual unchanged original codex_hepta_ndu crate and codex_hepta_types crate",
              "actual_original_rust_executed": False, "original_cases": 0, "native_calls": 0,
              "native_symbols": [], "commands": [], "inputs": {}, "skipped": 0, "retries": 0,
              "original_cargo_lock_sha256": LOCK_SHA, "Fraction_expected_values": False,
              "product_consumer_tests_executed": 0, "whole_product_qualified": False}
    try:
        run(args, report)
    except BaseException as error:
        report.update(passed=False, error=repr(error), traceback=traceback.format_exc())
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        for row in report["native_symbols"]:
            try:
                row["transcript_identity"] = record(row["transcript"])
            except BaseException as error:
                report["passed"] = False
                report.setdefault("final_evidence_errors", []).append(repr(error))
        save(args.report, report)
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
