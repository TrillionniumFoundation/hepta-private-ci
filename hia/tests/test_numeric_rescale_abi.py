#!/usr/bin/env python3
"""Qualify exact native numeric vectors and complete original typed receipts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
from pathlib import Path
import random
import struct
import subprocess
import traceback

from numeric_rescale_original import ROOT, build_original, require, sha
from numeric_rescale_consumer_oracle import compare_consumers

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MIN, MAX = -(1 << 63), (1 << 63)-1
WORD_MAX = (1 << 64)-1
SCALES = (1_000_000, 1 << 24, 1 << 32)
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q"*len(values), *(value & WORD_MAX for value in values))


def request(source, target, values, minimum=MIN, maximum=MAX):
    return words(1, len(values), source, target, minimum, maximum, *values)


def cases():
    special = {MIN, MIN+1, MAX-1, MAX, 0, 1, -1, 2, -2, 3, -3,
               127, 128, 129, 255, 256, 257, 639, 640, 641, 895, 896, 897}
    special |= {-value for value in special if MIN <= -value <= MAX}
    for scale in SCALES:
        for delta in (-1, 0, 1):
            special.add(scale+delta)
            special.add(-scale+delta)
    for source in range(3):
        for target in range(3):
            boundary = set(special)
            for negative, limit in ((False, MAX), (True, 1 << 63)):
                edge = limit*SCALES[source]//SCALES[target]
                for delta in range(-4, 5):
                    raw = -(edge+delta) if negative else edge+delta
                    if MIN <= raw <= MAX:
                        boundary.add(raw)
            for raw in sorted(boundary):
                yield request(source, target, [raw])
            yield request(source, target, sorted(boundary))
            for count in (1, 2, 3, 7, 32, 4096):
                yield request(source, target, [0]*count)
                yield request(source, target, [MIN if index % 2 else MAX for index in range(count)])
                yield request(source, target, [0]*(count-1)+[MAX], -1, 1)
            yield request(source, target, [1, MAX], -1, 1)
            yield request(source, target, [MAX, 1], -1, 1)
    rng = random.Random(0x4E554D455249435F524157)
    for source in range(3):
        for target in range(3):
            for index in range(2000):
                values = [rng.choice((rng.randint(MIN, MAX), rng.randint(-8192, 8192),
                                      rng.choice(tuple(sorted(special)))))
                          for _ in range(rng.randrange(1, 10))]
                minimum, maximum = rng.choice(((MIN, MAX), (MIN, MAX), (-1, 1),
                                               (0, MAX), (MIN, -1), (-1_000_000, 1_000_000)))
                yield request(source, target, values, minimum, maximum)


class Probe:
    def __init__(self, library, symbol):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, status, capacity, work_size, work_used, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill])*capacity, bytes([fill ^ 0xFF])*work_size)]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte*len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        returned = self.function(pointers[0], len(source), pointers[1], capacity,
                                 pointers[2], work_size)
        require(returned == status, f"numeric ABI returned {returned}, expected {status}")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD)+len(expected)] = expected
        require(bytes(buffers[0]) == before[0], "numeric ABI changed source or its guards")
        require(buffers[1] == wanted, "numeric ABI changed reply, unused output or guards")
        require(buffers[2][:len(GUARD)] == before[2][:len(GUARD)]
                and buffers[2][len(GUARD)+work_used:] == before[2][len(GUARD)+work_used:],
                "numeric ABI changed unused workspace or its guards")


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "numeric ABI report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.numeric-rescale-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "consumer_cases": 0, "failed": 0, "skipped": 0, "whole_product_qualified": False,
              "scope": "Complete signed numeric vector conversion: target rounding, exact maximum error numerator and first per-element Overflow/OutOfRange. Complete original/current typed conversion and registry APIs compare original schema errors and canonical receipts. Full crate and product execution remain separate gates."}
    try:
        source = ROOT / "hia/numeric_rescale.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_numeric_rescale.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["numeric_rescale"]
            require(component["source_sha256"] == sha(source), "numeric source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "numeric library differs from build")
            symbol = "codex_hia_numeric_rescale"
            report["production_admission"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            directory = library.parent
            report["development_scope"] = "Isolated proof without complete locked build admission."
        archive = directory / "libcodex_hia_numeric_rescale.a"
        bound = {str(path): sha(path) for path in (source, library, archive, Path(__file__).resolve())}
        report["source_and_library"] = bound
        binary, original_inputs = build_original(work / "oracle", report)
        corpus = list(cases())
        payload = b"".join(words(len(frame)) + frame for frame in corpus)
        (work / "original-input.bin").write_bytes(payload)
        original = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=120)
        (work / "original.stdout").write_bytes(original.stdout)
        (work / "original.stderr").write_bytes(original.stderr)
        require(original.returncode == 0, "original numeric reference failed")
        expected, position = [], 0
        while position < len(original.stdout):
            require(position+8 <= len(original.stdout), "truncated numeric reference length")
            size = struct.unpack_from("<Q", original.stdout, position)[0]
            position += 8
            require(position+size <= len(original.stdout), "truncated numeric reference reply")
            expected.append(original.stdout[position:position+size])
            position += size
        require(len(expected) == len(corpus), "numeric reference case inventory differs")
        probe = Probe(library, symbol)
        counts = {0: 0, 1: 0, 2: 0}
        for frame, reply in zip(corpus, expected, strict=True):
            count = struct.unpack_from("<Q", frame, 8)[0]
            capacity, workspace = 40+count*8, 16+count*8
            counts[struct.unpack_from("<Q", reply, 8)[0]] += 1
            for extra, fill in ((0, 0xA5), (31, 0x5A)):
                probe.call(frame, reply, len(reply), capacity+extra, workspace+extra, workspace, fill)
                report["native_calls"] += 1
        report["original_cases"] = len(corpus)
        report["original_outcomes"] = {"success": counts[0], "Overflow": counts[1], "OutOfRange": counts[2]}
        report["profile_pairs"] = sorted({tuple(struct.unpack_from("<2Q", frame, 16)) for frame in corpus})
        require(len(report["profile_pairs"]) == 9, "numeric profile pair coverage incomplete")
        frames = [request(0, 2, [1]), request(2, 1, [640, -640]),
                  request(0, 2, [MAX]), request(0, 2, [1, MAX], -1, 1),
                  request(2, 2, [MIN, MAX]*2048)]
        for frame in frames:
            count = struct.unpack_from("<Q", frame, 8)[0]
            capacity, workspace = 40+count*8, 16+count*8
            for output_size, work_size in ((0, workspace), (39, workspace), (capacity-1, workspace),
                                          (capacity, 0), (capacity, 15), (capacity, workspace-1)):
                probe.call(frame, None, SHORT, output_size, work_size, 0)
                report["native_calls"] += 1
        valid = request(0, 2, [1, -1])
        malformed = [valid[:size] for size in range(len(valid))] + [valid+b"x"]
        for index, value in ((0, 0), (0, 2), (1, 0), (1, 4097), (1, WORD_MAX),
                             (2, 3), (2, WORD_MAX), (3, 3), (3, WORD_MAX)):
            changed = list(struct.unpack("<8Q", valid))
            changed[index] = value
            malformed.append(words(*changed))
        malformed.append(request(0, 2, [1], 1, -1))
        malformed.append(request(2, 0, [-1], MAX, MIN))
        for frame in malformed:
            for capacity, workspace in ((0, 0), (88, 64)):
                probe.call(frame, None, INVALID, capacity, workspace, 0)
                report["native_calls"] += 1
        def parallel(index):
            frame, reply = corpus[index*7], expected[index*7]
            count = struct.unpack_from("<Q", frame, 8)[0]
            probe.call(frame, reply, len(reply), 40+count*8, 16+count*8, 16+count*8)
        with ThreadPoolExecutor(max_workers=8) as pool:
            parallel_results = list(pool.map(parallel, range(32)))
        require(len(parallel_results) == 32, "parallel numeric calls incomplete")
        report["native_calls"] += 32
        report["concurrent_calls"] = 32
        consumer_inputs = compare_consumers(work / "consumers", directory, report)
        require(all(all(sha(path) == digest for path, digest in inputs.items())
                    for inputs in (bound, original_inputs, consumer_inputs)),
                "numeric reference, current source, harness, dependency or native artifact changed")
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
