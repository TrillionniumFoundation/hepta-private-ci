#!/usr/bin/env python3
"""Original-arithmetic and borrowed-buffer checks for active-confidence HIA."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import itertools
import hashlib
import json
from pathlib import Path
import random
import struct
import threading
import traceback

from memory_engram_active_confidence_original import (
    AUTHORITY, ROOT, build_original, original_replies, require, sha,
)

ONE = 1 << 32
MAXIMUM = (1 << 64) - 1
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GUARD = bytes(range(1, 34))
MODULE = "memory_engram_active_confidence"
REVISION = "dc7c2d68440cc030426054e19665b6f20a85290a"
QUALIFICATION_PATHS = (
    "hia/memory_engram_active_confidence.hepta",
    "hia/tests/test_memory_engram_active_confidence_abi.py",
    "hia/tests/memory_engram_active_confidence_original.py",
    "hia/tests/fixtures/memory_engram_active_confidence/engram.rs.txt",
    "hia/tests/fixtures/memory_engram_active_confidence/fixed.rs.txt",
    "codex-rs/hepta-memory-retrieval/src/engram.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_confidence.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_confidence_tests.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_tests.rs",
    "codex-rs/hepta-memory-retrieval/src/generator.rs",
    "codex-rs/hepta-memory-retrieval/Cargo.toml",
    "codex-rs/utils/hia-native/src/engram_active_confidence.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "codex-rs/hepta-types/src/fixed.rs",
    "codex-rs/hepta-memory/Cargo.toml",
    "codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs",
    "codex-rs/hepta-agentd/Cargo.toml",
    "codex-rs/Cargo.toml",
    "codex-rs/Cargo.lock",
    "hia/toolchain.json",
    "hia/joint_module_roles.json",
    "hia/cargo_build.rs",
    "hia/build.py",
    "hia/consumer_manifest.py",
    "hia/validate.py",
    "hia/tests/test_network_host_abi.py",
    "codex-rs/rust-toolchain.toml",
)


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def request(rows):
    return words(1, len(rows)) + b"".join(words(a, c) for a, c in rows)


def exact_reply(raw):
    """Independent wide-integer oracle; no limb algorithm or Q32 operation."""
    require(len(raw) >= 16, "oracle needs a complete valid frame")
    version, count = struct.unpack_from("<2Q", raw)
    require(version == 1 and count <= 448 and len(raw) == 16 + 16 * count,
            "oracle needs the bounded production frame")
    total = weighted = 0
    for index in range(count):
        a, c = struct.unpack_from("<2Q", raw, 16 + 16 * index)
        require(1 <= a <= ONE and c <= ONE, "oracle node is outside the proven domain")
        total += a
        weighted += a * c
        require(total < (1 << 128) and weighted < (1 << 128), "original u128 overflow")
    result = weighted // total if count else 0
    require(0 <= result <= ONE, "original result is not a probability")
    return words(1, 0, result)


def cases():
    named = (
        ("empty", []),
        ("single-lowest-bit", [(1, 1)]),
        ("preserve-low-bit-before-final-division", [(1, 1), (1, 1)]),
        ("single-maximum-product", [(ONE, ONE)]),
        ("zero-confidence", [(1, 0), (ONE, 0)]),
        ("half-confidence-non-power-of-two-total", [(ONE, ONE // 2)] * 3),
        ("floor-not-nearest", [(1, 0), (2, 1)]),
        ("high-limb-plus-low-limb-carry", [(ONE, ONE), (ONE - 1, ONE)] * 3),
        ("nonendpoint-carries", [(ONE - 1, ONE - 1)] * 448),
        ("mixed-tiny-and-maximum", [(1, ONE), (ONE, 1), (3, ONE - 1)]),
    )
    for label, rows in named:
        yield label, request(rows)
    small = tuple(itertools.product((1, 2, 3, 4, 7, 8), (0, 1, 2, 3, 4, ONE)))
    endpoints = tuple(itertools.product((1, 2, ONE // 2, ONE - 1, ONE),
                                       (0, 1, ONE // 2, ONE - 1, ONE)))
    for label, points in (("small", small), ("endpoint", endpoints)):
        for row in points:
            yield label + "-single", request([row])
        for pair in itertools.product(points, repeat=2):
            yield label + "-pair", request(pair)
    for count in range(449):
        yield "every-count-maximum-product", request([(ONE, ONE)] * count)
        yield "every-count-carry-products", request([(ONE - 1, ONE - 1)] * count)
    for rows in itertools.permutations(((1, 0), (ONE, ONE), (3, ONE // 2))):
        yield "all-small-permutations", request(rows)
    rng = random.Random(0x414354495645434F)
    for index in range(1024):
        count = rng.randrange(449)
        rows = ([(rng.randrange(1, ONE + 1), rng.randrange(ONE + 1))
                 for _ in range(count)] if index % 2
                else [rng.choice(endpoints) for _ in range(count)])
        yield "full-domain-random", request(rows)
    base = [(1, 1), (ONE, ONE), (ONE - 1, 1), (3, ONE // 2)] * 16
    for _ in range(64):
        rng.shuffle(base)
        yield "fixed-multiset-permutation", request(base)


class Probe:
    def __init__(self, library):
        self.handle = ctypes.CDLL(str(library))
        self.entry = self.handle.codex_hia_memory_engram_active_confidence
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.calls = 0
        self.lock = threading.Lock()

    def call(self, raw, expected, returned, capacity, workspace=0, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in (
            raw, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace)]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
                    for value in arrays]
        actual = self.entry(pointers[0], len(raw), pointers[1], capacity,
                            pointers[2], workspace)
        with self.lock:
            self.calls += 1
        wanted = bytearray(before[1])
        if expected is not None:
            require(returned == 24 and len(expected) == 24 and capacity >= 24,
                    "invalid native probe expectation")
            wanted[len(GUARD):len(GUARD) + 24] = expected
        require(actual == returned, f"native return differs: {actual} != {returned}")
        require(bytes(buffers[0]) == before[0], "native changed source or its guards")
        require(buffers[1] == wanted, "native changed result, unused output, or guards")
        require(bytes(buffers[2]) == before[2], "native changed the unused workspace")
        return actual


def malformed_frames():
    valid = request([(ONE, ONE)])
    for length in range(16):
        yield "short-header", valid[:length]
    for version in (0, 2, MAXIMUM):
        yield "invalid-version", words(version, 0)
    for count in (449, MAXIMUM):
        yield "invalid-count", words(1, count)
    for raw in (request([]), valid, request([(ONE, ONE)] * 448)):
        if len(raw) > 16:
            yield "truncated-row", raw[:-1]
            yield "missing-last-row", raw[:-16]
        yield "trailing-byte", raw + b"\0"
        yield "trailing-word", raw + words(0)
    for count, indices in ((1, (0,)), (448, (0, 447))):
        for index in indices:
            for activation in (0, ONE + 1, 1 << 63, MAXIMUM):
                rows = [(ONE, ONE)] * count
                rows[index] = (activation, ONE)
                yield "invalid-activation", request(rows)
            for confidence in (ONE + 1, 1 << 63, MAXIMUM):
                rows = [(ONE, ONE)] * count
                rows[index] = (ONE, confidence)
                yield "invalid-confidence", request(rows)


def current_sources(report):
    contract_path = ROOT / ("hia/" + MODULE + ".buffer_contract.json")
    source = ROOT / ("hia/" + MODULE + ".hepta")
    contract = json.loads(contract_path.read_bytes())
    lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
    require(contract["schema"] == "codex.hia.memory-engram-active-confidence-buffer-contract.v1"
            and contract["source_sha256"] == sha(source)
            and contract["source_bytes"] == source.stat().st_size,
            "current confidence source or contract differs")
    require(contract["source_authority"] == AUTHORITY
            and contract["hepta_revision"] == REVISION == lock["revision"]
            and lock["bootstrap_sha256"] == "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a",
            "confidence original authority or compiler pin differs")
    rows = contract.get("qualification_sources")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and [row.get("path") for row in rows] == list(QUALIFICATION_PATHS),
            "current confidence source inventory differs")
    bound = {str(source): sha(source), str(contract_path): sha(contract_path)}
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification source fields differ")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "qualification source must be regular")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                "current confidence input changed: " + row["path"])
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
        bound[str(path)] = row["sha256"]
    report["current_qualification_sources"] = rows
    return bound


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "preserve the existing confidence report")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "codex.hia.memory-engram-active-confidence-abi.v1",
        "passed": False, "skipped": 0, "native_calls": 0,
        "production_admission": False, "whole_memory_domain_qualified": False,
        "scope": "Exact active-confidence arithmetic at the two bounded production calls.",
    }
    probe = None
    try:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        library = directory / ("libcodex_hia_" + MODULE + ".so")
        source = ROOT / ("hia/" + MODULE + ".hepta")
        require(str(library) in report["inputs"], "confidence native library was not admitted")
        build = json.loads((directory / "build.json").read_bytes())
        component = build["modules"][MODULE]
        require(component["source_sha256"] == sha(source)
                and component["codex_link_abi"]["library_sha256"] == sha(library),
                "confidence native artifact differs from the admitted build")
        bound = current_sources(report)
        binary, original_inputs = build_original(work / "oracle", report)
        bound.update(original_inputs)
        report["inputs"].update(bound)
        require(recheck_inputs(report), "confidence inputs changed before original execution")
        corpus = list(cases())
        replies = original_replies(binary, corpus, work, report)
        for (label, raw), reply in zip(corpus, replies, strict=True):
            require(reply == exact_reply(raw), "compiled original and integer oracle differ: " + label)
        report["independent_integer_comparisons"] = len(corpus)
        require(recheck_inputs(report), "confidence inputs changed before native calls")
        report["production_admission"] = True
        probe = Probe(library)
        for index, ((_, raw), reply) in enumerate(zip(corpus, replies, strict=True)):
            probe.call(raw, reply, 24, 24 + index % 17,
                       workspace=(0, 1, 37)[index % 3], fill=0 if index % 2 else 0xA5)
        invalid_count = 0
        for label, raw in malformed_frames():
            for capacity in (0, 1, 23, 24, 41):
                probe.call(raw, None, INVALID, capacity, workspace=37)
                invalid_count += 1
        report["invalid_frame_calls"] = invalid_count
        for raw in (request([]), request([(1, 1)]), request([(ONE, ONE)] * 448)):
            for capacity in range(24):
                probe.call(raw, None, SHORT, capacity, workspace=37)
        pairs = list(zip(corpus[:64], replies[:64], strict=True))
        def concurrent(pair):
            (_, raw), reply = pair
            probe.call(raw, reply, 24, 41, workspace=37)
        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(concurrent, pairs))
        require(recheck_inputs(report), "confidence inputs changed during qualification")
        report["native_abi_passed"] = True
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        if probe is not None:
            report["native_calls"] = probe.calls
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with report_path.open("x") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
    print(json.dumps({key: report[key] for key in (
        "passed", "native_calls", "independent_integer_comparisons", "skipped",
        "production_admission")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
