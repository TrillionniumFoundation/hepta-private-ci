#!/usr/bin/env python3
"""Qualify full-width V1 selection and original/current typed consumer behavior."""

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

from context_v1_selection_original import ROOT, build_original, require, sha
from context_v1_consumer_oracle import compare_consumers

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MAX = (1 << 64) - 1
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def request(budget, rows):
    return words(1, len(rows), budget) + b"".join(words(*row) for row in rows)


def cases():
    for budget in (1, 2, 10, 1_000_000):
        for rows in ([], [(1, 0)], [(1, 1)], [(MAX, 1)], [(MAX, 0), (1, 0)],
                     [(MAX, 1), (1, 1)], [(MAX, 1), (MAX, 1), (2, 1)],
                     [(2, 0), (1, 1), (MAX, 0), (1, 0)]):
            yield request(budget, rows)
    for budget in range(1, 9):
        for tokens in itertools.product((1, 2, 9, MAX), repeat=3):
            for flags in itertools.product((0, 1), repeat=3):
                yield request(budget, list(zip(tokens, flags)))
    for count in (1, 2, 3, 7, 32, 4096):
        for kind in (0, 1, 2):
            yield request(1_000_000, [(MAX, (index % 2 if kind == 2 else kind))
                                      for index in range(count)])
    yield request(10, [(1, 0)] * 4096)
    rng = random.Random(0x56315F544F4B454E53)
    for index in range(2048):
        budget = rng.choice((1, 10, 1_000_000))
        rows = [(rng.choice((MAX, rng.randrange(1, MAX+1), rng.randrange(1, budget*2+1))),
                 rng.randrange(2) if index % 2 else 0) for _ in range(rng.randrange(65))]
        yield request(budget, rows)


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
        returned = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], work_size)
        require(returned == status, f"V1 selection returned {returned}, expected {status}")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD)+len(expected)] = expected
        require(bytes(buffers[0]) == before[0], "V1 selection changed source or source guards")
        require(buffers[1] == wanted, "V1 selection changed reply, unused output or guards")
        require(bytes(buffers[2]) == before[2], "V1 selection changed workspace or its guards")


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "V1 selection report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.context-v1-selection-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "consumer_cases": 0, "failed": 0, "skipped": 0, "whole_product_qualified": False,
              "scope": "V1 exact u128 mandatory floor and existing ordered optional packing. Complete V1 original/current typed functions are compared for validation errors, ordering, requirements and candidate-bound receipt digests; full crate and Agentd execution remain separate gates."}
    try:
        source = ROOT / "hia/context_v1_selection.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_context_v1_selection.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["context_v1_selection"]
            require(component["source_sha256"] == sha(source), "V1 source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "V1 native library differs from build")
            symbol = "codex_hia_context_v1_selection"
            report["production_admission"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            directory = library.parent
            report["development_scope"] = "Isolated native proof without complete locked build admission."
        archive = directory / "libcodex_hia_context_v1_selection.a"
        bound = {str(path): sha(path) for path in (source, library, archive, Path(__file__).resolve())}
        report["source_and_library"] = bound
        binary, original_inputs = build_original(work / "oracle", report)
        corpus = list(cases())
        payload = b"".join(words(len(frame)) + frame for frame in corpus)
        (work / "original-input.bin").write_bytes(payload)
        original = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=120)
        (work / "original-output.bin").write_bytes(original.stdout)
        (work / "original.stderr").write_bytes(original.stderr)
        require(original.returncode == 0, "original V1 selection failed")
        expected, offset = [], 0
        for _ in corpus:
            require(offset + 8 <= len(original.stdout), "truncated original V1 frame size")
            size = struct.unpack_from("<Q", original.stdout, offset)[0]
            offset += 8
            require(offset + size <= len(original.stdout), "truncated original V1 reply")
            expected.append(original.stdout[offset:offset+size])
            offset += size
        require(offset == len(original.stdout), "extra original V1 reply data")
        probe = Probe(library, symbol)
        for frame, reply in zip(corpus, expected, strict=True):
            count = struct.unpack_from("<Q", frame, 8)[0]
            for fill, extra in ((0, 0), (0xA5, 17)):
                probe.call(frame, reply, len(reply), 48 + count*8 + extra, extra, fill)
                report["native_calls"] += 1
            report["original_cases"] += 1
        # Exact carry payload and skip-after-oversize behavior have literal checks
        # in addition to the frozen original Rust comparison.
        carry = request(1, [(MAX, 1), (1, 1)])
        probe.call(carry, words(1, 1, 0, 1, 0, 0), 48, 64)
        skipped = request(3, [(1, 1), (MAX, 0), (2, 0)])
        probe.call(skipped, words(1, 0, 1, 0, 3, 3, 1, 0, 1), 72, 72)
        report["native_calls"] += 2
        for frame in (request(1, []), carry, skipped):
            count = struct.unpack_from("<Q", frame, 8)[0]
            size = 48 + count*8
            for capacity in sorted(set((0, 1, 47, size-1))):
                probe.call(frame, None, SHORT, capacity, 17)
                report["native_calls"] += 1
        malformed = [skipped[:size] for size in range(len(skipped))] + [skipped+b"x"]
        for index, value in ((0, 0), (0, 2), (1, 4097), (1, MAX), (2, 0), (2, 1_000_001),
                             (2, MAX), (3, 0), (4, 2), (7, 0), (8, MAX)):
            changed = list(struct.unpack("<9Q", skipped))
            changed[index] = value
            malformed.append(words(*changed))
        for frame in malformed:
            for capacity in (0, 72):
                probe.call(frame, None, INVALID, capacity, 13)
                report["native_calls"] += 1
        with ThreadPoolExecutor(max_workers=8) as pool:
            calls = list(pool.map(lambda index: probe.call(
                corpus[index*7], expected[index*7], len(expected[index*7]),
                48 + struct.unpack_from("<Q", corpus[index*7], 8)[0]*8), range(32)))
        require(len(calls) == 32, "parallel V1 selection incomplete")
        report["native_calls"] += 32
        report["concurrent_calls"] = 32
        consumer_inputs = compare_consumers(work / "consumers", directory, report)
        require(all(all(sha(path) == digest for path, digest in inputs.items())
                    for inputs in (bound, original_inputs, consumer_inputs)),
                "V1 reference, current source, harness, dependency or native artifact changed")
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
