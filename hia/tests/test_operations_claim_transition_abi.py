#!/usr/bin/env python3
"""Qualify the actual claim HIA entry against the unchanged original expressions."""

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

import operations_claim_transition_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
require, digest = oracle.require, oracle.digest


def request(step, fields):
    return struct.pack("<8Q", 1, step, *(word & MAX for word in fields), 0)


def eligibility(state, text, next_eligible, now):
    return request(1, [state, next_eligible, now, len(text), int.from_bytes(text[:6], "little")])


def canonical(raw):
    if len(raw) != 64:
        return False
    schema, step, a, b, c, d, e, reserved = struct.unpack("<8Q", raw)
    if schema != 1 or reserved:
        return False
    if step == 1:
        return a <= 6 and e < (1 << 48) and (d >= 6 or e >> (d * 8) == 0)
    if step == 2:
        return a != 0 and d == e == 0
    if step == 3:
        return a <= 0xFFFFFFFF and b == c == d == e == 0
    if step == 4:
        return b == c == d == e == 0
    if step == 5:
        return c == d == e == 0
    return False


def cases():
    def case(label, raw, text=b"", capacity=80, workspace=b""):
        return label, raw, capacity, workspace, text

    signed_edges = (-(1 << 63), -(1 << 63) + 1, -60000, -1, 0, 1,
                    (1 << 63) - 60001, (1 << 63) - 2, (1 << 63) - 1)
    words = (0, 1, 2, 15, 16, 17, 0xFFFFFFFF, 1 << 32, (1 << 63) - 1, 1 << 63, MAX)
    texts = (b"", b"queue", b"queued", b"queuedx", b"queuedy", b"queued\0", b"Queued",
             b"leased", b"unknown", b"queued" * 1000, "éééé".encode(), "aééé".encode())
    for state, text, next_time, now in itertools.product(range(7), texts, signed_edges, signed_edges):
        yield case("signed-eligibility-exact-state-text", eligibility(state, text, next_time, now), text)
    for owner, ledger, outbox in itertools.product(words[1:], words, words):
        yield case("generation-max-full-width", request(2, [owner, ledger, outbox, 0, 0]))
    for attempts in (*range(18), *(1 << bit for bit in range(32)), 0xFFFFFFFF):
        yield case("attempt-limit-and-next", request(3, [attempts, 0, 0, 0, 0]))
    for value in (*words, *(1 << bit for bit in range(64)), MAX - 1):
        yield case("counter-does-not-eagerly-bind-i64", request(4, [value, 0, 0, 0, 0]))
    for now, lease in itertools.product(signed_edges, (*words, 60000, *(1 << bit for bit in range(64)))):
        yield case("deadline-signed-add-and-conversion", request(5, [now, lease, 0, 0, 0]))
    valid = request(4, [7, 0, 0, 0, 0])
    for size in range(81):
        yield case("source-extent", (valid + b"x" * 17)[:size])
    for index, value in itertools.product(range(8), (0, 1, 2, 3, 4, 5, 6, 7, 0x100000000, MAX)):
        raw = bytearray(valid)
        struct.pack_into("<Q", raw, index * 8, value)
        yield case("header-canonical-or-refusal", bytes(raw))
    for size in range(6):
        yield case("eligibility-prefix-padding-refusal", request(1, [0, 0, 0, size, 1 << (size * 8)]))
    yield case("eligibility-prefix-width-refusal", request(1, [0, 0, 0, 6, 1 << 48]))
    good = [(eligibility(0, b"queued", -1, 0), b"queued"),
            (request(2, [1, 2, 0, 0, 0]), b""), (request(3, [16, 0, 0, 0, 0]), b""),
            (request(4, [MAX, 0, 0, 0, 0]), b""), (request(5, [MAX, 1, 0, 0, 0]), b"")]
    for (raw, text), capacity in itertools.product(good, range(80)):
        yield case("short-output-before-domain-decision", raw, text, capacity)
    for (raw, text), capacity, workspace in itertools.product(
            good, (80, 81, 512), (b"", b"\xa5", bytes(range(256)))):
        yield case("guards", raw, text, capacity, workspace)
    rng = random.Random(0x434C41494D)
    for index in range(2048):
        step = index % 5 + 1
        text = b""
        if step == 1:
            text = rng.choice(texts)
            raw = eligibility(rng.randrange(7), text, rng.getrandbits(64), rng.getrandbits(64))
        elif step == 2:
            raw = request(step, [rng.randrange(1, MAX + 1), rng.getrandbits(64), rng.getrandbits(64), 0, 0])
        elif step == 3:
            raw = request(step, [rng.getrandbits(32), 0, 0, 0, 0])
        elif step == 4:
            raw = request(step, [rng.getrandbits(64), 0, 0, 0, 0])
        else:
            raw = request(step, [rng.getrandbits(64), rng.getrandbits(64), 0, 0, 0])
        yield case("random-typed", raw, text, workspace=b"\x5a" * (index % 17))
        malformed = bytearray(raw)
        malformed[0] = 0
        yield case("invalid-frame-precedes-capacity", bytes(malformed), text, rng.choice((0, 79, 80)))


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_operations_claim_transition
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, capacity, workspace, _ = case
        wanted = INVALID if not canonical(raw) else SHORT if capacity < 80 else 80
        payload = expected[raw] if wanted == 80 else b""
        buffers = [bytearray(GUARD + body + GUARD)
                   for body in (raw, b"\xa5" * capacity, workspace)]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity, pointers[2], len(workspace))
        wanted_output = bytearray(before[1])
        wanted_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label] += 1
            self.counts["accepted" if returned == 80 else "refused"] += 1
        require(returned == wanted and buffers[0] == before[0]
                and buffers[1] == wanted_output and buffers[2] == before[2], json.dumps(dict(
                    label=label, source=raw.hex(), capacity=capacity, wanted=wanted, returned=returned,
                    expected=bytes(wanted_output).hex(), output=bytes(buffers[1]).hex(),
                    source_unchanged=buffers[0] == before[0], workspace_unchanged=buffers[2] == before[2])))


