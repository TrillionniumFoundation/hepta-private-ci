#!/usr/bin/env python3
"""Qualify the native Pareto frontier against frozen original Rust behavior."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import traceback

from ndu_pareto_original import ROOT, build_original, require, sha

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MAX = (1 << 64) - 1
LOW, HIGH = -(1 << 63), (1 << 63) - 1
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q" * len(values), *(value & MAX for value in values))


def request(directions, tolerances, rows):
    return (words(1, len(rows), len(directions))
            + b"".join(words(direction, tolerance) for direction, tolerance in
                       zip(directions, tolerances, strict=True))
            + b"".join(words(*row) for row in rows))


def cases():
    extremes = (LOW, LOW + 1, -(1 << 32), -1, 0, 1, 1 << 32, HIGH - 1, HIGH)
    for direction, tolerance, left, right in itertools.product(
            (0, 1), (0, 1, 1 << 32, HIGH), extremes, extremes):
        yield request([direction], [tolerance], [[left], [right]])
    cycle = [[2, 1, 0], [0, 2, 1], [1, 0, 2], [0, 0, 0]]
    for rows in itertools.permutations(cycle):
        for directions in ([0, 0, 0], [0, 1, 0]):
            yield request(directions, [1, 1, 1], rows)
    rng = random.Random(0x4E44555F50415245544F)
    for axes in range(1, 9):
        for count in (0, 1, 2, 7, 32, 128):
            directions = [index % 2 for index in range(axes)]
            for kind in range(4):
                rows = [[(LOW if index % 2 else HIGH) if kind == 0 else
                         (0 if kind == 1 else
                          (index if kind == 2 else rng.randrange(LOW, HIGH + 1)))
                         for _ in range(axes)] for index in range(count)]
                yield request(directions, [0 if kind % 2 else HIGH] * axes, rows)
    for _ in range(1024):
        axes, count = rng.randrange(1, 9), rng.randrange(33)
        directions = [rng.randrange(2) for _ in range(axes)]
        tolerances = [rng.choice((0, 1, HIGH, rng.randrange(HIGH + 1))) for _ in range(axes)]
        rows = [[rng.choice((*extremes, rng.randrange(LOW, HIGH + 1)))
                 for _ in range(axes)] for _ in range(count)]
        yield request(directions, tolerances, rows)


class Probe:
    def __init__(self, library, symbol):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, status, capacity, work_size=0, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * work_size)]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        result = self.function(pointers[0], len(source), pointers[1], capacity,
                               pointers[2], work_size)
        require(result == status, f"native Pareto returned {result}, expected {status}")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD)+len(expected)] = expected
        require(bytes(buffers[0]) == before[0], "native Pareto changed input or guards")
        require(buffers[1] == wanted, "native Pareto reply, unused output or guards differ")
        require(bytes(buffers[2]) == before[2], "native Pareto changed workspace or guards")


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "NDU Pareto report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.ndu-pareto-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "consumer_cases": 0, "failed": 0, "skipped": 0, "whole_product_qualified": False}
    try:
        source = ROOT / "hia/ndu_pareto.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_ndu_pareto.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["ndu_pareto"]
            require(component["source_sha256"] == sha(source), "NDU source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "NDU native library differs from build")
            symbol = "codex_hia_ndu_pareto"
            report["production_admission"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            directory = library.parent
            report["development_scope"] = "Isolated raw ABI comparison without full build admission."
        bound = {str(path): sha(path) for path in (source, library, Path(__file__).resolve())}
        report["source_and_library"] = bound
        binary, original_inputs = build_original(work / "oracle", report)
        corpus = list(cases())
        payload = b"".join(words(len(frame)) + frame for frame in corpus)
        (work / "original-input.bin").write_bytes(payload)
        original = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=120)
        (work / "original-output.bin").write_bytes(original.stdout)
        (work / "original.stderr").write_bytes(original.stderr)
        require(original.returncode == 0, "original NDU Pareto execution failed")
        expected, offset = [], 0
        for _ in corpus:
            require(offset + 8 <= len(original.stdout), "truncated original reply size")
            size = struct.unpack_from("<Q", original.stdout, offset)[0]
            offset += 8
            require(offset + size <= len(original.stdout), "truncated original reply")
            expected.append(original.stdout[offset:offset+size])
            offset += size
        require(offset == len(original.stdout), "extra original reply bytes")
        probe = Probe(library, symbol)
        for frame, reply in zip(corpus, expected, strict=True):
            for fill, extra in ((0, 0), (0xA5, 17)):
                probe.call(frame, reply, len(reply), len(reply) + extra, extra, fill)
                report["native_calls"] += 1
            report["original_cases"] += 1
        wide = request([0], [HIGH], [[LOW], [HIGH]])
        probe.call(wide, words(1, 2, 0, 1), 32, 32)
        tradeoff = request([0, 0], [1, 1], [[2, 1], [0, 2]])
        probe.call(tradeoff, words(1, 2, 1, 1), 32, 32)
        report["native_calls"] += 2
        for frame in (request([0], [0], []), wide, tradeoff):
            size = 16 + struct.unpack_from("<Q", frame, 8)[0]*8
            for capacity in sorted(set((0, 1, 15, size-1))):
                probe.call(frame, None, SHORT, capacity, 17)
                report["native_calls"] += 1
        malformed = [tradeoff[:size] for size in range(len(tradeoff))] + [tradeoff+b"x"]
        for index, value in ((0, 0), (0, 2), (1, 129), (1, MAX), (2, 0), (2, 9), (2, MAX),
                             (3, 2), (4, 1 << 63), (5, MAX), (6, MAX)):
            changed = list(struct.unpack("<11Q", tradeoff))
            changed[index] = value
            malformed.append(words(*changed))
        for frame in malformed:
            for capacity in (0, 32):
                probe.call(frame, None, INVALID, capacity, 13)
                report["native_calls"] += 1
        with ThreadPoolExecutor(max_workers=8) as pool:
            calls = list(pool.map(lambda index: probe.call(
                corpus[index*7], expected[index*7], len(expected[index*7]),
                len(expected[index*7])), range(32)))
        require(len(calls) == 32, "parallel NDU Pareto calls incomplete")
        report["concurrent_calls"] = 32
        report["native_calls"] += 32
        consumer_inputs = {}
        if args.library_dir is not None:
            from ndu_pareto_consumer_oracle import compare_consumers
            consumer_inputs = compare_consumers(work / "consumers", directory, report)
        require(all(all(sha(path) == digest for path, digest in inputs.items())
                    for inputs in (bound, original_inputs, consumer_inputs)),
                "NDU original source, generated harness, executable or native inputs changed")
        if args.library_dir is not None:
            require(recheck_inputs(report), "complete native build inputs changed")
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
