#!/usr/bin/env python3
"""Original-Rust, full-identity and borrowed-buffer checks for path comparison HIA."""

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

from memory_engram_path_compare_original import (
    AUTHORITY, ROOT, build_original, original_replies, require, sha,
)

ALLOWED_ID_BYTES = frozenset(b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-:")
MAXIMUM = (1 << 64) - 1
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GUARD = bytes(range(1, 34))
MODULE = "memory_engram_path_compare"
REVISION = "dc7c2d68440cc030426054e19665b6f20a85290a"
QUALIFICATION_PATHS = (
    "hia/memory_engram_path_compare.hepta",
    "hia/tests/test_memory_engram_path_compare_abi.py",
    "hia/tests/memory_engram_path_compare_original.py",
    "hia/tests/fixtures/memory_engram_path_compare/engram.rs.txt",
    "hia/tests/fixtures/memory_engram_path_compare/fixed.rs.txt",
    "hia/tests/fixtures/memory_engram_path_compare/identity.rs.txt",
    "hia/tests/fixtures/memory_engram_path_compare/bounded.rs.txt",
    "codex-rs/hepta-memory-retrieval/src/engram.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_path_compare.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_path_compare_tests.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_tests.rs",
    "codex-rs/hepta-memory-retrieval/src/generator.rs",
    "codex-rs/hepta-memory-retrieval/Cargo.toml",
    "codex-rs/utils/hia-native/src/engram_path_compare.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
    "codex-rs/hepta-types/src/fixed.rs",
    "codex-rs/hepta-types/src/identity.rs",
    "codex-rs/hepta-types/src/bounded.rs",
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


def request(left, right, left_source=b"a", left_target=b"b", right_source=b"a",
            right_target=b"b", left_relation=0, right_relation=0):
    ids = (left_source, left_target, right_source, right_target)
    return words(1, left & MAXIMUM, right & MAXIMUM, left_relation, right_relation,
                 *(len(value) for value in ids)) + b"".join(ids)


def exact_reply(raw):
    """Independent full-integer and Python byte-tuple ordering."""
    require(len(raw) >= 72, "oracle needs a complete pair header")
    fields = struct.unpack_from("<9Q", raw)
    version, _, _, left_relation, right_relation, *lengths = fields
    require(version == 1 and left_relation < 8 and right_relation < 8,
            "oracle needs valid relation tags")
    require(all(1 <= length <= 128 for length in lengths)
            and len(raw) == 72 + sum(lengths), "oracle needs exact full identities")
    ids, offset = [], 72
    for length in lengths:
        value = raw[offset:offset + length]
        require(all(octet in ALLOWED_ID_BYTES for octet in value), "invalid Stable grammar")
        ids.append(value)
        offset += length
    left = struct.unpack_from("<q", raw, 8)[0]
    right = struct.unpack_from("<q", raw, 16)[0]
    first = (-abs(left), ids[0], ids[1], left_relation)
    second = (-abs(right), ids[2], ids[3], right_relation)
    return words(1, int(first < second))


def cases():
    extrema = (-(1 << 63), -(1 << 63) + 1, -(1 << 32), -2, -1, 0, 1, 2,
               1 << 32, (1 << 63) - 2, (1 << 63) - 1)
    for left, right in itertools.product(extrema, repeat=2):
        yield "full-i64-magnitudes", request(left, right, b"z", b"z", b"a", b"a")
    for left_relation, right_relation in itertools.product(range(8), repeat=2):
        yield "all-relation-tags", request(-1, 1, left_relation=left_relation,
                                          right_relation=right_relation)
    for left_byte, right_byte in itertools.product(sorted(ALLOWED_ID_BYTES), repeat=2):
        yield "complete-Stable-alphabet-order", request(
            -1, 1, b"a" + bytes([left_byte]), b"z", b"a" + bytes([right_byte]), b"a")
    for count in range(1, 129):
        left, right = b"x" * (count - 1) + b"Z", b"x" * (count - 1) + b"a"
        yield "every-length-final-source-byte", request(1, -1, left, b"z", right, b"a")
        yield "every-length-final-target-byte", request(1, -1, b"same", left, b"same", right)
        yield "every-length-reversed-source", request(1, -1, right, b"a", left, b"z")
        if count < 128:
            yield "proper-prefix-source", request(1, -1, left, b"z", left + b"A", b"a")
            yield "proper-prefix-target", request(1, -1, b"same", left, b"same", left + b"A")
    yield "all-128-byte-identical-ids", request(-(1 << 63), -(1 << 63),
                                               *(b"x" * 128,) * 4, 7, 7)
    yield "magnitude-overrides-every-identity-key", request(
        (1 << 63) - 1, 1, b"z" * 128, b"z" * 128, b"a", b"a", 7, 0)
    rng = random.Random(0x50415448434F4D50)
    alphabet = tuple(sorted(ALLOWED_ID_BYTES))
    for _ in range(1024):
        ids = [bytes(rng.choice(alphabet) for _ in range(rng.randrange(1, 129)))
               for _ in range(4)]
        yield "full-domain-random", request(
            rng.randrange(-(1 << 63), 1 << 63), rng.randrange(-(1 << 63), 1 << 63),
            *ids, rng.randrange(8), rng.randrange(8))


class Probe:
    def __init__(self, library):
        self.handle = ctypes.CDLL(str(library))
        self.entry = self.handle.codex_hia_memory_engram_path_compare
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
            require(returned == 16 and len(expected) == 16 and capacity >= 16,
                    "invalid native probe expectation")
            wanted[len(GUARD):len(GUARD) + 16] = expected
        require(actual == returned, f"native return differs: {actual} != {returned}")
        require(bytes(buffers[0]) == before[0], "native changed source or its guards")
        require(buffers[1] == wanted, "native changed result, unused output, or guards")
        require(bytes(buffers[2]) == before[2], "native changed the unused workspace")
        return actual


def malformed_frames():
    full = request(-1, 1, *(b"x" * 128,) * 4)
    for length in range(72):
        yield "short-header", full[:length]
    for at, values in ((0, (0, 2, MAXIMUM)), (24, (8, MAXIMUM)), (32, (8, MAXIMUM))):
        for value in values:
            raw = bytearray(full)
            raw[at:at + 8] = words(value)
            yield "bad-header-word", bytes(raw)
    for at in (40, 48, 56, 64):
        for length in (0, 129, MAXIMUM):
            raw = bytearray(full)
            raw[at:at + 8] = words(length)
            yield "bad-ID-length", bytes(raw)
    for length in range(72, len(full)):
        yield "truncated-payload", full[:length]
    for raw in (request(0, 0), full):
        yield "trailing-byte", raw + b"\0"
        yield "trailing-word", raw + words(0)
    for slot in range(4):
        for relative in (0, 127):
            for bad in (0, 32, 47, 64, 91, 96, 123, 127, 128, 255):
                raw = bytearray(full)
                raw[72 + slot * 128 + relative] = bad
                yield "bad-Stable-byte", bytes(raw)


def current_sources(report):
    contract_path = ROOT / ("hia/" + MODULE + ".buffer_contract.json")
    source = ROOT / ("hia/" + MODULE + ".hepta")
    contract = json.loads(contract_path.read_bytes())
    lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
    require(contract["schema"] == "codex.hia.memory-engram-path-compare-buffer-contract.v1"
            and contract["source_sha256"] == sha(source)
            and contract["source_bytes"] == source.stat().st_size,
            "current path comparator source or contract differs")
    require(contract["source_authority"] == AUTHORITY
            and contract["hepta_revision"] == REVISION == lock["revision"]
            and lock["bootstrap_sha256"] == "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a",
            "path comparator original authority or compiler pin differs")
    rows = contract.get("qualification_sources")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and [row.get("path") for row in rows] == list(QUALIFICATION_PATHS),
            "current path comparator source inventory differs")
    bound = {str(source): sha(source), str(contract_path): sha(contract_path)}
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification source fields differ")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "qualification source must be regular")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                "current path comparator input changed: " + row["path"])
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
        bound[str(path)] = row["sha256"]
    report["current_qualification_sources"] = rows
    return bound


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "preserve the existing path comparator report")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "codex.hia.memory-engram-path-compare-abi.v1",
        "passed": False, "skipped": 0, "native_calls": 0,
        "production_admission": False, "whole_memory_domain_qualified": False,
        "scope": "Exact full-i64/full-ID comparator at the original receipt adjacency check.",
    }
    probe = None
    try:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        library = directory / ("libcodex_hia_" + MODULE + ".so")
        source = ROOT / ("hia/" + MODULE + ".hepta")
        require(str(library) in report["inputs"], "path comparator native library was not admitted")
        build = json.loads((directory / "build.json").read_bytes())
        component = build["modules"][MODULE]
        require(component["source_sha256"] == sha(source)
                and component["codex_link_abi"]["library_sha256"] == sha(library),
                "path comparator native artifact differs from the admitted build")
        bound = current_sources(report)
        binary, original_inputs = build_original(work / "oracle", report)
        bound.update(original_inputs)
        report["inputs"].update(bound)
        require(recheck_inputs(report), "path comparator inputs changed before original execution")
        corpus = list(cases())
        replies = original_replies(binary, corpus, work, report)
        for (label, raw), reply in zip(corpus, replies, strict=True):
            require(reply == exact_reply(raw), "compiled original and independent tuple oracle differ: " + label)
        report["independent_reference_comparisons"] = len(corpus)
        require(recheck_inputs(report), "path comparator inputs changed before native calls")
        report["production_admission"] = True
        probe = Probe(library)
        for index, ((_, raw), reply) in enumerate(zip(corpus, replies, strict=True)):
            probe.call(raw, reply, 16, 16 + index % 17,
                       workspace=(0, 1, 37)[index % 3], fill=0 if index % 2 else 0xA5)
        invalid_count = 0
        for label, raw in malformed_frames():
            for capacity in (0, 1, 15, 16, 33):
                probe.call(raw, None, INVALID, capacity, workspace=37)
                invalid_count += 1
        report["invalid_frame_calls"] = invalid_count
        for raw in (request(0, 0), request(-1, 1),
                    request(-(1 << 63), (1 << 63) - 1, *(b"x" * 128,) * 4)):
            for capacity in range(16):
                probe.call(raw, None, SHORT, capacity, workspace=37)
        pairs = list(zip(corpus[:64], replies[:64], strict=True))
        def concurrent(pair):
            (_, raw), reply = pair
            probe.call(raw, reply, 16, 33, workspace=37)
        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(concurrent, pairs))
        require(recheck_inputs(report), "path comparator inputs changed during qualification")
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
        "passed", "native_calls", "independent_reference_comparisons", "skipped",
        "production_admission")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
