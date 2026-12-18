#!/usr/bin/env python3
"""Compare HIA rank fusion with the source-bound original Rust implementation."""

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

from cognitive_retrieval_rank_original import ROOT, build_original, require, sha

INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GUARD = bytes(range(1, 34))


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def request(channels):
    keys = sorted({key for channel in channels for key in channel})
    indices = {key: index for index, key in enumerate(keys)}
    return words(1, len(keys), *(len(channel) for channel in channels),
                 *(indices[key] for channel in channels for key in channel))


def cases():
    yield "empty", request([[] for _ in range(7)])
    for channel in range(7):
        for count in range(1, 33):
            values = [[] for _ in range(7)]
            values[channel] = list(reversed(range(count)))
            yield "each-channel-and-bound", request(values)
    yield "maximum-disjoint", request([list(range(c * 32, (c + 1) * 32)) for c in range(7)])
    yield "maximum-overlap", request([list(range(32)) for _ in range(7)])
    yield "duplicate-before-rank", request([[8, 8, 2, 8, 2, 4] for _ in range(7)])
    yield "cross-channel-ties", request([[0, 1], [1, 0], [], [], [], [], []])
    yield "single-repeated", request([[42] * 32 for _ in range(7)])
    rng = random.Random(0x525246)
    for _ in range(384):
        universe = rng.randrange(1, 225)
        channels = [[rng.randrange(universe) for _ in range(rng.randrange(33))] for _ in range(7)]
        yield "random-overlap-and-ties", request(channels)


def evaluate_original(binary, corpus, work):
    framed = b"".join(words(len(raw)) + raw for _, raw in corpus)
    (work / "original-input.bin").write_bytes(framed)
    result = subprocess.run([str(binary)], input=framed, capture_output=True, timeout=300)
    (work / "original-output.bin").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original Rust rank execution failed")
    expected, offset = [], 0
    for _ in corpus:
        require(offset + 8 <= len(result.stdout), "original result frame missing")
        size = struct.unpack_from("<Q", result.stdout, offset)[0]
        offset += 8
        require(offset + size <= len(result.stdout), "original result truncated")
        expected.append(result.stdout[offset:offset + size])
        offset += size
    require(offset == len(result.stdout), "original emitted extra results")
    return expected