def exercise(library, contract, work, report, original_workspace=None):
    sources, manifest, fixture_inputs = oracle.frozen_sources()
    require(manifest == contract["source_authority"], "original source authority differs")
    report["original_fixture_inputs"] = fixture_inputs
    binary = oracle.build_original(sources, contract, work, report, original_workspace)
    exercise_observations(library, binary, work, report)
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in fixture_inputs.items()),
            "original fixture changed during qualification")
    require(digest(binary.read_bytes()) == report["original_compilation"]["binary_sha256"]
            and all(digest(Path(path).read_bytes()) == sha for path, sha in
                    report["original_compilation"]["dependency_bindings"].items()),
            "original compiler inputs or binary changed during qualification")
    require(oracle.original_workspace_state(Path(report["original_workspace"]["root"]))
            == report["original_workspace"], "original workspace changed during qualification")


def exercise_observations(library, binary, work, report):
    corpus = list(cases())
    typed_requests = [(raw, text) for _, raw, capacity, _, text in corpus if canonical(raw) and capacity >= 80]
    expected = oracle.evaluate(binary, typed_requests, work, report)
    decisions = {(words[1], words[2]) for value in expected.values()
                 for words in [struct.unpack("<10Q", value)]}
    require(decisions == {(1, 0), (2, 0), (2, 1), (3, 0), (3, 2), (4, 0), (4, 3), (5, 0), (5, 3)},
            "all original transition outcomes must execute")
    probe = NativeProbe(library)
    try:
        for case in corpus:
            probe.call(case, expected)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda case: probe.call(("concurrent", *case[1:]), expected), corpus[:512]))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] == len(corpus) + 512, "incomplete native observations")


def verify(args, report):
    source = ROOT / "hia/operations_claim_transition.hepta"
    contract_path = ROOT / "hia/operations_claim_transition.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require((contract["schema"], contract["source_sha256"], contract["source_bytes"])
            == ("codex.hia.operations-claim-transition-buffer-contract.v1",
                digest(source.read_bytes()), source.stat().st_size), "contract/source differs")
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
    library = directory / "libcodex_hia_operations_claim_transition.so"
    require(str(library) in report["inputs"], "native claim transition library not admitted")
    _, _, fixtures = oracle.frozen_sources()
    report["inputs"].update(fixtures)
    for path in (Path(__file__).resolve(), Path(oracle.__file__).resolve(), source, contract_path,
                 ROOT / "codex-rs/Cargo.lock", ROOT / "codex-rs/hepta-operations/src/claim_transition.rs",
                 ROOT / "codex-rs/hepta-operations/src/claim_transition_native.rs",
                 ROOT / "codex-rs/utils/hia-native/src/claim_transition.rs"):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification inputs changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, contract, work, report, args.original_workspace)
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed during invocation")
    require(recheck_inputs(report), "native build input changed")
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--original-workspace", type=Path,
                        help="clean historical checkout; otherwise create it from declared local Git objects")
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "qualification output must be outside the checkout")
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.operations-claim-transition-abi.v1", passed=False, skipped=0,
                  native_calls=0, native_abi_passed=False, whole_operations_store_migrated=False,
                  scope="Five pure transaction-local claim decisions compared with unchanged original "
                        "Rust expressions, full-width boundaries, exact text-prefix projection, "
                        "signed clocks and ABI guards. SQL effects and persistence require consumer tests.")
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
