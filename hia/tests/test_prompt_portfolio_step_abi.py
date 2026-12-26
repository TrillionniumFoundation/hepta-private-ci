#!/usr/bin/env python3
"""Compare the HIA Prompt numeric step with the unchanged original Rust loop."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import threading
import traceback

import prompt_portfolio_step_oracle as oracle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "prompt_portfolio_step"
INPUT, OUTPUT = 104, 152
INVALID, SHORT, U64, I64 = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1, (1 << 63) - 1
GUARD = bytes(range(33))
require = oracle.require


def request(remaining=100, count=0, maximum=128, total=0, marginal=0, gain=1,
            cost=1, admitted=1, legal=1, conflict=0, substitute=0, budget=100):
    return struct.pack("<13Q", 1, remaining, count, maximum, total & U64, marginal & U64,
                       gain & U64, cost, admitted, legal, conflict, substitute, budget)


def canonical(raw):
    if len(raw) != INPUT:
        return False
    w = struct.unpack("<13Q", raw)
    return (w[0] == 1 and w[1] <= w[12] <= 1_000_000 and w[2] <= w[3]
            and 0 < w[3] <= 128 and w[4] <= I64 and w[5] <= I64
            and w[7] > 0 and all(value <= 1 for value in w[8:12]))


def cases():
    gains = (-(1 << 63), -(1 << 32), -1, 0, 1, (1 << 32) - 1, 1 << 32, I64 - 1, I64)
    states = ((0, 0, 0, 1), (1, 1, 0, 1), (100, 17, 1, 1),
              (100, 17, 1, 128), (1_000_000, 1_000_000, 127, 128),
              (1_000_000, 1_000_000, 128, 128))
    for flags, gain, cost, state in itertools.product(
            itertools.product((0, 1), repeat=4), gains,
            (1, 17, 18, 100, 1_000_000, U64), states):
        budget, remaining, count, maximum = state
        yield "original-priority", request(remaining, count, maximum, 0, 0, gain, cost,
                                             *flags, budget), OUTPUT, b""
    for total, marginal, gain, count, remaining in itertools.product(
            (0, I64 - 3, I64), (0, 7, I64), (1, 3, 4, I64), (0, 1), (0, 1)):
        yield "overflow-and-marginal", request(remaining, count, 1, total, marginal,
                                                 gain, budget=1), OUTPUT + 7, b"\x57" * 17
    rng = random.Random(0x50524F4D50545354)
    for index in range(1024):
        budget = rng.randrange(1_000_001)
        maximum = rng.randrange(1, 129)
        raw = request(rng.randrange(budget + 1), rng.randrange(maximum + 1), maximum,
                      rng.randrange(I64 + 1), rng.randrange(I64 + 1),
                      rng.randrange(-(1 << 63), I64 + 1), rng.randrange(1, U64 + 1),
                      *(rng.randrange(2) for _ in range(4)), budget)
        yield "deterministic-full-width", raw, OUTPUT + index % 19, bytes([index % 256]) * (index % 31)
    good = request()
    for extent in range(INPUT + 33):
        yield "exact-input-extent", (good + b"x" * 33)[:extent], OUTPUT, b""
    for index, value in itertools.product(range(13), (0, 1, 2, 127, 128, 129, 1_000_001, 1 << 63, U64)):
        changed = bytearray(good)
        struct.pack_into("<Q", changed, index * 8, value)
        for capacity in (0, OUTPUT - 1, OUTPUT):
            yield "header-before-capacity", bytes(changed), capacity, b"\x72" * 3
    outcomes = [request(), request(admitted=0), request(legal=0), request(gain=-1),
                request(cost=101), request(count=1, maximum=1), request(conflict=1),
                request(substitute=1), request(total=I64)]
    for raw, capacity in itertools.product(outcomes, range(OUTPUT)):
        yield "every-short-output", raw, capacity, b""
    for raw, capacity, workspace in itertools.product(
            outcomes, (OUTPUT, OUTPUT + 1, 512), (b"", b"\xa5", bytes(range(256)))):
        yield "source-output-workspace-canaries", raw, capacity, workspace
    for extent in (1 << 20, (1 << 20) + 1):
        yield "source-ceiling-refusal", good + b"x" * (extent - len(good)), OUTPUT, b""


class NativeProbe:
    def __init__(self, library, symbol, transcript):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.transcript = transcript
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, capacity, workspace = case
        wanted = INVALID if not canonical(raw) else SHORT if capacity < OUTPUT else OUTPUT
        payload = expected[raw] if wanted == OUTPUT else b""
        buffers = [bytearray(GUARD + body + GUARD)
                   for body in (raw, b"\x6d" * capacity, workspace)]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity, pointers[2], len(workspace))
        expected_output = bytearray(before[1])
        expected_output[len(GUARD):len(GUARD) + len(payload)] = payload
        result = dict(label=label, source_sha256=hashlib.sha256(raw).hexdigest(),
                      capacity=capacity, workspace_bytes=len(workspace), wanted=wanted, returned=returned,
                      source_unchanged=buffers[0] == before[0], output_equal=buffers[1] == expected_output,
                      workspace_unchanged=buffers[2] == before[2])
        passed = returned == wanted and all(result[key] for key in
                                           ("source_unchanged", "output_equal", "workspace_unchanged"))
        if not passed:
            result.update(source_hex=raw.hex(), expected_hex=bytes(expected_output).hex(),
                          actual_hex=bytes(buffers[1]).hex())
        with self.lock:
            self.counts[label] += 1
            self.transcript.write(json.dumps(result, sort_keys=True) + "\n")
        require(passed, "native Prompt step differs: " + json.dumps(result, sort_keys=True))


def exercise(libraries, work, report, rustc):
    corpus = list(cases())
    requests = sorted({raw for _, raw, capacity, _ in corpus if canonical(raw) and capacity >= OUTPUT})
    replies = oracle.evaluate(requests, work, report, rustc)
    expected = dict(zip(requests, replies, strict=True))
    require({struct.unpack_from("<Q", reply, 8)[0] for reply in replies} == set(range(9)),
            "all eight original dispositions and arithmetic refusal execute")
    report.update(corpus_cases=len(corpus), native_symbols=[])
    for library, symbol in libraries:
        row = {"library": str(library), "symbol": symbol}
        report["native_symbols"].append(row)
        path = work / (symbol + ".jsonl")
        with path.open("x") as stream:
            probe = NativeProbe(library, symbol, stream)
            try:
                for case in corpus:
                    probe.call(case, expected)
                parallel = [case for case in corpus if case[0] == "deterministic-full-width"][:256]
                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(lambda case: probe.call(("concurrent-8", *case[1:]), expected), parallel))
            finally:
                row["counts"] = dict(probe.counts)
                row["native_calls"] = sum(probe.counts.values())
        row["transcript"] = {"path": str(path), "bytes": path.stat().st_size, "sha256": oracle.digest(path)}
        require(row["native_calls"] == len(corpus) + len(parallel), "complete native matrix membership")
    report["native_calls"] = sum(row["native_calls"] for row in report["native_symbols"])


def verify(args, report):
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", "current-locked", report)
    libraries = [(directory / (MODULE + ".so"), "f0"),
                 (directory / ("libcodex_hia_" + MODULE + ".so"), "codex_hia_" + MODULE)]
    require(all(str(path) in report["inputs"] for path, _ in libraries), "both Prompt artifacts admitted")
    paths = [HERE / "prompt_portfolio_step_oracle.py", Path(__file__),
             ROOT / "hia" / (MODULE + ".buffer_contract.json"),
             ROOT / "hia" / (MODULE + ".hepta")]
    paths += [oracle.FIXTURE / name for name in oracle.FILES]
    report["inputs"].update({str(path): oracle.digest(path) for path in paths})
    contract = json.loads(paths[2].read_bytes())
    require(contract["source_sha256"] == oracle.digest(paths[3])
            and contract["source_bytes"] == paths[3].stat().st_size
            and contract["request_bytes"] == INPUT and contract["output_bytes"] == OUTPUT
            and contract["selected_original_blocks"] == oracle.selected_blocks(oracle.frozen_source())[1],
            "exact source and independent original block bindings")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(libraries, work, report, args.rustc)
    require(recheck_inputs(report), "all admitted native, source and oracle tools remain exact")
    report.update(native_abi_passed=True, inputs_unchanged=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(not args.report.exists(), "new raw qualification report")
    report = dict(schema="codex.hia.prompt-portfolio-step-abi.v1", passed=False, skipped=0, retries=0,
                  whole_product_qualified=False, product_runtime_qualification=False)
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "reference_cases", "native_calls")}))


if __name__ == "__main__":
    main()
