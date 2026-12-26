#!/usr/bin/env python3
"""Check the request-retry byte protocol on a complete native44 build.

The independent finite reference implements the pinned original policy.
Compiling and running the complete original Rust owner belongs to the real
codex-client integration target, not to this raw buffer test.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import threading

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = "600f1724ab1f49d19e12b4c0c702a10f990a2997"
OWNER = "codex-rs/codex-client/src/retry.rs"
FIXTURE = "codex-rs/codex-client/tests/fixtures/request_retry_original.rs"
OWNER_BLOB = "f78aa2e1e3884e9118f13e025498928ae43631f3"
OWNER_SHA = "562efcb2bf160f05b39894131d970bbde053e4804199e8cc7e6183d36f9fb226"
OWNER_BYTES = 3308
SOURCE_BYTES, RESULT_BYTES = 64, 96
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(flags, kind, status, attempt, maximum):
    return struct.pack("<8Q", 1, flags, kind, status, attempt, maximum, 0, 0)


def original_policy(flags, kind, status, attempt, maximum):
    if attempt >= maximum:
        return False
    if kind == 0:
        return bool((flags & 1 and status == 429) or (flags & 2 and 500 <= status < 600))
    if kind in (2, 3, 4):
        return bool(flags & 4)
    return False


def expected(raw, capacity):
    if len(raw) != SOURCE_BYTES:
        return INVALID, b""
    version, flags, kind, status, attempt, maximum, r0, r1 = struct.unpack("<8Q", raw)
    if (version != 1 or flags > 7 or kind > 5 or r0 or r1
            or (kind == 0 and not 100 <= status <= 999)
            or (kind != 0 and status != 0)):
        return INVALID, b""
    retry = original_policy(flags, kind, status, attempt, maximum)
    if capacity < RESULT_BYTES:
        return SHORT, b""
    return RESULT_BYTES, raw + struct.pack("<4Q", int(retry), attempt + 1 if retry else 0, 0, 0)


class NativeProbe:
    def __init__(self, path):
        self.library = ctypes.CDLL(str(path))
        self.function = self.library.codex_hia_request_retry
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, raw, label, *, capacity=RESULT_BYTES, workspace=b""):
        wanted, payload = expected(raw, capacity)
        source = bytearray(GUARD + raw + GUARD)
        output = bytearray(GUARD + b"\xa5" * capacity + GUARD)
        scratch = bytearray(GUARD + workspace + GUARD)
        before = tuple(bytes(value) for value in (source, output, scratch))
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value)
                  for value in (source, output, scratch)]
        ptrs = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
                for value in arrays]
        returned = self.function(ptrs[0], len(raw), ptrs[1], capacity, ptrs[2], len(workspace))
        wanted_output = bytearray(before[1])
        wanted_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label.split("/")[0]] += 1
            self.counts["success" if returned == RESULT_BYTES else "refusal"] += 1
        require(returned == wanted and source == before[0] and output == wanted_output
                and scratch == before[2], json.dumps({
                    "label": label, "source_hex": raw.hex(), "capacity": capacity,
                    "expected_return": wanted, "actual_return": returned,
                    "source_unchanged": source == before[0],
                    "workspace_unchanged": scratch == before[2],
                    "expected_output_hex": bytes(wanted_output).hex(),
                    "actual_output_hex": bytes(output).hex(),
                }))
        return payload


def wire_cases(probe):
    budgets = (
        (0, 0), (0, 1), (1, 1), (1, 2), (2, 1),
        ((1 << 32) - 1, 1 << 32), (1 << 32, (1 << 32) + 1),
        ((1 << 63) - 1, 1 << 63), (1 << 63, (1 << 63) + 1),
        (MAX - 1, MAX), (MAX, MAX), (MAX, 0),
    )
    for flags in range(8):
        for status in range(100, 1000):
            for attempt, maximum in budgets:
                probe.call(frame(flags, 0, status, attempt, maximum), "http-domain")
        for kind in range(1, 6):
            for attempt, maximum in budgets:
                probe.call(frame(flags, kind, 0, attempt, maximum), "transport-domain")

    valid = frame(7, 2, 0, 0, 1)
    for length in tuple(range(161)) + (255, 512, 1024):
        probe.call((valid + bytes(max(0, length - len(valid))))[:length], "source-extent")
    for capacity in range(RESULT_BYTES):
        probe.call(valid, "short-output", capacity=capacity)
    for capacity in (RESULT_BYTES, RESULT_BYTES + 1, 128, 256, 512):
        for workspace in (b"", b"\0", b"\x5a" * 31, bytes(range(256))):
            probe.call(valid, "guards", capacity=capacity, workspace=workspace)
    # Exhaust every individual high bit and canonical/malformed field value,
    # including full-width attempts that are legal rather than narrowed.
    choices = {
        0: (0, 2, 3, MAX),
        1: (8, 9, 255, MAX),
        2: (6, 7, 255, MAX),
        3: (1, 99, 100, 429, 500, 999, 1000, MAX),
        4: (0, 1, (1 << 32), (1 << 63), MAX),
        5: (0, 1, (1 << 32), (1 << 63), MAX),
        6: (1, MAX),
        7: (1, MAX),
    }
    for index, values in choices.items():
        for value in values + tuple(1 << bit for bit in range(64)):
            words = list(struct.unpack("<8Q", valid))
            words[index] = value
            probe.call(struct.pack("<8Q", *words), "word-domain")
    for status in (0, 1, 99, 1000, 65535, MAX):
        probe.call(frame(7, 0, status, 0, 1), "invalid-http-status")
    for kind in range(1, 6):
        for status in (1, 100, 429, 500, 65535, MAX):
            probe.call(frame(7, kind, status, 0, 1), "non-http-status")
    # Invalid fields take precedence over short output; no buffer may change.
    for at in (0, 8, 16, 24, 48, 56):
        malformed = bytearray(valid)
        malformed[at:at + 8] = struct.pack("<Q", MAX)
        for capacity in (0, 1, 95):
            probe.call(bytes(malformed), "refusal-precedence", capacity=capacity)

    rng = random.Random(0x8044)
    for index in range(1024):
        if index % 2:
            kind = rng.randrange(6)
            raw = frame(rng.randrange(8), kind,
                        rng.randrange(100, 1000) if kind == 0 else 0,
                        rng.getrandbits(64), rng.getrandbits(64))
        else:
            raw = rng.randbytes(SOURCE_BYTES)
        probe.call(raw, "random")
    concurrent = [frame(index % 8, 0, 100 + index % 900, index, index + 1)
                  for index in range(512)]
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda raw: probe.call(raw, "concurrent"), concurrent))


def verify(args, report):
    fixture_path = ROOT / FIXTURE
    original = fixture_path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest()
    require(len(original) == OWNER_BYTES and digest(original) == OWNER_SHA and blob == OWNER_BLOB,
            "complete immutable original retry owner differs")
    report["original_owner"] = dict(revision=ORIGINAL, path=OWNER, blob=blob,
                                    bytes=len(original), sha256=digest(original),
                                    loaded_from="pinned_fixture", fixture=FIXTURE,
                                    compiled_original_execution_claimed=False,
                                    ordinary_target="codex-client/tests/request_retry.rs")
    source = ROOT / "hia/request_retry.hepta"
    contract_path = ROOT / "hia/request_retry.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.request-retry-buffer-contract.v1"
            and contract["source_sha256"] == digest(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size, "contract/source differs")
    authority = contract["source_authority"]
    require((authority["revision"], authority["path"], authority["blob"],
             authority["sha256"], authority["bytes"], authority["fixture"])
            == (ORIGINAL, OWNER, OWNER_BLOB, OWNER_SHA, OWNER_BYTES, FIXTURE),
            "contract behavioral authority changed")
    from test_network_host_abi import native_inputs, recheck_inputs, profile_module_count
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    expected_count = profile_module_count(ROOT / "hia/network_host.hepta", args.build_profile)
    require(report["native_build"]["module_count"] == expected_count,
            "complete requested native build required")
    library = directory / "libcodex_hia_request_retry.so"
    require(str(library) in report["inputs"], "native retry library not admitted")
    for path in (Path(__file__).resolve(), contract_path, source, fixture_path):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed before invocation")
    probe = NativeProbe(library)
    try:
        wire_cases(probe)
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed during invocation")
    require(recheck_inputs(report), "native build inputs changed")
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("full-native44", "current-locked",), default="full-native44")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.request-retry-abi.v1", passed=False, skipped=0,
                  native_calls=0, native_abi_passed=False, ordinary_rust_qualified=False,
                  scope="Request retry eligibility, full-u64 budget decisions, raw ABI and guards; complete original Rust and API effects require their ordinary test targets.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
                      ("passed", "native_calls", "native_abi_passed", "skipped")}))


if __name__ == "__main__":
    main()
