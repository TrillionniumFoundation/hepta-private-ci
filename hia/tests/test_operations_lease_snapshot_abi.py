#!/usr/bin/env python3
"""Qualify the actual HIA lease predicate against its frozen Rust owner function."""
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

import operations_lease_snapshot_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
require, digest = oracle.require, oracle.digest


def intent(scope=b"scope", operation=b"operation", predecessor=None,
           destination=b"destination", payload=bytes(range(32))):
    def identifier(value):
        return struct.pack("<H", len(value)) + value
    return (identifier(scope) + identifier(operation) + bytes([predecessor is not None])
            + identifier(predecessor or b"") + identifier(destination) + payload)


def request(*, status_worker=b"worker", claim_worker=b"worker",
            status_intent=None, claim_intent=None, **changes):
    status_intent = intent() if status_intent is None else status_intent
    claim_intent = intent() if claim_intent is None else claim_intent
    worker = status_worker or b""
    words = [1, 1, 100, 99, 1, 7, 7, 1, 1, 1, 101, 101, 3, 3, 3,
             int(status_worker is not None), len(worker), len(claim_worker),
             len(status_intent), len(claim_intent)]
    for index, value in changes.items():
        words[int(index.removeprefix("w"))] = value & MAX
    return struct.pack("<20Q", *words) + worker + claim_worker + status_intent + claim_intent


def canonical_intent(raw):
    at = 0

    def identifier(minimum):
        nonlocal at
        if at + 2 > len(raw):
            return False
        size = struct.unpack_from("<H", raw, at)[0]
        at += 2
        if not minimum <= size <= 128 or at + size > len(raw):
            return False
        at += size
        return True

    if not identifier(1) or not identifier(1) or at >= len(raw):
        return False
    present = raw[at]
    at += 1
    previous = at
    if present not in (0, 1) or not identifier(present):
        return False
    if present == 0 and at != previous + 2:
        return False
    return identifier(1) and at + 32 == len(raw)


def canonical(raw):
    if not 160 <= len(raw) <= 1522:
        return False
    w = struct.unpack("<20Q", raw[:160])
    if (w[:2] != (1, 1) or w[4] > 4 or max(w[7:9]) > 0xFFFFFFFF
            or w[9] not in (0, 1) or w[9] == 0 and w[10] != 0
            or min(w[12:15]) == 0 or w[15] not in (0, 1)
            or not 0 <= w[16] <= 128 or (w[16] > 0) != bool(w[15])
            or not 1 <= w[17] <= 128 or not all(44 <= size <= 553 for size in w[18:20])
            or len(raw) != 160 + sum(w[16:20])):
        return False
    start = 160 + w[16] + w[17]
    middle = start + w[18]
    return canonical_intent(raw[start:middle]) and canonical_intent(raw[middle:])


