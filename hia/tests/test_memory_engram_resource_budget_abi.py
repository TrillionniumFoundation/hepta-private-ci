#!/usr/bin/env python3
"""Exact original resource-budget prefix and borrowed-buffer ABI qualification."""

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

from memory_engram_resource_budget_original import (
    AUTHORITY, ROOT, build_original, original_replies, require, sha,
)

MAXIMUM = (1 << 64) - 1
COUNTER_MAX = (1 << 32) - 1
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GUARD = bytes(range(1, 34))
MODULE = "memory_engram_resource_budget"
QUALIFICATION_PATHS = (
    "hia/memory_engram_resource_budget.hepta",
    "hia/tests/test_memory_engram_resource_budget_abi.py",
    "hia/tests/memory_engram_resource_budget_original.py",
    "hia/tests/fixtures/memory_engram_resource_budget/engram.rs.txt",
    "hia/tests/fixtures/memory_engram_resource_budget/generation_bound.rs.txt",
    "codex-rs/hepta-memory-retrieval/src/engram.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_resource_budget.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_resource_budget_tests.rs",
    "codex-rs/hepta-memory-retrieval/src/engram_tests.rs",
    "codex-rs/hepta-memory-retrieval/src/generator.rs",
    "codex-rs/hepta-memory-retrieval/src/generation_bound.rs",
    "codex-rs/hepta-memory-retrieval/Cargo.toml",
    "codex-rs/utils/hia-native/src/engram_resource_budget.rs",
    "codex-rs/utils/hia-native/src/borrowed.rs",
    "codex-rs/utils/hia-native/Cargo.toml",
    "codex-rs/utils/hia-native/build.rs",
    "codex-rs/utils/hia-native/src/lib.rs",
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


def request(candidates, nodes, traversals, active, steps):
    return words(1, candidates, nodes, traversals, active, steps)


def exact_reply(raw):
    """Independent integer budget predicates in the original error order."""
    require(len(raw) == 48, "oracle needs the exact six-word frame")
    version, candidates, nodes, traversals, active, steps = struct.unpack("<6Q", raw)
    require(version == 1 and all(value <= COUNTER_MAX for value in (
        candidates, nodes, traversals, active)) and steps <= 255,
        "oracle needs the original u32 counters and u8 step domain")
    if not 1 <= steps <= 4:
        tag = 1
    elif candidates > 512:
        tag = 2
    elif nodes > 4096:
        tag = 3
    elif active > 448 or active > nodes:
        tag = 4
    elif traversals > 32768 * steps:
        tag = 5
    else:
        tag = 0
    return words(1, tag)


def cases():
    yield "empty-valid-budget", request(0, 0, 0, 0, 1)
    yield "all-admitted-upper-bounds", request(512, 4096, 131072, 448, 4)
    for steps in (0, 1, 4, 255):
        yield "all-u32-maxima-original-priority", request(
            COUNTER_MAX, COUNTER_MAX, COUNTER_MAX, COUNTER_MAX, steps)
    for steps in range(256):
        yield "complete-u8-step-domain", request(512, 4096, 0, 448, steps)
    boundaries = (
        (0, 1, 511, 512, 513, COUNTER_MAX),
        (0, 1, 4095, 4096, 4097, COUNTER_MAX),
        (0, 1, 32767, 32768, 32769, 131071, 131072, 131073, COUNTER_MAX),
        (0, 1, 447, 448, 449, COUNTER_MAX),
    )
    for index, values in enumerate(boundaries):
        for value in values:
            fields = [1, 4096, 0, 1]
            fields[index] = value
            yield "individual-counter-boundary", request(*fields, 1)
    for candidates, nodes, traversals, active, steps in itertools.product(
            (0, 512, 513, COUNTER_MAX),
            (0, 448, 4096, 4097, COUNTER_MAX),
            (0, 32768, 32769, 131072, COUNTER_MAX),
            (0, 1, 448, 449, COUNTER_MAX),
            (0, 1, 4, 5, 255)):
        yield "crossed-budget-error-priority", request(candidates, nodes, traversals, active, steps)
    for steps in range(1, 5):
        limit = 32768 * steps
        for traversals in (limit - 1, limit, limit + 1):
            yield "per-step-traversal-boundary", request(512, 4096, traversals, 448, steps)
    for nodes in (0, 1, 2, 447, 448, 4096):
        for active in (max(0, nodes - 1), nodes, nodes + 1):
            yield "active-versus-expanded-boundary", request(512, nodes, 0, active, 4)
    rng = random.Random(0x4255444745545631)
    for _ in range(1024):
        yield "full-typed-domain-random", request(
            *(rng.randrange(1 << 32) for _ in range(4)), rng.randrange(256))
        yield "near-admission-random", request(
            rng.randrange(515), rng.randrange(4100), rng.randrange(131076),
            rng.randrange(452), rng.randrange(7))


class Probe:
    def __init__(self, library):
        self.handle = ctypes.CDLL(str(library))
        self.entry = self.handle.codex_hia_memory_engram_resource_budget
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
    full = request(1, 4096, 0, 448, 1)
    for length in range(48):
        yield "short-frame", full[:length]
    for version in (0, 2, MAXIMUM):
        yield "wrong-version", words(version) + full[8:]
    for offset in (8, 16, 24, 32):
        for value in (1 << 32, MAXIMUM):
            raw = bytearray(full)
            raw[offset:offset + 8] = words(value)
            yield "counter-exceeds-u32", bytes(raw)
    for value in (256, MAXIMUM):
        yield "steps-exceed-u8", full[:40] + words(value)
    for raw in (full, request(COUNTER_MAX, COUNTER_MAX, COUNTER_MAX, COUNTER_MAX, 0)):
        yield "trailing-byte", raw + b"\0"
        yield "trailing-word", raw + words(0)
    for steps in (0, 1):
        for offset in (8, 16, 24, 32):
            raw = bytearray(request(COUNTER_MAX, COUNTER_MAX, COUNTER_MAX, COUNTER_MAX, steps))
            raw[offset:offset + 8] = words(1 << 32)
            yield "framing-precedes-semantic-errors", bytes(raw)


def short_output_cases():
    return (
        request(0, 0, 0, 0, 1),
        request(0, 0, 0, 0, 0),
        request(513, 0, 0, 0, 1),
        request(0, 4097, 0, 0, 1),
        request(0, 0, 0, 1, 1),
        request(0, 0, 32769, 0, 1),
    )


def current_sources(report):
    contract_path = ROOT / ("hia/" + MODULE + ".buffer_contract.json")
    source = ROOT / ("hia/" + MODULE + ".hepta")
    contract = json.loads(contract_path.read_bytes())
    lock_path = ROOT / "hia/toolchain.json"
    lock = json.loads(lock_path.read_bytes())
    require(contract["schema"] == "codex.hia.memory-engram-resource-budget-buffer-contract.v1"
            and contract["source_sha256"] == sha(source)
            and contract["source_bytes"] == source.stat().st_size,
            "current resource budget source or contract differs")
    require(contract["source_authority"] == AUTHORITY,
            "resource budget original authority differs")
    # native_inputs admitted this complete lock, including the bootstrap image.
    # Bind the contract to that exact input instead of one compiler release.
    require(report.get("native_build", {}).get("current_manifest_verified") is True
            and report.get("inputs", {}).get(str(lock_path)) == sha(lock_path)
            and contract["hepta_revision"] == lock["revision"],
            "resource budget contract differs from the admitted current compiler")
    rows = contract.get("qualification_sources")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and [row.get("path") for row in rows] == list(QUALIFICATION_PATHS),
            "current resource budget source inventory differs")
    bound = {str(source): sha(source), str(contract_path): sha(contract_path)}
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification source fields differ")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "qualification source must be regular")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                "current resource budget input changed: " + row["path"])
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
        bound[str(path)] = row["sha256"]
    report["current_qualification_sources"] = rows
    return bound


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), "preserve the existing resource budget report")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "codex.hia.memory-engram-resource-budget-abi.v1",
        "passed": False, "skipped": 0, "native_calls": 0,
        "production_admission": False, "whole_memory_domain_qualified": False,
        "scope": "Exact original resource-budget prefix; the complete validator and real digest are covered by separate owner tests.",
        "original_budget_prefix_only": True,
        "complete_resource_validator_executed": False,
    }
    probe = None
    try:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        library = directory / ("libcodex_hia_" + MODULE + ".so")
        source = ROOT / ("hia/" + MODULE + ".hepta")
        require(str(library) in report["inputs"], "resource budget native library was not admitted")
        build = json.loads((directory / "build.json").read_bytes())
        component = build["modules"][MODULE]
        require(component["source_sha256"] == sha(source)
                and component["codex_link_abi"]["library_sha256"] == sha(library),
                "resource budget native artifact differs from the admitted build")
        bound = current_sources(report)
        binary, original_inputs = build_original(work / "oracle", report)
        bound.update(original_inputs)
        report["inputs"].update(bound)
        require(recheck_inputs(report), "resource budget inputs changed before original execution")
        corpus = list(cases())
        report["well_formed_frame_cases"] = len(corpus)
        replies = original_replies(binary, corpus, work, report)
        for (label, raw), reply in zip(corpus, replies, strict=True):
            require(reply == exact_reply(raw), "compiled original and independent integer budget oracle differ: " + label)
        report["independent_reference_comparisons"] = len(corpus)
        require(recheck_inputs(report), "resource budget inputs changed before native calls")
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
        short_count = 0
        for raw in short_output_cases():
            for capacity in range(16):
                probe.call(raw, None, SHORT, capacity, workspace=37)
                short_count += 1
        report["short_output_calls"] = short_count
        pairs = list(zip(corpus[:64], replies[:64], strict=True))
        def concurrent(pair):
            (_, raw), reply = pair
            probe.call(raw, reply, 16, 33, workspace=37)
        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(concurrent, pairs))
        require(recheck_inputs(report), "resource budget inputs changed during qualification")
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
