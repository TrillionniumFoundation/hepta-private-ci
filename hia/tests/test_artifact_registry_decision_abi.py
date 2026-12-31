#!/usr/bin/env python3
"""Compare the bounded artifact decision ABI with frozen original Rust."""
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

import artifact_registry_decision_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
HEADER, ROW, PREFIX, MISSING, LIMIT = 256, 72, 16, 4097, 4096
MAX_SOURCE, MAX_OUTPUT = 295168, 327952
GUARD = bytes(range(32))
require = oracle.require

def u64(raw, offset):
    return struct.unpack_from("<Q", raw, offset)[0]

def digest(value):
    return bytes(31) + bytes([value])

def row(state=0, pred=0, generation=1, kind=1, objective=None, producer=1):
    return (struct.pack("<4Q", state, pred, generation, kind)
            + (digest(2) if objective is None else objective) + struct.pack("<Q", producer))

def request(action=0, rows=(), target=MISSING, pred=0, generation=1, kind=1,
            size=1024, evaluator=1, next_state=1, digests=None, objective=None, reason=None):
    raw = bytearray(HEADER)
    struct.pack_into("<4Q", raw, 0, 1, action, len(rows), 0 if action == 3 else target)
    if action == 0:
        struct.pack_into("<4Q", raw, 32, pred, generation, kind, size)
        for index, value in enumerate(digests or [digest(i) for i in range(1, 5)]):
            raw[80 + index * 32:112 + index * 32] = value
    elif action == 1:
        struct.pack_into("<2Q", raw, 64, evaluator, next_state)
        raw[208:240] = digest(5) if reason is None else reason
    elif action == 3:
        struct.pack_into("<Q", raw, 48, kind)
        raw[112:144] = digest(2) if objective is None else objective
    return bytes(raw) + b"".join(rows)

def canonical(raw):
    if len(raw) < HEADER:
        return False
    version, action, count, target = struct.unpack_from("<4Q", raw)
    if version != 1 or action > 3 or count > LIMIT or len(raw) != HEADER + count * ROW or any(raw[240:256]):
        return False
    index = lambda value: value <= count or value == MISSING
    if action != 3 and (target == 0 or not index(target)):
        return False
    if action == 0:
        if not (index(u64(raw, 32)) and u64(raw, 40) != 0 and u64(raw, 48) <= 9
                and not any(raw[64:80]) and not any(raw[208:240])):
            return False
    elif action == 1:
        if not (not any(raw[32:64]) and 1 <= u64(raw, 64) <= count + 1
                and 0 <= u64(raw, 72) <= 2 and not any(raw[80:208])):
            return False
    elif action == 2:
        if any(raw[32:240]):
            return False
    else:
        if not (target == 0 and not any(raw[32:48]) and u64(raw, 48) <= 9
                and not any(raw[56:112]) and not any(raw[144:240])):
            return False
    for at in range(HEADER, len(raw), ROW):
        state, pred, generation, kind = struct.unpack_from("<4Q", raw, at)
        if not (state <= 2 and index(pred) and generation != 0 and kind <= 9
                and 1 <= u64(raw, at + 64) <= count + 1):
            return False
    return True

def capacity(raw):
    return PREFIX + len(raw) + (u64(raw, 16) * 8 if u64(raw, 8) == 3 else 0)

def change(raw, offset, value):
    raw = bytearray(raw)
    struct.pack_into("<Q", raw, offset, value)
    return bytes(raw)