def cases():
    def case(label, raw, capacity=32, workspace=b""):
        return label, raw, capacity, workspace

    edges = (0, 1, 2, (1 << 31) - 1, (1 << 32) - 1, 1 << 32,
             (1 << 63) - 1, 1 << 63, MAX)
    for now, updated, expiry, state, presence in itertools.product(
            (0, 99, 100, 101, (1 << 63) - 1, 1 << 63, MAX),
            (0, 99, 100, 101, 1 << 63, MAX), edges, range(5), (0, 1)):
        yield case("clock-expiry-error-order", request(
            w2=now, w3=updated, w4=state, w9=presence,
            w10=expiry if presence else 0, w11=expiry))
    for status, claim in itertools.product(edges, repeat=2):
        yield case("fence-exact", request(w5=status, w6=claim))
        yield case("deadline-exact", request(w10=status, w11=claim))
    for field in (5, 6, 10, 11, 12, 13, 14):
        for value in (1, MAX, *(1 << bit for bit in range(64))):
            yield case("u64-field-bits", request(**{f"w{field}": value}))
    for status, intent_owner, owner in itertools.product((1, 2, 1 << 63, MAX), repeat=3):
        yield case("generation-exact", request(w12=status, w13=intent_owner, w14=owner))
    for value in (0, 1, 0xFFFFFFFF, *(1 << bit for bit in range(32))):
        yield case("attempts-equal", request(w7=value, w8=value))
        yield case("attempts-status", request(w7=value))
        yield case("attempts-claim", request(w8=value))
    for length in range(1, 129):
        identity = b"a" * length
        yield case("worker-equal", request(status_worker=identity, claim_worker=identity))
        yield case("worker-prefix", request(status_worker=identity, claim_worker=b"a" * 128))
        yield case("worker-absent", request(status_worker=None, claim_worker=identity))
        for field in ("scope", "operation", "destination", "predecessor"):
            body = intent(**{field: identity})
            yield case("intent-equal", request(status_intent=body, claim_intent=body))
            yield case("intent-field-drift", request(status_intent=body))
    for length in (1, 2, 127, 128):
        for at in range(length):
            identity = b"a" * at + b"b" + b"a" * (length - at - 1)
            yield case("worker-byte-drift", request(status_worker=identity,
                                                   claim_worker=b"a" * length))
    for at, value in itertools.product(range(32), range(256)):
        payload = bytearray(range(32))
        payload[at] = value
        yield case("digest-byte-drift", request(status_intent=intent(payload=bytes(payload))))
    for predecessor in (None, b"x", b"X", b"x" * 128):
        for other in (None, b"x", b"X", b"x" * 128):
            yield case("predecessor-presence", request(
                status_intent=intent(predecessor=predecessor),
                claim_intent=intent(predecessor=other)))
    yield case("field-framing", request(status_intent=intent(scope=b"a", operation=b"bc"),
                                       claim_intent=intent(scope=b"ab", operation=b"c")))
    maximum = intent(scope=b"a" * 128, operation=b"b" * 128,
                     predecessor=b"c" * 128, destination=b"d" * 128)
    yield case("maximum-typed-request", request(status_worker=b"w" * 128,
               claim_worker=b"w" * 128, status_intent=maximum, claim_intent=maximum))
    yield case("zero-digest-predicate-scope", request(status_intent=intent(payload=bytes(32)),
                                                    claim_intent=intent(payload=bytes(32))))
    valid = request()
    for size in range(len(valid) + 5):
        yield case("source-extent", (valid + b"x" * 5)[:size])
    for index, value in itertools.product(range(20), (0, 1, 2, 129, 0x100000000, MAX)):
        raw = bytearray(valid)
        struct.pack_into("<Q", raw, index * 8, value)
        yield case("header-range-or-semantic", bytes(raw))
    body_start = 160 + 12
    for value in (0, 129, 65535):
        raw = bytearray(valid)
        struct.pack_into("<H", raw, body_start, value)
        yield case("inner-id-extent", bytes(raw))
    for value in (2, 255):
        raw = bytearray(valid)
        raw[body_start + 2 + 5 + 2 + 9] = value
        yield case("inner-predecessor-flag", bytes(raw))
    for raw, capacity in itertools.product(
            (valid, request(w2=MAX), request(w3=MAX), request(w4=0)), range(32)):
        yield case("short-output", raw, capacity)
    for capacity, workspace in itertools.product((32, 33, 128, 2048),
                                                 (b"", b"\xa5", bytes(range(256)))):
        yield case("guards", valid, capacity, workspace)
    rng = random.Random(0x4C45415345)
    for index in range(2048):
        worker = b"a" * rng.randrange(1, 129)
        changed = rng.choice((worker, b"b" * rng.randrange(1, 129), None))
        raw = request(status_worker=changed, claim_worker=worker,
                      w2=rng.getrandbits(64), w3=rng.getrandbits(64),
                      w5=rng.getrandbits(64), w6=rng.getrandbits(64),
                      w7=rng.getrandbits(32), w8=rng.getrandbits(32))
        yield case("random-typed", raw, 32, b"\x5a" * (index % 17))
        malformed = bytearray(raw)
        malformed[0] = 0
        yield case("random-invalid-protocol", bytes(malformed), rng.choice((0, 31, 32)))


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_operations_lease_snapshot
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, capacity, workspace = case
        wanted = INVALID if not canonical(raw) else SHORT if capacity < 32 else 32
        payload = expected[raw] if wanted == 32 else b""
        buffers = [bytearray(GUARD + body + GUARD)
                   for body in (raw, b"\xa5" * capacity, workspace)]
        before = tuple(bytes(value) for value in buffers)
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
                    for value in arrays]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity,
                                 pointers[2], len(workspace))
        wanted_output = bytearray(before[1])
        wanted_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label] += 1
            self.counts["accepted" if returned == 32 else "refused"] += 1
        require(returned == wanted and buffers[0] == before[0]
                and buffers[1] == wanted_output and buffers[2] == before[2], json.dumps(dict(
                    label=label, source=raw.hex(), capacity=capacity, wanted=wanted,
                    returned=returned, expected=bytes(wanted_output).hex(),
                    output=bytes(buffers[1]).hex(), source_unchanged=buffers[0] == before[0],
                    workspace_unchanged=buffers[2] == before[2])))


def exercise(library, contract, work, report):
    sources, functions, fixture_inputs = oracle.frozen_sources(contract)
    report["original_fixture_inputs"] = fixture_inputs
    binary = oracle.build_original(sources, functions, work, report)
    corpus = list(cases())
    requests = [raw for _, raw, capacity, _ in corpus if capacity >= 32 and canonical(raw)]
    expected = oracle.evaluate(binary, requests, work, report)
    require({struct.unpack("<4Q", value)[1] for value in expected.values()} == set(range(4)),
            "all original decisions must execute")
    probe = NativeProbe(library)
    try:
        for case in corpus:
            probe.call(case, expected)
        concurrent = [("concurrent", *case[1:]) for case in corpus[:512]]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda case: probe.call(case, expected), concurrent))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] > 0, "no native calls")
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in fixture_inputs.items()),
            "original fixture changed during qualification")


def verify(args, report):
    source = ROOT / "hia/operations_lease_snapshot.hepta"
    contract_path = ROOT / "hia/operations_lease_snapshot.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require((contract["schema"], contract["source_sha256"], contract["source_bytes"])
            == ("codex.hia.operations-lease-snapshot-buffer-contract.v1",
                digest(source.read_bytes()), source.stat().st_size), "contract/source differs")
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_operations_lease_snapshot.so"
    require(str(library) in report["inputs"], "native lease snapshot library not admitted")
    _, _, fixtures = oracle.frozen_sources(contract)
    report["inputs"].update(fixtures)
    for path in (Path(__file__).resolve(), Path(oracle.__file__).resolve(), source,
                 contract_path, ROOT / "codex-rs/Cargo.lock",
                 ROOT / "codex-rs/hepta-types/src/identity.rs",
                 ROOT / "codex-rs/hepta-types/src/bounded.rs",
                 ROOT / "codex-rs/hepta-types/src/digest.rs"):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification inputs changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, contract, work, report)
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification inputs changed during invocation")
    require(recheck_inputs(report), "native build input changed")
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "qualification output must be outside the checkout")
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.operations-lease-snapshot-abi.v1", passed=False,
                  skipped=0, native_calls=0, native_abi_passed=False,
                  scope="Original pure typed lease predicate with exact byte/scalar equality, "
                        "clock/expiry precedence, full-width values and ABI refusal/guard checks. "
                        "This does not itself qualify SQL atomicity or effect delivery.")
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
