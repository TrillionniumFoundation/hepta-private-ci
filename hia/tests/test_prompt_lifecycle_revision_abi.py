#!/usr/bin/env python3
"""Admit the prompt pure decision kernel against exact frozen original Rust."""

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
import traceback

import prompt_lifecycle_revision_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
INPUT_BYTES, OUTPUT_BYTES = 56, 72
GUARD = bytes(range(32))
require = oracle.require


def request(action=0, present=1, state=1, revision=7, reason=1, cutoff=0):
    return struct.pack("<7Q", 1, action, present, state, revision, reason, cutoff)


def canonical(raw):
    if len(raw) != INPUT_BYTES:
        return False
    version, action, present, state, revision, reason, cutoff = struct.unpack("<7Q", raw)
    return (version == 1 and action <= 2 and present <= 1 and state <= 3
            and revision != 0 and reason <= 1 and (present != 0 or state == 0)
            and (action != 0 or cutoff == 0)
            and (action != 2 or (present, state, reason, cutoff) == (0, 0, 0, 0)))


def cases():
    states = ((0, 0), (1, 0), (1, 1), (1, 2), (1, 3))
    edges = (1, 2, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, MAX - 1, MAX)
    directed = []
    for action, (present, state), revision, reason in itertools.product(
            (0, 1), states, edges, (0, 1)):
        for cutoff in ((0,) if action == 0 else (0, 1, MAX)):
            raw = request(action, present, state, revision, reason, cutoff)
            directed.append(raw)
            yield "original-precedence-and-full-width-revision", raw, OUTPUT_BYTES, b""
    for revision in edges:
        raw = request(2, 0, 0, revision, 0, 0)
        directed.append(raw)
        yield "active-shared-revision", raw, OUTPUT_BYTES, b""

    good = request()
    for extent in range(INPUT_BYTES + 33):
        yield "exact-source-extent", (good + b"x" * 33)[:extent], OUTPUT_BYTES, b""
    for index, value in itertools.product(range(7), (0, 1, 2, 3, 4, 1 << 32, MAX)):
        changed = bytearray(good)
        struct.pack_into("<Q", changed, index * 8, value)
        yield "canonical-header-or-refusal", bytes(changed), OUTPUT_BYTES, b""
    outcomes = [request(), request(reason=0), request(present=0, state=0),
                request(state=0), request(revision=MAX), request(1, 1, 1, 7, 1, 0),
                request(1, 1, 2, 7, 1, MAX), request(2, 0, 0, MAX, 0, 0)]
    for raw, capacity in itertools.product(outcomes, range(OUTPUT_BYTES)):
        yield "short-output-before-domain-decision", raw, capacity, b""
    for raw, capacity, workspace in itertools.product(
            outcomes, (OUTPUT_BYTES, OUTPUT_BYTES + 1, 512),
            (b"", b"\xa5", bytes(range(256)))):
        yield "output-tail-source-workspace-canaries", raw, capacity, workspace
    for index in (0, 1, 2, 3, 5):
        changed = bytearray(good)
        struct.pack_into("<Q", changed, index * 8, MAX)
        for capacity in (0, OUTPUT_BYTES - 1, OUTPUT_BYTES):
            yield "invalid-before-capacity", bytes(changed), capacity, b""
    for extent in (1048576, 1048577):
        yield "unchanged-buffer-ceiling", good + b"x" * (extent - len(good)), OUTPUT_BYTES, b""
    rng = random.Random(0x50524F4D5054)
    for index in range(1024):
        action = index % 3
        if action == 2:
            raw = request(2, 0, 0, max(1, rng.getrandbits(64)), 0, 0)
        else:
            present, state = rng.choice(states)
            raw = request(action, present, state, max(1, rng.getrandbits(64)),
                          rng.randrange(2), 0 if action == 0 else rng.getrandbits(64))
        yield "deterministic-full-width-corpus", raw, OUTPUT_BYTES + index % 7, b"\x5a" * (index % 17)


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_prompt_lifecycle_revision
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


