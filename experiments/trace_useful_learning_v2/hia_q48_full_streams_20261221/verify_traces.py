#!/usr/bin/env python3
"""Replay preserved native observations using closed-form block-prefix integers.

Does not import the execution driver, invoke the native library, emulate its
word-add algorithm, or trust its reported final values as the oracle.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys

B = 2 ** 64
M = 2 ** 27
P = 2 ** 54
N = 65536
ROW = struct.Struct("<IqQiiQQQ")
NATIVE_SHA = "0c9af046f22e18146e9fd144ce82810e3fc3863b913045ccc367a7652ce80b6e"


def need(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as source:
        while True:
            block = source.read(1024 * 1024)
            if not block:
                return h.hexdigest()
            h.update(block)


def as_signed(word: int) -> int:
    return word - B if word >= B // 2 else word


def main() -> None:
    need(__debug__, "optimized Python is not supported")
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_bytes())
    report = json.loads(args.result.read_bytes())
    need(plan["schema"] == "hepta-q48-three-full-streams-v1", "plan schema")
    need(report["schema"] == "hepta-q48-three-full-streams-result-v1", "result schema")
    need(plan["native_artifact_sha256"] == NATIVE_SHA, "plan native identity")
    need(report["native_library_sha256_before_and_after"] == NATIVE_SHA, "result native identity")
    need(report["plan_sha256"] == digest(args.plan), "plan hash mismatch")
    need(plan["row_limit"] == N, "row limit")
    need(plan["trace_record_format"] == ROW.format, "trace format")
    expected_blocks = [
        ("all_positive", [(N, M, M)]),
        ("all_negative", [(N, -M, M)]),
        ("positive_negative_positive", [(16384, M, M), (32768, -M, M), (16384, M, M)]),
    ]
    actual_blocks = [
        (s["name"], [(b["rows"], int(b["x"]), int(b["y"])) for b in s["blocks"]])
        for s in plan["streams"]
    ]
    need(actual_blocks == expected_blocks, "different frozen stream definitions")
    need(len(report["streams"]) == 3, "missing or extra result streams")
    summaries = []
    for (name, blocks), supplied in zip(expected_blocks, report["streams"]):
        need(supplied["name"] == name, "stream name/order mismatch")
        trace_name = name + ".trace.bin.gz"
        need(supplied["trace"]["path"] == trace_name, "unexpected trace path")
        path = args.result.parent / trace_name
        need(not path.is_symlink(), "symlink trace refused")
        need(digest(path) == supplied["trace"]["file_sha256"], "compressed trace SHA")
        need(path.stat().st_size == supplied["trace"]["file_bytes"], "compressed trace length")
        raw_hash = hashlib.sha256()
        count = 0
        prior_hi, prior_lo = 0, 0
        minimum = maximum = 0
        positive_wraps = negative_wraps = 0
        block_ends = []
        completed_block_total = 0
        with gzip.open(path, "rb") as trace:
            for block_index, (length, x, y) in enumerate(blocks):
                for j in range(length):
                    raw = trace.read(ROW.size)
                    need(len(raw) == ROW.size, f"short trace {name} row {count + 1}")
                    raw_hash.update(raw)
                    old_n, old_hi, old_lo, input_x, input_y, out_lo, out_hi_bits, out_n = ROW.unpack(raw)
                    need((old_n, old_hi, old_lo) == (count, prior_hi, prior_lo),
                         f"broken host-state chain {name} row {count + 1}")
                    need((input_x, input_y) == (x, y), "frozen input mismatch")
                    # Direct prefix formula, independent from driver's recurrent oracle:
                    prefix_before = completed_block_total + j * (x * y)
                    prefix_after = completed_block_total + (j + 1) * (x * y)
                    decoded_hi = as_signed(out_hi_bits)
                    native_value = decoded_hi * B + out_lo
                    need(old_hi * B + old_lo == prefix_before, "input prefix value mismatch")
                    need(native_value == prefix_after, "native output prefix value mismatch")
                    need(out_n == count + 1, "returned next count mismatch")
                    need(abs(prefix_before) <= count * P, "input bound")
                    need(abs(native_value) <= out_n * P, "output bound")
                    if x * y > 0 and out_lo < old_lo:
                        positive_wraps += 1
                    if x * y < 0 and out_lo > old_lo:
                        negative_wraps += 1
                    minimum, maximum = min(minimum, native_value), max(maximum, native_value)
                    prior_hi, prior_lo, count = decoded_hi, out_lo, out_n
                completed_block_total += length * x * y
                block_ends.append({
                    "block_index": block_index, "n": count,
                    "hi": str(prior_hi), "lo": str(prior_lo),
                    "value": str(completed_block_total),
                })
            need(trace.read(1) == b"", "extra trace data")
        need(count == N, "incomplete complete stream")
        expected_final = {
            "hi": str(prior_hi), "lo": str(prior_lo), "n": N,
            "value": str(completed_block_total),
        }
        need(supplied["initial_state"] == {"hi": "0", "lo": "0", "n": 0, "value": "0"},
             "reported initial state")
        need(supplied["final_state"] == expected_final, "reported final state")
        need(supplied["logical_rows"] == N, "reported row count")
        need(supplied["native_scalar_calls"] == 3 * N, "reported native call count")
        need(supplied["observed_min_value"] == str(minimum), "reported minimum")
        need(supplied["observed_max_value"] == str(maximum), "reported maximum")
        need(supplied["positive_low_word_wraps"] == positive_wraps, "reported positive wraps")
        need(supplied["negative_low_word_wraps"] == negative_wraps, "reported negative wraps")
        need(supplied["block_end_states"] == block_ends, "reported block ends")
        need(supplied["trace"]["records"] == N, "trace record count")
        need(supplied["trace"]["record_bytes"] == ROW.size, "trace record size")
        need(supplied["trace"]["record_format"] == ROW.format, "reported trace format")
        need(supplied["trace"]["uncompressed_bytes"] == N * ROW.size, "uncompressed bytes")
        need(supplied["trace"]["uncompressed_sha256"] == raw_hash.hexdigest(), "raw trace SHA")
        summaries.append({
            "name": name, "verified_rows": count, "observed_native_return_words": 3 * count,
            "final_state": expected_final, "minimum": str(minimum), "maximum": str(maximum),
            "compressed_trace_sha256": digest(path),
            "uncompressed_trace_sha256": raw_hash.hexdigest(),
        })
    need(report["status"] == "PASS", "reported status")
    need(report["logical_rows"] == 3 * N, "aggregate rows")
    need(report["native_scalar_calls"] == 9 * N, "aggregate native call count")
    output = {
        "schema": "hepta-q48-full-stream-trace-replay-v1", "status": "PASS",
        "verifier_sha256": digest(Path(__file__)),
        "plan_sha256": digest(args.plan), "result_sha256": digest(args.result),
        "verified_rows": sum(s["verified_rows"] for s in summaries),
        "observed_native_return_words": sum(s["observed_native_return_words"] for s in summaries),
        "oracle": "exact Python integers; independent closed-form block prefixes",
        "native_calls_made_by_this_replay": 0, "streams": summaries,
        "scope": "checks recorded observations and summaries; not a new native execution or universal proof",
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as destination:
        json.dump(output, destination, indent=2, sort_keys=True)
        destination.write("\n")
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
