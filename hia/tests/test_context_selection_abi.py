#!/usr/bin/env python3
"""Differential, framing and memory-boundary checks for the native Context selector."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import traceback

from context_selection_original import ROOT, build_original, require, sha

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
ONE = 1 << 32
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def request(budget, rows):
    return words(1, len(rows), budget, *(value for row in rows for value in row))


def cases():
    yield "empty", request(1, [])
    for role in range(3):
        for tokens in (1, 17, 1_000_000):
            for value in (0, 1, ONE // 2, ONE):
                for required in ((1,) if role < 2 else (0, 1)):
                    for budget in sorted({1, tokens, max(1, tokens - 1), 1_000_000}):
                        yield "one-row-boundary", request(budget, [(role, tokens, value, required)])
    yield "ratio-before-value", request(5, [(2, 4, ONE, 0), (2, 1, ONE // 2, 0), (2, 1, ONE, 0)])
    yield "ratio-tie-value-before-id", request(2, [(2, 1, ONE // 2, 0), (2, 2, ONE, 0)])
    yield "equal-values-stable-id", request(1, [(2, 1, ONE, 0)] * 4)
    yield "skip-large-continue-small", request(4, [(2, 5, ONE, 0), (2, 2, 1, 0), (2, 2, 0, 0)])
    yield "all-mandatory-floors", request(6, [(2, 1, 0, 1), (1, 2, 0, 1), (0, 3, 0, 1)])
    yield "mandatory-under-budget", request(5, [(2, 1, 0, 1), (1, 2, 0, 1), (0, 3, 0, 1)])
    yield "placement-role-before-id", request(8, [(2, 1, ONE, 0), (1, 1, 0, 1), (0, 1, 0, 1)] * 2)
    yield "max-count-stable-ties", request(4096, [(2, 1, ONE, 0)] * 4096)
    yield "max-count-omitted", request(31, [(2, 1, ONE, 0)] * 4096)
    yield "max-cross-products", request(1_000_000, [(2, 1_000_000, ONE, 0), (2, 999_999, ONE - 1, 0)])
    yield "max-required-sum", request(1_000_000, [(0, 1_000_000, ONE, 1)] * 4096)
    rng = random.Random(0x435458)
    for iteration in range(1024):
        count = rng.randrange(129)
        rows = []
        for _ in range(count):
            role = rng.randrange(3)
            tokens = rng.randrange(1, 2001)
            value = rng.choice((0, 1, ONE, rng.randrange(ONE + 1)))
            required = int(role < 2 or rng.randrange(5) == 0)
            rows.append((role, tokens, value, required))
        floor = sum(tokens for _, tokens, _, required in rows if required)
        budget = min(1_000_000, max(1, floor + rng.randrange(-1, 16_000)))
        yield "random-floors-and-order", request(budget, rows)
    for count in (255, 256, 257, 2047, 2048, 2049, 4095, 4096):
        rows = [(2, rng.randrange(1, 257), rng.randrange(ONE + 1), 0) for _ in range(count)]
        yield "heap-tree-boundaries", request(12_345, rows)


def originals(binary, corpus, work):
    data = b"".join(words(len(raw)) + raw for _, raw in corpus)
    (work / "original-input.bin").write_bytes(data)
    result = subprocess.run([str(binary)], input=data, capture_output=True, timeout=120)
    (work / "original-output.bin").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original Rust selector failed")
    offset, expected = 0, []
    for _ in corpus:
        require(offset + 8 <= len(result.stdout), "missing original result")
        length = struct.unpack_from("<Q", result.stdout, offset)[0]
        offset += 8
        require(offset + length <= len(result.stdout), "truncated original result")
        expected.append(result.stdout[offset:offset + length])
        offset += length
    require(offset == len(result.stdout), "extra original output")
    return expected


class Probe:
    def __init__(self, library, symbol):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, raw, expected, status, capacity, work_size, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (raw, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * work_size)]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity, pointers[2], work_size)
        require(returned == status, f"Context native status differs: {returned} != {status}")
        require(bytes(buffers[0]) == before[0], "selector changed source or source guards")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == wanted, "selector changed result, unused output or guards")
        require(buffers[2][:len(GUARD)] == before[2][:len(GUARD)]
                and buffers[2][-len(GUARD):] == before[2][-len(GUARD):], "workspace guard changed")
        if returned in (INVALID, SHORT):
            require(bytes(buffers[2]) == before[2], "selector wrote workspace on refusal")
        else:
            count = struct.unpack_from("<Q", raw, 8)[0]
            end = len(GUARD) + count * 16
            require(buffers[2][end:] == before[2][end:], "selector changed unused workspace")
        return returned


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "Context selector report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.context-selection-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "failed": 0, "skipped": 0,
              "scope": "Validated V2 mandatory and optional budget selection; existing host owns admission, IDs, tokenizer evidence, receipt digests and provider effects."}
    try:
        source = ROOT / "hia/context_selection.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_context_selection.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["context_selection"]
            require(component["source_sha256"] == sha(source), "selector source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "selector library differs from build")
            symbol = "codex_hia_context_selection"
            report["production_admission"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            report["development_scope"] = "Isolated native differential execution; no complete build or product admission."
        bound = {str(path): sha(path) for path in (
            source, library, Path(__file__).resolve(),
            ROOT / "hia/tests/context_selection_original.py")}
        report["source_and_library"] = bound
        original, fixture_inputs = build_original(work / "oracle", report)
        corpus = list(cases())
        expected = originals(original, corpus, work)
        report["input_sha256"] = sha(work / "original-input.bin")
        report["original_output_sha256"] = sha(work / "original-output.bin")
        probe = Probe(library, symbol)
        for (label, raw), reply in zip(corpus, expected, strict=True):
            count = struct.unpack_from("<Q", raw, 8)[0]
            for fill, extra in ((0, 0), (0xA5, 17)):
                probe.call(raw, reply, len(reply), 48 + count * 8 + extra, count * 16 + extra, fill)
                report["native_calls"] += 1
            report["original_cases"] += 1
        literal = request(2, [(2, 1, ONE // 2, 0), (2, 2, ONE, 0)])
        literal_reply = words(1, 0, 0, 2, 1, 1, 1, 0)
        probe.call(literal, literal_reply, len(literal_reply), 64, 32)
        report["native_calls"] += 1
        for (_, raw), reply in (list(zip(corpus, expected))[0],
                                next(pair for pair in zip(corpus, expected) if pair[0][0] == "max-count-stable-ties"),
                                next(pair for pair in zip(corpus, expected) if pair[0][0] == "mandatory-under-budget")):
            count = struct.unpack_from("<Q", raw, 8)[0]
            for capacity in sorted({0, 1, 7, 47, 48 + count * 8 - 1}):
                probe.call(raw, None, SHORT, capacity, count * 16)
                report["native_calls"] += 1
            if count:
                for size in sorted({0, 1, 7, count * 16 - 1}):
                    probe.call(raw, None, SHORT, 48 + count * 8, size)
                    report["native_calls"] += 1
        malformed = [literal[:length] for length in range(len(literal))]
        malformed += [literal + b"\0", literal + b"\0" * 8]
        for offset, value in ((0, 0), (0, 2), (8, 4097), (8, (1 << 64) - 1),
                              (16, 0), (16, 1_000_001), (24, 3), (32, 0), (32, 1_000_001),
                              (40, ONE + 1), (40, (1 << 64) - 1), (48, 2), (24, 0), (24, 1)):
            raw = bytearray(literal)
            struct.pack_into("<Q", raw, offset, value)
            malformed.append(bytes(raw))
        for raw in malformed:
            for capacity in (0, 64):
                probe.call(raw, None, INVALID, capacity, 32)
                report["native_calls"] += 1
        def concurrent(index):
            (_, raw), reply = list(zip(corpus, expected))[index * 7]
            count = struct.unpack_from("<Q", raw, 8)[0]
            return probe.call(raw, reply, len(reply), 48 + count * 8, count * 16)
        with ThreadPoolExecutor(max_workers=8) as pool:
            require(len(list(pool.map(concurrent, range(32)))) == 32, "concurrent calls incomplete")
        report["concurrent_calls"] = 32
        report["native_calls"] += 32
        require(all(sha(path) == digest for path, digest in {**bound, **fixture_inputs}.items()),
                "source, oracle fixture or machine code changed during qualification")
        require(sha(original) == report["original"]["binary_sha256"],
                "original Context oracle binary changed during qualification")
        require(sha(original.with_suffix(".rs")) == report["original"]["harness_sha256"],
                "original Context oracle harness changed during qualification")
        if args.library_dir is not None:
            require(recheck_inputs(report), "native build inputs changed during qualification")
        report["passed"] = True
    except Exception:
        report["failed"] += 1
        report["error"] = traceback.format_exc()
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--development-library", type=Path)
    parser.add_argument("--development-symbol", default="f0")
    parser.add_argument("--build-profile", default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
