#!/usr/bin/env python3
"""Exhaust the original one-event Memory outcome protocol against HIA machine code."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import itertools
import json
from pathlib import Path
import struct
import threading

import memory_outcome_transition_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
INPUT_BYTES, OUTPUT_BYTES = 40, 72
GUARD = bytes(range(1, 34))
require = oracle.require


def request(present=0, state=0, kind=0, duplicate=0):
    return struct.pack("<5Q", 1, present, state, kind, duplicate)


def canonical(raw):
    if len(raw) != INPUT_BYTES:
        return False
    words = struct.unpack("<5Q", raw)
    return (words[0] == 1 and words[1] <= 1 and words[2] <= 4
            and words[3] <= 6 and words[4] <= 1)


def cases():
    # Include noncanonical-for-the-host absent-state metadata. Its valid raw
    # range is ignored by the complete original decision and must stay ignored.
    all_inputs = [request(*values) for values in itertools.product(
        (0, 1), range(5), range(7), (0, 1),
    )]
    for raw in all_inputs:
        yield "complete-state-kind-duplicate-priority", raw, OUTPUT_BYTES, b""
    for raw, capacity in itertools.product(all_inputs, range(OUTPUT_BYTES)):
        yield "short-output-before-semantic-result", raw, capacity, b""
    for raw, capacity, workspace in itertools.product(
            all_inputs, (OUTPUT_BYTES, OUTPUT_BYTES + 1, 128),
            (b"", b"\xa5", bytes(range(31)), bytes(range(256)))):
        yield "guarded-buffers-and-unchanged-workspace", raw, capacity, workspace
    good = request()
    for size in range(INPUT_BYTES + 41):
        yield "exact-source-extent", (good + b"\x5a" * 40)[:size], OUTPUT_BYTES, b""
    for index, value in itertools.product(range(5), (0, 1, 2, 4, 5, 6, 7, 1 << 32, MAX)):
        raw = bytearray(good)
        struct.pack_into("<Q", raw, index * 8, value)
        for capacity in (0, OUTPUT_BYTES - 1, OUTPUT_BYTES):
            yield "range-refusal-before-capacity", bytes(raw), capacity, b"\x5a" * 17


class NativeProbe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, capacity, workspace = case
        wanted = INVALID if not canonical(raw) else SHORT if capacity < OUTPUT_BYTES else OUTPUT_BYTES
        payload = expected[raw] if wanted == OUTPUT_BYTES else b""
        buffers = [bytearray(GUARD + body + GUARD)
                   for body in (raw, b"\xa5" * capacity, workspace)]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity,
                                 pointers[2], len(workspace))
        wanted_output = bytearray(before[1])
        wanted_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label] += 1
            self.counts["accepted" if returned == OUTPUT_BYTES else "refused"] += 1
        require(returned == wanted and buffers[0] == before[0]
                and buffers[1] == wanted_output and buffers[2] == before[2],
                json.dumps(dict(label=label, source=raw.hex(), capacity=capacity,
                                wanted=wanted, returned=returned,
                                expected=bytes(wanted_output).hex(),
                                output=bytes(buffers[1]).hex(),
                                source_unchanged=buffers[0] == before[0],
                                workspace_unchanged=buffers[2] == before[2])))


def exercise(library, symbol, work, report):
    binary = oracle.build_original(work, report)
    corpus = list(cases())
    requests = [raw for _, raw, capacity, _ in corpus if canonical(raw) and capacity >= OUTPUT_BYTES]
    expected = oracle.evaluate(binary, requests, work, report)
    observations = [struct.unpack("<9Q", value) for value in expected.values()]
    require(len(expected) == 140, "complete finite raw decision domain must execute")
    require({value[3] for value in observations if value[1] == 1} == {1, 2, 3, 4},
            "all four original corruption decisions must execute")
    require({value[2] for value in observations if value[1] == 0} == set(range(5)),
            "all five next states must execute")
    probe = NativeProbe(library, symbol)
    admitted = [case for case in corpus if case[0] == "complete-state-kind-duplicate-priority"]
    parallel = (admitted * 8)[:1024]
    try:
        for case in corpus:
            probe.call(case, expected)
        with ThreadPoolExecutor(max_workers=32) as pool:
            list(pool.map(lambda case: probe.call(("parallel-32", *case[1:]), expected), parallel))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] == len(corpus) + len(parallel),
            "incomplete native Memory outcome observations")
    oracle.recheck_original(report)


def verify(args, report):
    source = ROOT / "hia/memory_outcome_transition.hepta"
    bindings = {}
    if args.development_library:
        library = args.development_library.resolve(strict=True)
        symbol = "f0"
        report["production_admission"] = False
        report["build_profile"] = "development-isolated"
    else:
        from test_network_host_abi import native_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        library = directory / "libcodex_hia_memory_outcome_transition.so"
        symbol = "codex_hia_memory_outcome_transition"
        require(str(library) in report["inputs"], "Memory outcome library not admitted")
        bindings.update(report["inputs"])
        report["production_admission"] = True
    _, manifest, fixture_inputs = oracle.frozen_source()
    bindings.update(fixture_inputs)
    paths = [source, library, Path(__file__).resolve(), Path(oracle.__file__).resolve()]
    if not args.development_library:
        paths.extend(ROOT / name for name in (
            "codex-rs/Cargo.lock",
            "codex-rs/hepta-memory/src/local_lease_outbox.rs",
            "codex-rs/hepta-memory/src/local_outcome_transition_native.rs",
            "codex-rs/hepta-memory/src/local_outcome_transition_native_tests.rs",
            "codex-rs/hepta-memory/src/local_outcome_transition_tests.rs",
            "codex-rs/hepta-memory/src/local_outcome_transition_store_tests.rs",
            "codex-rs/utils/hia-native/src/memory_outcome_transition.rs",
        ))
    bindings.update({str(path): oracle.file_digest(path) for path in paths})
    contract_path = ROOT / "hia/memory_outcome_transition.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.memory-outcome-transition-buffer-contract.v1"
            and contract["source_sha256"] == bindings[str(source)]
            and contract["source_bytes"] == source.stat().st_size
            and contract["source_authority"] == manifest,
            "Memory outcome contract/source differs")
    bindings[str(contract_path)] = oracle.file_digest(contract_path)
    report["inputs"] = bindings
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items()),
            "Memory outcome input changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, symbol, work, report)
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items()),
            "Memory outcome input changed during invocation")
    if not args.development_library:
        from test_network_host_abi import recheck_inputs
        require(recheck_inputs(report), "native build inputs changed during Memory outcome qualification")
    report["source_and_native_inputs_unchanged"] = True
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--library-dir", type=Path)
    mode.add_argument("--development-library", type=Path)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "qualification output must be outside the checkout")
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(
        schema="codex.hia.memory-outcome-transition-abi.v1",
        passed=False, skipped=0, native_calls=0, native_abi_passed=False,
        whole_memory_store_migrated=False, complete_owner_qualified=False,
        scope="Exhaustive one-event state/kind/duplicate decisions against the full unchanged "
              "frozen Rust function; original map/seen mutation, exact frames, capacity, borrowed "
              "buffer canaries and 32 parallel callers. Ordered row checks, SQL transactions, "
              "authoritative writes and recovery require the real Memory owner gate.",
    )
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "skipped", "native_calls")}))


if __name__ == "__main__":
    main()
