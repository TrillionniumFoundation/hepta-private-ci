#!/usr/bin/env python3
"""Compare the Memory-specific HIA claim planner with unchanged frozen Rust statements."""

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

import memory_claim_transition_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
INPUT_BYTES, OUTPUT_BYTES = 112, 160
GUARD = bytes(range(1, 34))
require, digest = oracle.require, oracle.digest
FIELDS = (
    "version", "action", "present", "state", "previous_attempt", "previous_generation",
    "previous_expiry", "previous_eligible", "request_attempt", "request_generation",
    "same_fence", "same_digest", "now", "duration",
)
BASE = (1, 0, 1, 0, 1, 7, 1000, 1200, 1, 7, 1, 1, 900, 200)


def request(**changes):
    values = dict(zip(FIELDS, BASE))
    require(set(changes) <= set(values), "unknown corpus input field")
    values.update(changes)
    return struct.pack("<14Q", *(values[name] for name in FIELDS))


def canonical(raw):
    if len(raw) != INPUT_BYTES:
        return False
    words = struct.unpack("<14Q", raw)
    return (words[0] == 1 and words[1] <= 5 and words[2] <= 1 and words[3] <= 3
            and words[4] <= 0xFFFFFFFF and words[8] <= 0xFFFFFFFF
            and words[10] <= 1 and words[11] <= 1)


def cases():
    def case(label, raw, capacity=OUTPUT_BYTES, workspace=b""):
        return label, raw, capacity, workspace

    # The 14 original errors, append, and both idempotent replay paths all execute.
    directed = [
        request(present=0),
        request(),
        request(action=3, state=3, same_digest=0),
        request(same_fence=0),
        request(now=1000),
        request(now=1100, request_generation=8),
        request(state=2),
        request(state=3),
        request(previous_attempt=64, now=1200, request_generation=8),
        request(present=0, now=MAX, duration=1),
        request(present=0, now=MAX - 1, duration=1),
        request(action=1, present=0),
        request(action=1, same_digest=0),
        request(action=1, now=1000),
        request(action=1, duration=100),
        request(action=2, state=3),
        request(action=2, now=1000),
        request(action=1),
        request(action=2),
        request(action=3, state=2, now=MAX),
    ]
    for raw in directed:
        yield case("all-original-outcomes", raw)

    # Error order, identity reuse, expiry and retry comparisons, including equal boundaries.
    generations = ((0, 0), (7, 6), (7, 7), (7, 8), (MAX, MAX))
    for action, present, state, (previous, owner), fence, sha, now in itertools.product(
            range(6), (0, 1), range(4), generations, (0, 1), (0, 1), (0, 999, 1000, 1199, 1200)):
        yield case("complete-state-fence-error-priority", request(
            action=action, present=present, state=state, previous_generation=previous,
            request_generation=owner, same_fence=fence, same_digest=sha, now=now))

    attempts = (*range(66), 0xFFFFFFFE, 0xFFFFFFFF)
    for attempt, action, state, offset in itertools.product(attempts, range(4), range(4), (-1, 0, 1)):
        claim_action = action == 0
        yield case("attempt-cap-backoff-and-receipt-match", request(
            action=action, state=state, previous_attempt=attempt,
            request_attempt=max(0, min(0xFFFFFFFF, attempt + offset)),
            request_generation=8 if claim_action else 7,
            now=1200 if claim_action else 900))

    # Raw planner tests deliberately include values rejected by admission. The oracle is
    # the original post-admission region, and the complete owner gate covers that boundary.
    edges = (0, 1, 49, 50, 51, 4999, 5000, 5001, 60000, 1 << 32,
             (1 << 63) - 1, 1 << 63, MAX - 60000, MAX - 5001, MAX - 5000,
             MAX - 50, MAX - 1, MAX)
    for now, duration in itertools.product(edges, edges):
        yield case("initial-deadline-full-width", request(present=0, now=now, duration=duration))
    for attempt, now, duration in itertools.product((0, 1, 2, 7, 8, 10, 11, 64, 65, 0xFFFFFFFF),
                                                   edges, edges):
        expiry = min(MAX, now + 1)
        yield case("renew-deadline-full-width", request(
            action=1, previous_attempt=attempt, request_attempt=attempt,
            previous_expiry=expiry, now=now, duration=duration))
    for action, state, expiry, eligible, now in itertools.product(
            (2, 3, 4, 5), range(4), (0, 1, MAX), (0, MAX), edges):
        yield case("transition-preserves-complete-stored-deadlines", request(
            action=action, state=state, previous_expiry=expiry,
            previous_eligible=eligible, now=now, duration=MAX))

    good = request(present=0)
    for extent in range(INPUT_BYTES + 34):
        yield case("exact-source-extent", (good + b"x" * 34)[:extent])
    for index, value in itertools.product(range(14), (0, 1, 2, 3, 4, 5, 6, 1 << 32, MAX)):
        mutated = bytearray(good)
        struct.pack_into("<Q", mutated, index * 8, value)
        yield case("header-canonical-or-refusal", bytes(mutated))
    for raw, capacity in itertools.product(directed, range(OUTPUT_BYTES)):
        yield case("short-output-before-domain-decision", raw, capacity)
    for raw, capacity, workspace in itertools.product(
            directed, (OUTPUT_BYTES, OUTPUT_BYTES + 1, 512), (b"", b"\xa5", bytes(range(256)))):
        yield case("output-canary-source-and-workspace-unchanged", raw, capacity, workspace)
    for index in (0, 1, 2, 3, 4, 8, 10, 11):
        invalid = bytearray(good)
        struct.pack_into("<Q", invalid, index * 8, MAX)
        for capacity in (0, OUTPUT_BYTES - 1, OUTPUT_BYTES):
            yield case("invalid-source-before-capacity", bytes(invalid), capacity)

    rng = random.Random(0x4D454D434C41494D)
    for index in range(2048):
        attempt = rng.getrandbits(32)
        generation = rng.getrandbits(64)
        raw = request(
            action=index % 6, present=rng.randrange(2), state=rng.randrange(4),
            previous_attempt=attempt, request_attempt=attempt if index % 2 else rng.getrandbits(32),
            previous_generation=generation,
            request_generation=generation if index % 3 else rng.getrandbits(64),
            previous_expiry=rng.getrandbits(64), previous_eligible=rng.getrandbits(64),
            same_fence=rng.randrange(2), same_digest=rng.randrange(2),
            now=rng.getrandbits(64), duration=rng.getrandbits(64))
        yield case("deterministic-full-width-corpus", raw, workspace=b"\x5a" * (index % 17))


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_memory_claim_transition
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


