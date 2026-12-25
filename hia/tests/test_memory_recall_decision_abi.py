#!/usr/bin/env python3
"""Compare bounded read-only Memory recall machine code with the frozen Rust decision."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import itertools
import json
from pathlib import Path
import random
import struct
import threading

import memory_recall_decision_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
require = oracle.require


def request(rows=(), query=3, items=16, per_source=16, budget=999):
    header = struct.pack("<6Q", 1, len(rows), query, items, per_source, budget)
    return header + b"".join(struct.pack("<4Q", overlap, source, tokens, timestamp & MAX)
                             for overlap, source, tokens, timestamp in rows)


def canonical(raw):
    if len(raw) < 48:
        return False
    version, count, query, items, per_source, budget = struct.unpack_from("<6Q", raw)
    if (version != 1 or count > 512 or len(raw) != 48 + count * 32
            or not 1 <= query <= 16384 or not 1 <= items <= 16
            or not 1 <= per_source <= items or not 1 <= budget <= 999):
        return False
    return all(overlap <= query and source <= 2 and 1 <= tokens <= 999
               for overlap, source, tokens, _ in struct.iter_unpack("<4Q", raw[48:]))


def capacities(raw):
    count, = struct.unpack_from("<Q", raw, 8)
    return 112 + 16 * count, 64 + 16 * count


def corpus():
    times = (-(1 << 63), -1, 0, 1, (1 << 63) - 1)
    for query, items, budget in itertools.product((1, 3, 16384), (1, 16), (1, 999)):
        for per_source in sorted({1, items}):
            yield "empty-bounds", request(query=query, items=items, per_source=per_source,
                                          budget=budget)
    for query, timestamp, tokens in itertools.product((1, 2, 3, 61, 16384), times, (1, 999)):
        for overlap in sorted({0, 1, query // 2, query}):
            yield "single-score-time-bounds", request(
                [(overlap, 0, tokens, timestamp)], query=query)
    for query, left_time, right_time in itertools.product((1, 3, 16384), times, times):
        for overlaps in ((query, query), (0, query), (query, 0), (1, query)):
            yield "stable-score-recency-identity", request(
                [(overlaps[0], 0, 1, left_time), (overlaps[1], 1, 1, right_time)], query=query)
    explicit = [
        ([(3, 0, 1, 9), (3, 0, 999, 8), (2, 1, 1, 7)], 16, 1, 2),
        ([(3, 0, 999, 9), (2, 0, 1, 8), (1, 1, 1, 7)], 16, 1, 2),
        ([(3, 0, 1, 9), (3, 0, 1, 8), (3, 0, 1, 7)], 1, 1, 1),
        ([(3, 0, 999, 9), (3, 1, 999, 8), (3, 2, 999, 7)], 16, 16, 1),
        ([(3, 0, 500, 9), (3, 1, 500, 8), (2, 2, 499, 7)], 16, 16, 999),
        ([(0, 0, 999, -(1 << 63))] * 512, 16, 16, 1),
    ]
    for rows, items, per_source, budget in explicit:
        yield "source-before-token-and-stop", request(
            rows, items=items, per_source=per_source, budget=budget)
    limits = ((1, 1, 1), (16, 1, 999), (16, 16, 999), (16, 16, 1))
    for count, pattern, (items, per_source, budget) in itertools.product(
            (16, 17, 31, 32, 128, 511, 512), range(8), limits):
        rows = []
        for index in range(count):
            overlap = (0, 1, 3, index % 4, (count - index) % 4,
                       3, 3, int(index % 7 == 0))[pattern]
            source = 0 if pattern == 5 else index % 3
            tokens = 999 if pattern == 6 and index % 2 == 0 else 1 + index % 63
            rows.append((overlap, source, tokens, times[index % len(times)]))
        yield "candidate-limit-patterns", request(
            rows, items=items, per_source=per_source, budget=budget)
    rng = random.Random(0x5E11ECA11)
    for _ in range(1600):
        count = rng.choice((0, 1, 2, 3, 16, 17, 31, 32, 64, 128, 511, 512))
        query = rng.choice((1, 2, 3, 7, 97, 16384))
        items = rng.randint(1, 16)
        per_source = rng.randint(1, items)
        budget = rng.choice((1, 2, 17, 999, rng.randint(1, 999)))
        rows = [
            (rng.randint(0, query), rng.randrange(3),
             rng.choice((1, 999, rng.randint(1, 999))),
             rng.choice(times + (rng.randint(-(1 << 63), (1 << 63) - 1),)))
            for _ in range(count)
        ]
        yield "seeded-score-budget-mixtures", request(
            rows, query=query, items=items, per_source=per_source, budget=budget)


def cases(admitted):
    for label, raw in admitted:
        output, workspace = capacities(raw)
        for fill in (0, 0xA5, 0x5A, 0xFF):
            yield label, raw, output + (fill % 7), bytes([fill]) * (workspace + fill % 13)
    good = request([(1, 0, 1, -(1 << 63)), (3, 2, 999, (1 << 63) - 1)])
    output, workspace = capacities(good)
    for size in range(len(good) + 9):
        yield "exact-source-extent", (good + b"\x5a" * 8)[:size], output, b"\xa5" * workspace
    for index, value in itertools.product(
            range(6), (0, 1, 2, 16, 17, 512, 513, 999, 1000, 16384, 16385, MAX)):
        raw = bytearray(good)
        struct.pack_into("<Q", raw, index * 8, value)
        for capacity in (0, output - 1, output):
            yield "header-range-before-capacity", bytes(raw), capacity, b"\x5a" * workspace
    for row, field, value in itertools.product(range(2), range(3), (0, 1, 2, 3, 4, 999, 1000, MAX)):
        raw = bytearray(good)
        struct.pack_into("<Q", raw, 48 + row * 32 + field * 8, value)
        for capacity in (0, output):
            yield "row-range-before-capacity", bytes(raw), capacity, b"\xff" * workspace
    for count in (0, 1, 16, 512):
        raw = request([(1, index % 3, 1, index - 256) for index in range(count)])
        output, workspace = capacities(raw)
        short_output = range(output) if count <= 1 else (0, 1, 111, output - 1)
        short_workspace = range(workspace) if count <= 1 else (0, 1, 63, workspace - 1)
        for capacity in short_output:
            yield "all-short-output-boundaries", raw, capacity, b"\xa5" * workspace
        for size in short_workspace:
            yield "all-short-workspace-boundaries", raw, output, b"\x5a" * size
        yield "both-capacities-short", raw, output - 1, b"\xff" * (workspace - 1)


class NativeProbe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.workspace_by_source = {}
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, capacity, workspace = case
        valid = canonical(raw)
        required_output, required_workspace = capacities(raw) if valid else (0, 0)
        wanted = INVALID if not valid else SHORT if (
            capacity < required_output or len(workspace) < required_workspace
        ) else len(expected[raw])
        payload = expected[raw] if wanted not in (INVALID, SHORT) else b""
        bodies = (raw, b"\xa5" * capacity, workspace)
        buffers = [bytearray(GUARD + body + GUARD) for body in bodies]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity,
                                 pointers[2], len(workspace))
        wanted_output = bytearray(before[1])
        wanted_output[len(GUARD):len(GUARD) + len(payload)] = payload
        accepted = wanted not in (INVALID, SHORT)
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label] += 1
            self.counts["accepted" if accepted else "refused"] += 1
        context = dict(label=label, source=raw.hex(), capacity=capacity,
                       workspace_size=len(workspace), wanted=wanted, returned=returned)
        require(returned == wanted and buffers[0] == before[0]
                and buffers[1] == wanted_output,
                "recall ABI reply/source differs: " + json.dumps(context))
        if accepted:
            written_work = bytes(buffers[2][len(GUARD):len(GUARD) + required_workspace])
            require(buffers[2][:len(GUARD)] == GUARD
                    and buffers[2][len(GUARD) + required_workspace:]
                    == before[2][len(GUARD) + required_workspace:]
                    and written_work[:64] == payload[48:112],
                    "recall workspace counters, suffix or guards differ: " + json.dumps(context))
            with self.lock:
                previous = self.workspace_by_source.setdefault(raw, written_work)
                require(previous == written_work,
                        "recall workspace depends on caller contents: " + json.dumps(context))
        else:
            require(buffers[2] == before[2],
                    "refused recall changed workspace: " + json.dumps(context))


def exercise(library, symbol, work, report):
    binary = oracle.build_original(work, report)
    admitted = list(corpus())
    require(all(canonical(raw) for _, raw in admitted), "invalid raw recall corpus member")
    require({0, 1, 2, 16, 17, 31, 32, 128, 511, 512}.issubset(
        {struct.unpack_from("<Q", raw, 8)[0] for _, raw in admitted}),
        "incomplete recall candidate-boundary corpus")
    all_cases = list(cases(admitted))
    requests = [raw for _, raw, capacity, workspace in all_cases
                if canonical(raw) and capacity >= capacities(raw)[0]
                and len(workspace) >= capacities(raw)[1]]
    expected = oracle.evaluate(binary, requests, work, report)
    report["corpus"] = dict(admitted_frames=len(admitted), unique_original_frames=len(expected),
                            labels=dict(sorted(Counter(label for label, _ in admitted).items())),
                            seed=0x5E11ECA11)
    probe = NativeProbe(library, symbol)
    parallel = []
    for _, raw in admitted[:512]:
        output, workspace = capacities(raw)
        parallel.append(("parallel-32", raw, output + 3, b"\x69" * (workspace + 7)))
    try:
        for case in all_cases:
            probe.call(case, expected)
        with ThreadPoolExecutor(max_workers=32) as pool:
            list(pool.map(lambda case: probe.call(case, expected), parallel))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] == len(all_cases) + len(parallel),
            "incomplete native recall observations")
    oracle.recheck_original(report)


def verify(args, report):
    source = ROOT / "hia/memory_recall_decision.hepta"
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
        library = directory / "libcodex_hia_memory_recall_decision.so"
        symbol = "codex_hia_memory_recall_decision"
        require(str(library) in report["inputs"], "Memory recall library not admitted")
        bindings.update(report["inputs"])
        report["production_admission"] = True
    _, manifest, fixture_inputs = oracle.frozen_source()
    bindings.update(fixture_inputs)
    paths = [source, library, Path(__file__).resolve(), Path(oracle.__file__).resolve()]
    if not args.development_library:
        paths.extend(ROOT / name for name in (
            "codex-rs/Cargo.lock", "codex-rs/hepta-memory/Cargo.toml",
            "codex-rs/hepta-memory/src/recall.rs",
            "codex-rs/hepta-memory/src/recall_native.rs",
            "codex-rs/hepta-memory/src/recall_native_tests.rs",
            "codex-rs/hepta-memory/src/recall_native_consumer_tests.rs",
            "codex-rs/utils/hia-native/src/memory_recall_decision.rs",
            "codex-rs/ext/hepta-memory/src/extension.rs",
            "codex-rs/ext/hepta-memory/src/observation.rs",
        ))
    bindings.update({str(path): oracle.file_digest(path) for path in paths})
    contract_path = ROOT / "hia/memory_recall_decision.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.memory-recall-decision-buffer-contract.v1"
            and contract["source_sha256"] == bindings[str(source)]
            and contract["source_bytes"] == source.stat().st_size
            and contract["source_authority"] == manifest,
            "Memory recall contract/source differs")
    bindings[str(contract_path)] = oracle.file_digest(contract_path)
    report["inputs"] = bindings
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items()),
            "Memory recall inputs changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, symbol, work, report)
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items()),
            "Memory recall inputs changed during invocation")
    if not args.development_library:
        from test_network_host_abi import recheck_inputs
        require(recheck_inputs(report), "native build inputs changed during recall qualification")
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
        schema="codex.hia.memory-recall-decision-abi.v1",
        passed=False, skipped=0, native_calls=0, native_abi_passed=False,
        complete_memory_retrieval_qualified=False, complete_typed_consumer_qualified=False,
        modern_cognitive_retrieval_replaced=False, authoritative_writer_migrated=False,
        scope="Bounded read-only shadow recall score and selection against unchanged original Rust. "
              "Signed recency, String identity order, source and token quotas, exact frames, "
              "all refusal mutation boundaries, workspace initialization and 32 parallel callers. "
              "Full original observations, modern retrieval and state owners require separate gates.",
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