def cases():
    directed = []
    def valid(label, raw, tail=0, workspace=b""):
        require(canonical(raw), "invalid authored corpus: " + label)
        directed.append(raw)
        return label, raw, capacity(raw) + tail, workspace
    for mask in range(16):
        values = [digest(index + 1) if mask & (1 << index) else bytes(32) for index in range(4)]
        yield valid("four-digest-priority", request(rows=[row()], target=1, size=0, pred=MISSING, digests=values))
    for slot, offset in itertools.product(range(4), range(32)):
        values = [digest(i) for i in range(1, 5)]
        nonzero = bytearray(32); nonzero[offset] = 0x80
        values[slot] = bytes(nonzero)
        yield valid("all-manifest-digest-bytes", request(digests=values))
    for size, target, pred in itertools.product((0, 1, 67108863, 67108864, 67108865, MAX), (1, MISSING), (0, 1, MISSING)):
        yield valid("size-identity-predecessor-priority", request(rows=[row()], target=target, pred=pred, size=size, generation=2))
    edges = (1, 2, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, MAX - 1, MAX)
    for old, new in itertools.product(edges, edges):
        yield valid("full-width-generation-comparison", request(rows=[row(generation=old)], pred=1, generation=new))
    for state, pred, generation, objective, kind in itertools.product((0, 1, 2), (0, 1, MISSING), (1, 2), (digest(2), digest(3)), (1, 2)):
        values = [digest(1), objective, digest(3), digest(4)]
        yield valid("predecessor-availability-and-error-order", request(rows=[row(state=state, pred=pred)], pred=1, generation=generation, kind=kind, digests=values))
    for state, target, evaluator, next_state, reason in itertools.product((0, 1, 2), (1, MISSING), (1, 2), (1, 2), (bytes(32), digest(5))):
        yield valid("state-change-priority", request(1, [row(state=state)], target=target, evaluator=evaluator, next_state=next_state, reason=reason))
    # The original validator accepts every ArtifactState, including Candidate.
    # This is validation only; no new public registry mutation is introduced.
    for state, target, evaluator, reason in itertools.product((0, 1, 2), (1, MISSING), (1, 2), (bytes(32), digest(5))):
        yield valid("candidate-state-change-priority", request(1, [row(state=state)], target=target, evaluator=evaluator, next_state=0, reason=reason))
    for old_kind, new_kind in itertools.product(range(10), range(10)):
        yield valid("all-kind-tags-batch-filter", request(3, [row(kind=old_kind)], kind=new_kind))
    for offset in range(32):
        other = bytearray(digest(2)); other[offset] ^= 0x80
        rows = [row(), row(objective=bytes(other)), row()]
        yield valid("batch-full-objective-and-order", request(3, rows), tail=23, workspace=bytes(range(64)))
    for rows in ([row()], [row(pred=1)], [row(pred=MISSING)], [row(pred=2), row()], [row(pred=2), row(pred=1)], [row(), row(state=1), row(pred=2)], []):
        for index in [*range(1, len(rows) + 1), MISSING]:
            yield valid("lineage-cycle-dangling-and-ancestors", request(2, rows, target=index))
        yield valid("batch-lineage", request(3, rows))
    rng = random.Random(0x4152544946414354)
    for ordinal in range(160):
        count = rng.randrange(33)
        objectives = [bytes(32), digest(2), digest(3), rng.randbytes(32)]
        rows = [row(state=rng.randrange(3), pred=rng.choice([*range(count + 1), MISSING]),
                    generation=rng.choice(edges), kind=rng.randrange(10),
                    objective=rng.choice(objectives), producer=rng.randrange(1, count + 2))
                for _ in range(count)]
        for action in range(4):
            target = rng.choice([*range(1, count + 1), MISSING])
            raw = request(action, rows, target=target,
                          pred=rng.choice([*range(count + 1), MISSING]),
                          generation=rng.choice(edges), kind=rng.randrange(10),
                          size=rng.choice((0, 1, 67108864, MAX)), evaluator=rng.randrange(1, count + 2),
                          next_state=rng.choice((1, 2)), objective=rng.choice(objectives),
                          reason=rng.choice((bytes(32), digest(5))))
            yield valid("deterministic-functional-graphs", raw, tail=ordinal % 5, workspace=b"\x5a" * (ordinal % 17))
    chain = [row(pred=index, generation=index + 1) for index in range(LIMIT)]
    yield valid("maximum-table-terminal-lineage", request(2, chain, target=LIMIT))
    yield valid("maximum-table-ordered-batch", request(3, chain), workspace=bytes(range(256)))
    yield valid("maximum-table-register-decision-only", request(0, chain, pred=LIMIT, generation=LIMIT + 1))
    cycle = [row(pred=(index + 1) % LIMIT + 1) for index in range(LIMIT)]
    yield valid("maximum-cycle-termination", request(2, cycle, target=1))
    yield valid("maximum-cycle-batch-termination", request(3, cycle))
    examples = [request(), request(size=0), request(rows=[row()], target=1),
                request(1, [row(state=2)], target=1, evaluator=2), request(3, [row(), row(kind=2), row()])]
    for raw in examples:
        for bound in sorted({0, 1, 7, 8, 15, 16, 255, PREFIX + len(raw) - 1, capacity(raw) - 1}):
            yield "short-output-before-domain", raw, bound, b""
        for extra, workspace in itertools.product((0, 1, 31), (b"", b"\xa5", bytes(range(256)))):
            yield valid("all-buffer-canaries", raw, tail=extra, workspace=workspace)
    good = request(rows=[row()])
    for extent in (0, 1, 7, 8, 23, 24, 63, 79, 80, 111, 127, 207, 239, 255, 256, 257, len(good) - 1, len(good) + 1, 1048576, 1048577):
        yield "exact-source-extent-and-ceiling", (good + b"\x42" * max(0, extent - len(good)))[:extent], 1024, b""
    for action in range(4):
        raw = request(action, [row()], target=1)
        for offset, value in itertools.product(range(0, 80, 8), (0, 1, 2, 3, 10, 4096, MISSING, MAX)):
            yield "header-canonical-or-original", change(raw, offset, value), 1024, b""
        for offset in (80, 111, 112, 143, 144, 175, 176, 207, 208, 239, 240, 255):
            changed = bytearray(raw); changed[offset] ^= 0x80
            yield "unused-and-digest-header-bytes", bytes(changed), 1024, b""
    for offset, value in itertools.product((256, 264, 272, 280, 320), (0, 1, 2, 3, 10, MISSING, MAX)):
        yield "table-canonical-or-original", change(good, offset, value), 1024, b""
    for offset in (0, 8, 16, 24, 32, 40, 48, 240):
        raw = change(good, offset, MAX)
        for bound in (0, 1, 1024):
            yield "invalid-before-capacity", raw, bound, b""
    yield "original-table-limit-not-raised", request(3, chain + [row()]), MAX_OUTPUT + 80, b""
    yield "workspace-exact-ceiling", good, 1024, b"\x5a" * 1048576
    yield "output-exact-ceiling", good, 1048576, b""
    yield "workspace-ceiling", good, 1024, b"\x5a" * 1048577
    yield "output-ceiling", good, 1048577, b""