def exercise(library, work, report, rustc):
    binary = oracle.build_original(work, report, rustc)
    corpus = list(cases())
    requests = [raw for _, raw, capacity, _ in corpus if canonical(raw) and capacity >= OUTPUT_BYTES]
    expected = oracle.evaluate(binary, requests, work, report)
    require({struct.unpack_from("<Q", value)[0] for value in expected.values()} == set(range(5)),
            "every original success/error outcome must execute")
    probe = NativeProbe(library)
    parallel = [case for case in corpus if case[0] == "deterministic-full-width-corpus"][:256]
    try:
        for case in corpus:
            probe.call(case, expected)
        with ThreadPoolExecutor(max_workers=32) as pool:
            list(pool.map(lambda case: probe.call(("parallel-32", *case[1:]), expected), parallel))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] == len(corpus) + len(parallel), "incomplete native observations")
    report["corpus_cases"] = len(corpus)
    report["parallel_cases"] = len(parallel)
    oracle.recheck_original(report)


def verify(args, report):
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  "current-locked", report)
    library = directory / "libcodex_hia_prompt_lifecycle_revision.so"
    require(str(library) in report["inputs"], "prompt library not admitted")
    sources, manifest, frozen_inputs = oracle.frozen_source()
    bindings = dict(report["inputs"])
    bindings.update(frozen_inputs)
    paths = [
        "hia/prompt_lifecycle_revision.hepta",
        "hia/prompt_lifecycle_revision.buffer_contract.json",
        "hia/tests/prompt_lifecycle_revision_oracle.py",
        "hia/tests/test_prompt_lifecycle_revision_abi.py",
        "codex-rs/Cargo.lock",
        "codex-rs/hepta-prompt-registry/src/lib.rs",
        "codex-rs/hepta-prompt-registry/src/durable.rs",
        "codex-rs/hepta-prompt-registry/src/prompt_lifecycle_revision_native.rs",
        "codex-rs/hepta-prompt-registry/src/prompt_lifecycle_revision_tests.rs",
        "codex-rs/hepta-prompt-registry/src/prompt_lifecycle_revision_native_tests.rs",
        "codex-rs/hepta-prompt-registry/src/prompt_lifecycle_revision_durable_tests.rs",
        "codex-rs/utils/hia-native/src/prompt_lifecycle_revision.rs",
    ]
    bindings.update({str(ROOT / name): oracle.file_digest(ROOT / name) for name in paths})
    contract = json.loads((ROOT / paths[1]).read_bytes())
    require(contract["schema"] == "codex.hia.prompt-lifecycle-revision-buffer-contract.v1"
            and contract["source_sha256"] == bindings[str(ROOT / paths[0])]
            and contract["source_bytes"] == (ROOT / paths[0]).stat().st_size
            and contract["request_bytes"] == INPUT_BYTES and contract["output_bytes"] == OUTPUT_BYTES
            and contract["maximum_buffer_bytes"] == 1048576
            and contract["source_authority"] == manifest
            and contract["selected_original_blocks"] == oracle.selected_blocks(sources)[1],
            "prompt contract/original source differs")
    report["inputs"] = bindings
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items()),
            "inputs changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, work, report, args.rustc)
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items())
            and recheck_inputs(report), "inputs changed during qualification")
    report.update(production_admission=True, build_profile="current-locked",
                  source_and_native_inputs_unchanged=True, native_abi_passed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.prompt-lifecycle-revision-abi.v1",
                  status="running", failed=0, skipped=0, whole_product_qualified=False)
    try:
        verify(args, report)
        report["status"] = "passed"
    except BaseException as error:
        report.update(status="failed", failed=1, error=repr(error),
                      traceback=traceback.format_exc())
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: report[key] for key in
                      ("status", "corpus_cases", "parallel_cases", "native_calls", "failed", "skipped")}))


if __name__ == "__main__":
    main()
