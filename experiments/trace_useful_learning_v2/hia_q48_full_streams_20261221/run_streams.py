#!/usr/bin/env python3
"""Run three frozen complete streams through an already emitted HIA ELF.

The native library computes the product, multiword addition, validation and
three return words. Python keeps a separate unbounded-integer oracle and a
host tuple; it does not provide result words to the library.
"""
from __future__ import annotations
import argparse
import ctypes
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import sys
import time

B = 1 << 64
M = 1 << 27
P = 1 << 54
N = 65536
RECORD = struct.Struct("<IqQiiQQQ")
PINNED_SO_SHA256 = "0c9af046f22e18146e9fd144ce82810e3fc3863b913045ccc367a7652ce80b6e"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_json_new(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(value, output, indent=2, sort_keys=True)
        output.write("\n")


def validate_plan(plan: dict) -> None:
    require(plan["schema"] == "hepta-q48-three-full-streams-v1", "wrong plan schema")
    require(plan["native_artifact_sha256"] == PINNED_SO_SHA256, "different native artifact")
    require(plan["export"] == "q48_accumulate_word", "different export")
    require(plan["row_limit"] == N, "different row limit")
    require(int(plan["input_magnitude"]) == M, "different feature bound")
    require(int(plan["per_row_product_magnitude"]) == P, "different product bound")
    require(int(plan["terminal_magnitude"]) == N * P, "different terminal bound")
    require(plan["trace_record_format"] == RECORD.format, "different trace encoding")
    expected = [
        ("all_positive", [(N, M, M)]),
        ("all_negative", [(N, -M, M)]),
        ("positive_negative_positive", [(N // 4, M, M), (N // 2, -M, M), (N // 4, M, M)]),
    ]
    observed = [
        (s["name"], [(b["rows"], int(b["x"]), int(b["y"])) for b in s["blocks"]])
        for s in plan["streams"]
    ]
    require(observed == expected, "stream definitions differ from frozen protocol")


def run_one(function, spec: dict, out_dir: Path) -> dict:
    hi, lo, n = 0, 0, 0
    reference = 0
    native_min = native_max = 0
    positive_low_wraps = negative_low_wraps = 0
    calls = 0
    block_end_states = []
    trace_path = out_dir / (spec["name"] + ".trace.bin.gz")
    uncompressed_sha = hashlib.sha256()
    uncompressed_bytes = 0
    with trace_path.open("xb") as file_out:
        with gzip.GzipFile(filename="", fileobj=file_out, mode="wb",
                           compresslevel=6, mtime=0) as trace:
            for block_index, block in enumerate(spec["blocks"]):
                x, y = int(block["x"]), int(block["y"])
                require(abs(x) <= M and abs(y) <= M, "out-of-domain frozen input")
                for _ in range(block["rows"]):
                    old = (hi, lo, x, y, n)
                    require(hi * B + lo == reference, "pre-step representation drift")
                    require(0 <= n < N, "unexpected input count")
                    require(abs(reference) <= n * P, "unexpected pre-step bound")
                    # The identical old five-field tuple reaches all three calls.
                    # A native trap terminates this job; no completed result is then written.
                    returned_lo = int(function(*old, 0))
                    returned_hi_bits = int(function(*old, 1))
                    returned_n = int(function(*old, 2))
                    calls += 3
                    returned_hi = (returned_hi_bits if returned_hi_bits < (1 << 63)
                                   else returned_hi_bits - B)
                    native_value = returned_hi * B + returned_lo
                    # This is the separate mathematical oracle, not native arithmetic.
                    expected_next = reference + x * y
                    require(native_value == expected_next,
                            f"native mismatch in {spec['name']} at row {n + 1}")
                    require(returned_n == n + 1, "native count mismatch")
                    require(abs(native_value) <= returned_n * P, "native output bound")
                    record = RECORD.pack(n, hi, lo, x, y, returned_lo,
                                         returned_hi_bits, returned_n)
                    trace.write(record)
                    uncompressed_sha.update(record)
                    uncompressed_bytes += len(record)
                    if x * y > 0 and returned_lo < lo:
                        positive_low_wraps += 1
                    if x * y < 0 and returned_lo > lo:
                        negative_low_wraps += 1
                    native_min = min(native_min, native_value)
                    native_max = max(native_max, native_value)
                    # Commit only after all three calls and checks have succeeded.
                    hi, lo, n = returned_hi, returned_lo, returned_n
                    reference = expected_next
                block_end_states.append({
                    "block_index": block_index, "n": n,
                    "hi": str(hi), "lo": str(lo), "value": str(reference),
                })
    require(n == N and calls == 3 * N, "incomplete stream")
    return {
        "name": spec["name"], "logical_rows": n, "native_scalar_calls": calls,
        "checks_performed_for_every_row": [
            "same_old_tuple_for_all_selectors", "old_state_matches_integer_oracle",
            "all_three_native_returns_obtained_before_host_commit",
            "decoded_native_sum_equals_previous_oracle_plus_x_times_y",
            "returned_count_equals_previous_count_plus_one", "input_and_output_bounds",
        ],
        "initial_state": {"hi": "0", "lo": "0", "n": 0, "value": "0"},
        "final_state": {"hi": str(hi), "lo": str(lo), "n": n, "value": str(reference)},
        "observed_min_value": str(native_min), "observed_max_value": str(native_max),
        "positive_low_word_wraps": positive_low_wraps,
        "negative_low_word_wraps": negative_low_wraps,
        "block_end_states": block_end_states,
        "trace": {
            "path": trace_path.name, "compression": "gzip; mtime=0; empty stored filename",
            "record_format": RECORD.format, "record_bytes": RECORD.size,
            "records": n, "uncompressed_bytes": uncompressed_bytes,
            "uncompressed_sha256": uncompressed_sha.hexdigest(),
            "file_bytes": trace_path.stat().st_size, "file_sha256": sha_file(trace_path),
        },
    }


def main() -> None:
    require(__debug__, "optimized Python is not supported for this verification run")
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    plan_raw = args.plan.read_bytes()
    plan = json.loads(plan_raw)
    validate_plan(plan)
    require(not args.library.is_symlink(), "native path must not be a symlink")
    native_raw = args.library.read_bytes()
    actual_sha = hashlib.sha256(native_raw).hexdigest()
    require(actual_sha == PINNED_SO_SHA256, "native artifact SHA mismatch")
    require(native_raw[:6] == b"\x7fELF\x02\x01", "requires little-endian ELF64")
    require(struct.unpack_from("<H", native_raw, 18)[0] == 62, "requires ELF x86_64")
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "requires Linux x86_64")
    require(ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_long) == 8,
            "requires LP64")
    require([ctypes.sizeof(t) for t in
             (ctypes.c_int64, ctypes.c_uint64, ctypes.c_int32,
              ctypes.c_uint32, ctypes.c_uint8)] == [8, 8, 4, 4, 1],
            "unexpected ctypes scalar widths")
    args.out.mkdir(parents=False, exist_ok=False)
    start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    started = time.perf_counter()
    library = ctypes.CDLL(str(args.library.resolve()), mode=os.RTLD_LOCAL | os.RTLD_NOW)
    function = getattr(library, plan["export"])
    function.argtypes = [ctypes.c_int64, ctypes.c_uint64, ctypes.c_int32,
                         ctypes.c_int32, ctypes.c_uint32, ctypes.c_uint8]
    function.restype = ctypes.c_uint64
    streams = [run_one(function, spec, args.out) for spec in plan["streams"]]
    elapsed = time.perf_counter() - started
    require(sha_file(args.library) == actual_sha, "native file changed during execution")
    require(args.plan.read_bytes() == plan_raw, "plan changed during execution")
    result = {
        "schema": "hepta-q48-three-full-streams-result-v1", "status": "PASS",
        "started_utc": start_utc,
        "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "execution_kind": "new host-native ctypes calls to previously emitted identical HIA ELF",
        "native_hia_evaluate_request_created": False,
        "native_library_sha256_before_and_after": actual_sha,
        "native_library_path_at_execution": str(args.library.resolve()),
        "driver_sha256": sha_file(Path(__file__)),
        "plan_sha256": hashlib.sha256(plan_raw).hexdigest(),
        "platform": {
            "system": platform.system(), "machine": platform.machine(),
            "python": sys.version, "pointer_bits": ctypes.sizeof(ctypes.c_void_p) * 8,
            "long_bits": ctypes.sizeof(ctypes.c_long) * 8, "libc": platform.libc_ver(),
        },
        "elapsed_seconds_including_python_checks_and_trace_writes": elapsed,
        "timing_scope": "execution provenance only; no performance comparison",
        "logical_rows": sum(s["logical_rows"] for s in streams),
        "native_scalar_calls": sum(s["native_scalar_calls"] for s in streams),
        "streams": streams,
        "limitations": [
            "three finite fixed trajectories, not all possible input sequences",
            "host tuple commit is not a production state transaction",
            "no row provenance, ownership integration, or general i128 API",
            "no new all-input signed native lowering-refinement receipt",
        ],
    }
    write_json_new(args.out / "result.json", result)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