class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_artifact_registry_decision
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, bound, workspace = case
        if max(len(raw), bound, len(workspace)) > 1048576 or not canonical(raw):
            wanted, payload = INVALID, b""
        elif bound < capacity(raw):
            wanted, payload = SHORT, b""
        else:
            payload = expected[raw]
            wanted = len(payload)
        buffers = [bytearray(GUARD + body + GUARD) for body in (raw, b"\xa5" * bound, workspace)]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], bound, pointers[2], len(workspace))
        wanted_output = bytearray(before[1])
        wanted_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label] += 1
            self.counts["accepted" if returned not in (INVALID, SHORT) else "refused"] += 1
        require(returned == wanted and buffers[0] == before[0]
                and buffers[1] == wanted_output and buffers[2] == before[2],
                json.dumps(dict(label=label, source_sha256=oracle.digest(raw), source_bytes=len(raw),
                                capacity=bound, wanted=wanted, returned=returned,
                                expected_sha256=oracle.digest(wanted_output),
                                output_sha256=oracle.digest(buffers[1]),
                                expected_prefix=bytes(wanted_output[:64]).hex(),
                                output_prefix=bytes(buffers[1][:64]).hex(),
                                source_unchanged=buffers[0] == before[0],
                                workspace_unchanged=buffers[2] == before[2])))