class Probe:
    def __init__(self, library):
        self.handle = ctypes.CDLL(str(library))
        self.function = self.handle.codex_hia_cognitive_retrieval_rank
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, raw, expected, wanted, capacity, workspace_size, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (raw, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace_size)]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity,
                                 pointers[2], workspace_size)
        require(returned == wanted, f"rank return differs: expected {wanted}, got {returned}")
        require(bytes(buffers[0]) == before[0], "rank mutated borrowed source")
        wanted_output = bytearray(before[1])
        if expected is not None:
            wanted_output[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == wanted_output, "rank reply bytes, refusal output or guards differ")
        require(buffers[2][:len(GUARD)] == before[2][:len(GUARD)]
                and buffers[2][-len(GUARD):] == before[2][-len(GUARD):],
                "rank wrote outside workspace")
        if returned == SHORT:
            require(bytes(buffers[2]) == before[2], "rank wrote workspace on capacity refusal")
        if expected is not None:
            used = struct.unpack_from("<Q", raw, 8)[0] * 80
            require(buffers[2][len(GUARD) + used:] == before[2][len(GUARD) + used:],
                    "rank modified unused workspace suffix")
        return returned


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "rank ABI report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.cognitive-retrieval-rank-abi.v1", "passed": False,
              "production_admission": False, "native_calls": 0, "original_cases": 0,
              "failed": 0, "skipped": 0,
              "scope": "Seven bounded owner channel rank fusion; SQLite, authority and source revalidation remain owned by the existing store."}
    try:
        source = ROOT / "hia/cognitive_retrieval_rank.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_cognitive_retrieval_rank.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["cognitive_retrieval_rank"]
            require(component["source_sha256"] == sha(source), "rank source differs from build")
            require(component["codex_link_abi"]["library_sha256"] == sha(library),
                    "rank library differs from build")
            report["production_admission"] = True
        else:
            library = args.development_library.resolve()
            report["development_scope"] = "Isolated native differential execution; no complete product or build admission."
        bound = {str(path): sha(path) for path in (source, library, Path(__file__).resolve())}
        report["source_and_library"] = bound
        original, fixtures = build_original(work / "oracle", report)
        corpus = list(cases())
        expected = evaluate_original(original, corpus, work)
        report["input_sha256"] = sha(work / "original-input.bin")
        report["original_output_sha256"] = sha(work / "original-output.bin")
        probe = Probe(library)
        for (label, raw), reply in zip(corpus, expected, strict=True):
            size = struct.unpack_from("<Q", raw, 8)[0] * 80
            for fill, extra in ((0x00, 0), (0xA5, 17)):
                probe.call(raw, reply, len(reply), len(reply) + extra, size + extra, fill)
                report["native_calls"] += 1
            report["original_cases"] += 1
        # The smallest nonempty rank has a literal independent arithmetic anchor.
        literal = request([[0], [], [], [], [], [], []])
        literal_reply = words(1, 1, 0, 16393, 1, 1, 0, 0, 0, 0, 0, 0)
        probe.call(literal, literal_reply, len(literal_reply), 96, 80)
        report["native_calls"] += 1
        for (_, raw), reply in (list(zip(corpus, expected))[0],
                                list(zip(corpus, expected))[-1],
                                next((pair for pair in zip(corpus, expected)
                                      if pair[0][0] == "maximum-disjoint"))):
            work_bytes = struct.unpack_from("<Q", raw, 8)[0] * 80
            for capacity in sorted({0, 1, 7, 15, len(reply) - 1}):
                probe.call(raw, None, SHORT, capacity, work_bytes)
                report["native_calls"] += 1
            if work_bytes:
                for capacity in sorted({0, 1, 7, work_bytes - 1}):
                    probe.call(raw, None, SHORT, len(reply), capacity)
                    report["native_calls"] += 1
        malformed = [literal[:length] for length in range(len(literal))]
        malformed.extend([literal + b"\0", literal + b"\0" * 8])
        for offset, value in ((0, 0), (0, 2), (8, 225), (8, (1 << 64) - 1),
                              (16, 33), (72, 1), (72, (1 << 64) - 1)):
            raw = bytearray(literal)
            struct.pack_into("<Q", raw, offset, value)
            malformed.append(bytes(raw))
        for raw in malformed:
            for capacity in (0, 96):
                probe.call(raw, None, INVALID, capacity, 80)
                report["native_calls"] += 1
        # A dense key declaration cannot introduce a key absent from every channel.
        unused = bytearray(literal)
        struct.pack_into("<Q", unused, 8, 2)
        probe.call(bytes(unused), None, INVALID, 176, 160)
        report["native_calls"] += 1
        def concurrent(pair):
            (_, raw), reply = pair
            size = struct.unpack_from("<Q", raw, 8)[0] * 80
            return probe.call(raw, reply, len(reply), len(reply), size)
        with ThreadPoolExecutor(max_workers=4) as pool:
            completed = list(pool.map(concurrent, list(zip(corpus, expected))[-32:]))
        report["native_calls"] += len(completed)
        report["parallel_independent_calls"] = len(completed)
        require(all(sha(Path(path)) == digest for path, digest in {**bound, **fixtures}.items()),
                "rank source/library/original fixture changed during execution")
        require(sha(original) == report["original"]["binary_sha256"], "original oracle changed")
        if args.library_dir is not None:
            require(recheck_inputs(report), "native build inputs changed during ABI qualification")
        report["source_and_native_inputs_unchanged"] = True
        report["passed"] = report["native_calls"] > 0 and report["original_cases"] == len(corpus)
    except BaseException as error:
        report["failed"] += 1
        report["error"] = repr(error)
        report["traceback"] = traceback.format_exc()
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"],
                      "original_cases": report["original_cases"], "report": str(report_path)}))
    return report["passed"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--development-library", type=Path)
    parser.add_argument("--build-profile", default="current-locked", choices=("current-locked",))
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if run(args) else 1)


if __name__ == "__main__":
    main()
