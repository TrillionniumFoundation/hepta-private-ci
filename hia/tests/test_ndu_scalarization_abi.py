#!/usr/bin/env python3
"""Compare native scalarization with frozen Rust and an independent integer model."""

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

from ndu_scalarization_original import ROOT, build_original, require, sha

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MASK, ONE = (1 << 64) - 1, 1 << 32
LOW, HIGH = -(1 << 63), (1 << 63) - 1
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q" * len(values), *(value & MASK for value in values))


def unpack(raw):
    return list(struct.unpack("<" + "Q" * (len(raw) // 8), raw))


def signed(value):
    return value if value <= HIGH else value - (1 << 64)


def request(directions, weights, rows):
    return (words(1, len(rows), len(directions))
            + b"".join(words(direction, weight is not None, weight or 0)
                       for direction, weight in zip(directions, weights, strict=True))
            + b"".join(words(value is not None, value or 0) for row in rows for value in row))


def cases():
    extremes = (LOW, LOW + 1, LOW + 3, -ONE, -5, -3, -1, 0, 1, 3, 5, ONE, HIGH - 1, HIGH)
    partitions = (0, 1, 2, 1 << 16, ONE // 4, ONE // 2, ONE - 2, ONE - 1, ONE)
    for weight, left, right, directions in itertools.product(
            partitions, extremes, extremes, ((0, 0), (0, 1), (1, 0), (1, 1))):
        yield request(directions, [weight, ONE - weight], [[left, right], [right, left]])
    for direction, weight, value in itertools.product(
            (0, 1), (None, LOW, -1, 0, ONE, ONE + 1, HIGH), extremes):
        for rows in ([], [[value]], [[0], [value]], [[value], [None]]):
            yield request([direction], [weight], rows)
    for weights in ([None, -1], [-1, None], [ONE, None], [0, 0],
                    [ONE, ONE], [None, None], [ONE + 1, 0]):
        yield request([0, 1], weights, [[LOW, None], [None, HIGH]])
    # A late missing axis must not preempt an earlier candidate's arithmetic error.
    yield request([1], [ONE], [[LOW], [None]])
    yield request([1], [ONE], [[0], [LOW], [None]])
    yield request([0], [ONE], [[7], [None], [HIGH]])
    rng = random.Random(0x4E44555F5343414C)
    for axes in range(1, 9):
        for count in (0, 1, 2, 7, 32, 128):
            for kind in range(4):
                cuts = sorted([0, ONE] + [rng.randrange(ONE + 1) for _ in range(axes - 1)])
                weights = [right - left for left, right in zip(cuts, cuts[1:])]
                directions = [a % 2 for a in range(axes)]
                rows = [[(LOW if i % 2 else HIGH) if kind == 0 else
                         (0 if kind == 1 else (i if kind == 2 else rng.randrange(LOW, HIGH + 1)))
                         for _ in range(axes)] for i in range(count)]
                yield request(directions, weights, rows)
    for _ in range(1024):
        axes, count = rng.randrange(1, 9), rng.randrange(33)
        cuts = sorted([0, ONE] + [rng.randrange(ONE + 1) for _ in range(axes - 1)])
        weights = [right - left for left, right in zip(cuts, cuts[1:])]
        if rng.randrange(5) == 0:
            weights[rng.randrange(axes)] = rng.choice((None, -1, ONE + 1, 0))
        directions = [rng.randrange(2) for _ in range(axes)]
        rows = [[rng.choice((*extremes, rng.randrange(LOW, HIGH + 1),
                             None if rng.randrange(8) == 0 else 0))
                 for _ in range(axes)] for _ in range(count)]
        yield request(directions, weights, rows)


def integer_reference(frame):
    values = unpack(frame)
    n, d = values[1:3]
    output = [1, n, d, 0, 0, n, d, 0, 0] + [0] * n

    def error(status, candidate=n, axis=d):
        output[3], output[5], output[6] = status, candidate, axis
        return words(*output)

    total = 0
    for a in range(d):
        direction, present, raw = values[3 + a * 3:6 + a * 3]
        if not present:
            return error(1, axis=a)
        weight = signed(raw)
        if not 0 <= weight <= ONE:
            return error(2, axis=a)
        total += weight
    if total != ONE:
        return error(3)
    for i in range(n):
        score = 0
        for a in range(d):
            direction, _, raw_weight = values[3 + a * 3:6 + a * 3]
            at = 3 + d * 3 + (i * d + a) * 2
            present, raw_value = values[at:at + 2]
            if not present:
                return error(4, i, a)
            product = signed(raw_value) * signed(raw_weight)
            quotient, remainder = divmod(abs(product), ONE)
            quotient += int(remainder > ONE // 2 or
                            (remainder == ONE // 2 and quotient % 2 == 1))
            weighted = -quotient if product < 0 else quotient
            score += weighted if direction == 0 else -weighted
            if not LOW <= score <= HIGH:
                return error(5, i, a)
        output[9 + i], output[4] = score, i + 1
    if not n:
        return error(6)
    maximum = max(output[9:])
    winners = [i for i, value in enumerate(output[9:]) if value == maximum]
    output[7] = winners[0] + 1 if len(winners) == 1 else 0
    output[8] = len(winners)
    return words(*output)


def semantic_reply(reply):
    row = unpack(reply)
    status, completed, ci, ai, winner, count = row[3:9]
    if status == 0:
        header = (0, completed, 0, 0, 1 if count == 1 else 2, winner)
    elif status in (1, 3, 6):
        header = (1, completed, 0, 0, 0, 0)
    elif status == 2:
        header = (2, completed, 0, ai + 1, 0, 0)
    elif status == 4:
        header = (4, completed, ci + 1, ai + 1, 0, 0)
    else:
        require(status == 5, "unknown scalarization status")
        header = (5, completed, 0, 0, 0, 0)
    return words(*header, *row[9:])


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
        require(result == status, f"native scalarization returned {result}, expected {status}")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(bytes(buffers[0]) == before[0], "scalarization changed input or guards")
        require(buffers[1] == wanted, "scalarization reply, tail or guards differ")
        require(bytes(buffers[2]) == before[2], "scalarization changed workspace or guards")


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "scalarization report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.ndu-scalarization-abi.v1", "passed": False,
              "production_admission": False, "original_cases": 0, "native_calls": 0,
              "consumer_cases": 0, "failed": 0, "skipped": 0, "whole_product_qualified": False}
    try:
        source = ROOT / "hia/ndu_scalarization.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_ndu_scalarization.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["ndu_scalarization"]
            require(component["source_sha256"] == sha(source), "scalarization source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "scalarization library differs from build")
            symbol = "codex_hia_ndu_scalarization"
            report["complete_native_build_admitted"] = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            report["development_scope"] = "Raw native ABI; typed consumer qualification remains separate."
        bound = {str(path): sha(path) for path in (source, library, Path(__file__).resolve())}
        report["source_and_library"] = bound
        binary, original_inputs = build_original(work / "oracle", report)
        corpus = list(cases())
        payload = b"".join(words(len(frame)) + frame for frame in corpus)
        (work / "original-input.bin").write_bytes(payload)
        original = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=120)
        (work / "original-output.bin").write_bytes(original.stdout)
        (work / "original.stderr").write_bytes(original.stderr)
        require(original.returncode == 0, "original scalarization execution failed")
        reference, offset = [], 0
        for frame in corpus:
            require(offset + 8 <= len(original.stdout), "truncated original reply size")
            size = struct.unpack_from("<Q", original.stdout, offset)[0]
            offset += 8
            require(offset + size <= len(original.stdout), "truncated original reply")
            reply = integer_reference(frame)
            require(semantic_reply(reply) == original.stdout[offset:offset + size],
                    f"independent integer model differs from frozen Rust at case {len(reference)}")
            reference.append(reply)
            offset += size
        require(offset == len(original.stdout), "extra original reply bytes")
        probe = Probe(library, symbol)
        for index, (frame, reply) in enumerate(zip(corpus, reference, strict=True)):
            report["current_case"] = index
            for fill, extra in ((0, 0), (0xA5, 17)):
                probe.call(frame, reply, len(reply), len(reply) + extra, extra, fill)
                report["native_calls"] += 1
            report["original_cases"] += 1
        boundaries = [request([0], [ONE], []), request([1], [ONE], [[0], [LOW], [None]]),
                      request([0, 1], [ONE // 2, ONE // 2], [[HIGH, LOW], [3, -3]])]
        for frame in boundaries:
            size = 72 + unpack(frame)[1] * 8
            for capacity in sorted(set((0, 1, 71, size - 1))):
                probe.call(frame, None, SHORT, capacity, 17)
                report["native_calls"] += 1
        sample = boundaries[-1]
        malformed = [sample[:size] for size in range(len(sample))] + [sample + b"x"]
        for index, value in ((0, 0), (0, 2), (1, 129), (1, MASK), (2, 0), (2, 9), (2, MASK),
                             (3, 2), (4, 2), (4, 0), (7, MASK), (9, 2), (9, 0), (11, MASK)):
            changed = unpack(sample)
            changed[index] = value
            malformed.append(words(*changed))
        for frame in malformed:
            for capacity in (0, 88):
                probe.call(frame, None, INVALID, capacity, 13)
                report["native_calls"] += 1
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda i: probe.call(
                corpus[i * 7], reference[i * 7], len(reference[i * 7]),
                len(reference[i * 7])), range(32)))
        require(len(outcomes) == 32, "concurrent scalarization calls incomplete")
        report["concurrent_calls"] = 32
        report["native_calls"] += 32
        require(all(sha(path) == digest for inputs in (bound, original_inputs)
                    for path, digest in inputs.items()), "scalarization retained inputs changed")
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