def exercise(library, work, report, rustc):
    binary = oracle.build_original(work, report, rustc)
    corpus = list(cases())
    requests = [raw for _, raw, bound, workspace in corpus
                if canonical(raw) and bound >= capacity(raw)
                and max(len(raw), bound, len(workspace)) <= 1048576]
    expected = oracle.evaluate(binary, requests, work, report)
    require({u64(value, 0) for value in expected.values()} == set(range(18)),
            "every original success/error outcome must execute")
    probe = NativeProbe(library)
    parallel = [case for case in corpus if case[0] == "deterministic-functional-graphs"][:256]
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
    report["largest_valid_source_bytes"] = max(map(len, requests))
    report["largest_valid_output_bytes"] = max(map(len, expected.values()))
    require(report["largest_valid_source_bytes"] == MAX_SOURCE
            and report["largest_valid_output_bytes"] == MAX_OUTPUT,
            "bounded maximum was not actually observed")
    oracle.recheck_original(report)

def verify(args, report):
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", "current-locked", report)
    library = directory / "libcodex_hia_artifact_registry_decision.so"
    require(str(library) in report["inputs"], "artifact library not admitted")
    sources, manifest, frozen_inputs = oracle.frozen_source()
    bindings = dict(report["inputs"])
    bindings.update(frozen_inputs)
    paths = [
        "hia/artifact_registry_decision.hepta",
        "hia/artifact_registry_decision.buffer_contract.json",
        "hia/tests/artifact_registry_decision_oracle.py",
        "hia/tests/test_artifact_registry_decision_abi.py",
        "codex-rs/Cargo.lock",
        "codex-rs/hepta-learning-artifacts/Cargo.toml",
        "codex-rs/hepta-learning-artifacts/src/registry.rs",
        "codex-rs/hepta-learning-artifacts/src/artifact_registry_native.rs",
        "codex-rs/hepta-learning-artifacts/src/artifact_registry_decision_tests.rs",
        "codex-rs/hepta-learning-artifacts/src/artifact_registry_native_tests.rs",
        "codex-rs/hepta-learning-artifacts/src/owner_host.rs",
        "codex-rs/hepta-learning-artifacts/src/storage.rs",
        "codex-rs/utils/hia-native/src/artifact_registry_decision.rs",
    ]
    bindings.update({str(ROOT / name): oracle.file_digest(ROOT / name) for name in paths})
    contract = json.loads((ROOT / paths[1]).read_bytes())
    require(contract["schema"] == "codex.hia.artifact-registry-decision-buffer-contract.v1"
            and contract["source_sha256"] == bindings[str(ROOT / paths[0])]
            and contract["source_bytes"] == (ROOT / paths[0]).stat().st_size
            and contract["maximum_rows"] == LIMIT
            and contract["maximum_request_bytes"] == MAX_SOURCE
            and contract["maximum_output_bytes"] == MAX_OUTPUT
            and contract["maximum_buffer_bytes"] == 1048576
            and contract["workspace_bytes"] == 0
            and contract["source_authority"] == manifest
            and contract["selected_original_blocks"] == oracle.selected_blocks(sources)[1],
            "artifact contract or original source differs")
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
    report = dict(schema="codex.hia.artifact-registry-decision-abi.v1", status="running",
                  failed=0, skipped=0, whole_product_qualified=False)
    try:
        verify(args, report)
        report["status"] = "passed"
    except BaseException as error:
        report.update(status="failed", failed=1, error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: report[key] for key in
                      ("status", "corpus_cases", "parallel_cases", "native_calls", "failed", "skipped")}))

if __name__ == "__main__":
    main()