def exercise(library, work, report):
    binary = oracle.build_original(work, report)
    corpus = list(cases())
    requests = [raw for _, raw, capacity, _ in corpus if canonical(raw) and capacity >= OUTPUT_BYTES]
    expected = oracle.evaluate(binary, requests, work, report)
    observations = [struct.unpack("<20Q", value) for value in expected.values()]
    require({value[2] for value in observations if value[1] == 2} == set(range(1, 15)),
            "all 14 original domain errors must execute")
    require({value[1] for value in observations} == {0, 1, 2},
            "append, replay and error outcomes must all execute")
    probe = NativeProbe(library)
    parallel = [case for case in corpus if case[0] == "deterministic-full-width-corpus"][:1024]
    try:
        for case in corpus:
            probe.call(case, expected)
        with ThreadPoolExecutor(max_workers=32) as pool:
            list(pool.map(lambda case: probe.call(("parallel-32", *case[1:]), expected), parallel))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] == len(corpus) + len(parallel),
            "incomplete native Memory claim observations")
    oracle.recheck_original(report)


def verify(args, report):
    source = ROOT / "hia/memory_claim_transition.hepta"
    bindings = {}
    if args.development_library:
        library = args.development_library.resolve(strict=True)
        report["production_admission"] = False
        report["build_profile"] = "development-isolated"
    else:
        from test_network_host_abi import native_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        library = directory / "libcodex_hia_memory_claim_transition.so"
        require(str(library) in report["inputs"], "Memory claim library not admitted")
        bindings.update(report["inputs"])
        report["production_admission"] = True
    original, manifest, fixture_inputs = oracle.frozen_source()
    bindings.update(fixture_inputs)
    paths = [source, library, Path(__file__).resolve(), Path(oracle.__file__).resolve()]
    if not args.development_library:
        paths.extend(ROOT / name for name in (
            "codex-rs/Cargo.lock",
            "codex-rs/hepta-memory/src/operation_claims.rs",
            "codex-rs/hepta-memory/src/operation_claim_transition_native.rs",
            "codex-rs/hepta-memory/src/operation_claim_transition_tests.rs",
            "codex-rs/hepta-memory/src/operation_claim_transition_native_tests.rs",
            "codex-rs/utils/hia-native/src/memory_claim_transition.rs",
        ))
    bindings.update({str(path): oracle.file_digest(path) for path in paths})
    contract_path = ROOT / "hia/memory_claim_transition.buffer_contract.json"
    if contract_path.exists():
        contract = json.loads(contract_path.read_bytes())
        require(contract["schema"] == "codex.hia.memory-claim-transition-buffer-contract.v1"
                and contract["selected_original_blocks"] == oracle.selected_blocks(original)[1]
                and contract["source_sha256"] == bindings[str(source)]
                and contract["source_bytes"] == source.stat().st_size
                and contract["source_authority"] == manifest,
                "Memory claim contract/source differs")
        bindings[str(contract_path)] = oracle.file_digest(contract_path)
    else:
        require(args.development_library, "current-locked Memory claim contract missing")
    report["inputs"] = bindings
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items()),
            "Memory claim input changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, work, report)
    require(all(oracle.file_digest(path) == sha for path, sha in bindings.items()),
            "Memory claim input changed during invocation")
    if not args.development_library:
        from test_network_host_abi import recheck_inputs
        require(recheck_inputs(report), "native build inputs changed during Memory claim qualification")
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
        schema="codex.hia.memory-claim-transition-abi.v1",
        passed=False, skipped=0, native_calls=0, native_abi_passed=False,
        whole_memory_store_migrated=False, complete_owner_qualified=False,
        scope="Six post-read action choices and all 14 domain outcomes against unchanged frozen "
              "Rust statements; complete u64 deadlines, u32 attempts, state/fence/digest priorities, "
              "idempotent reuse, exact frames, capacity, borrowed-buffer canaries and 32 parallel "
              "callers. Authority checks, transactions, SQL writes and recovery require the real "
              "Memory owner gate.",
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
