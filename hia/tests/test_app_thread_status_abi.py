#!/usr/bin/env python3
"""Qualify the real thread-status HIA entry against literal f46 Rust behavior."""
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

import app_thread_status_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, U32_MAX, U64_MAX = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFF, (1 << 64) - 1
GUARD = bytes(range(1, 34))
require, digest = oracle.require, oracle.digest


def request(operation, bits=0, permission=0, user_input=0, status=0, progress=0):
    return struct.pack("<8Q", 1, operation, bits, permission, user_input, status, progress, 0)


def canonical(raw, workspace=b""):
    if len(raw) != 64 or workspace:
        return False
    schema, operation, bits, permission, user_input, status, progress, reserved = struct.unpack("<8Q", raw)
    if schema != 1 or reserved:
        return False
    if operation == 13:
        return bits == permission == user_input == 0 and status <= 3 and progress <= 1
    return (operation <= 12 and bits <= 15 and permission <= U32_MAX and user_input <= U32_MAX
            and status == progress == 0 and (bits & 1 != 0 or bits == permission == user_input == 0))


def cases():
    def case(label, raw, capacity=80, workspace=b""):
        return label, raw, capacity, workspace

    counters = (0, 1, 2, U32_MAX - 1, U32_MAX)
    states = [(0, 0, 0), *itertools.product(range(1, 16, 2), counters, counters)]
    for operation, (bits, permission, user_input) in itertools.product(range(13), states):
        yield case("all-events-and-counter-boundaries", request(operation, bits, permission, user_input))
    for status, progress in itertools.product(range(4), range(2)):
        yield case("original-resolve-tags", request(13, status=status, progress=progress))
    rng = random.Random(0x535441545553)
    for _ in range(2048):
        yield case("random-typed", request(
            rng.randrange(13), rng.randrange(8) * 2 + 1,
            rng.getrandbits(32), rng.getrandbits(32)))
    valid = request(4, bits=11, permission=1, user_input=2)
    for size in range(81):
        yield case("exact-input-extent", (valid + b"x" * 17)[:size])
    for index, value in itertools.product(
            range(8), (0, 1, 2, 3, 12, 13, 14, 15, 16, U32_MAX, 1 << 32, U64_MAX)):
        raw = bytearray(valid)
        struct.pack_into("<Q", raw, index * 8, value)
        yield case("canonical-header-or-refusal", bytes(raw))
    good = [
        request(0), request(1), request(3, bits=3), request(4, bits=11),
        request(7, bits=15, permission=U32_MAX, user_input=U32_MAX),
        request(10), request(12), request(13, status=1, progress=1),
    ]
    for raw, capacity in itertools.product(good, range(80)):
        yield case("short-output-before-any-write", raw, capacity)
    for raw, capacity, workspace in itertools.product(
            good, (0, 79, 80, 81, 512), (b"", b"\xa5", bytes(range(17)))):
        yield case("strict-workspace-and-unaligned-guards", raw, capacity, workspace)
    for capacity, workspace in itertools.product((0, 79, 80, 512), (b"", b"\xa5")):
        malformed = bytearray(valid)
        malformed[0] = 0
        yield case("invalid-precedes-short-output", bytes(malformed), capacity, workspace)


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_app_thread_status
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, capacity, workspace = case
        wanted = INVALID if not canonical(raw, workspace) else SHORT if capacity < 80 else 80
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
                and buffers[1] == wanted_output and buffers[2] == before[2],
                json.dumps(dict(label=label, source=raw.hex(), capacity=capacity,
                                workspace=workspace.hex(), wanted=wanted, returned=returned,
                                expected=bytes(wanted_output).hex(), output=bytes(buffers[1]).hex(),
                                source_unchanged=buffers[0] == before[0],
                                workspace_unchanged=buffers[2] == before[2])))


def exercise(library, contract, work, report):
    binary, original_bindings = oracle.build_original(contract, work, report)
    corpus = list(cases())
    requests = [raw for _, raw, capacity, workspace in corpus if canonical(raw, workspace) and capacity >= 80]
    expected = oracle.evaluate(binary, requests, work, report)
    observations = [struct.unpack("<10Q", raw) for raw in expected.values()]
    require({words[5] for words in observations} == {0, 1, 2, 3}
            and {words[7] for words in observations} == {0, 1}
            and {words[8] for words in observations} == {0, 1},
            "original observations did not cover all status/notification/promotion outcomes")
    probe = NativeProbe(library)
    try:
        for case in corpus:
            probe.call(case, expected)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda case: probe.call(("concurrent", *case[1:]), expected), corpus[:512]))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
        report["original_inputs_unchanged"] = all(
            digest(Path(path).read_bytes()) == sha for path, sha in original_bindings.items())
    require(report["native_calls"] == len(corpus) + 512, "incomplete native observations")
    require(report["original_inputs_unchanged"], "original compiler, source or executable changed")


def verify(args, report):
    source = ROOT / "hia/app_thread_status.hepta"
    contract_path = ROOT / "hia/app_thread_status.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require((contract["schema"], contract["source_sha256"], contract["source_bytes"])
            == ("codex.hia.app-thread-status-buffer-contract.v1",
                digest(source.read_bytes()), source.stat().st_size), "contract/source differs")
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
    library = directory / "libcodex_hia_app_thread_status.so"
    require(str(library) in report["inputs"], "thread-status native library not admitted")
    _, _, original = oracle.original_inputs(contract)
    report["inputs"].update(original)
    files = [
        Path(__file__).resolve(), Path(oracle.__file__).resolve(), source, contract_path,
        ROOT / "codex-rs/Cargo.lock", ROOT / "codex-rs/app-server/Cargo.toml",
        ROOT / "codex-rs/utils/hia-native/Cargo.toml",
        ROOT / "codex-rs/utils/hia-native/build.rs",
        ROOT / "codex-rs/utils/hia-native/src/lib.rs",
        ROOT / "codex-rs/utils/hia-native/src/app_thread_status.rs",
    ]
    files += [ROOT / "codex-rs/app-server/src" / name for name in (
        "thread_status.rs", "thread_status_kernel.rs", "thread_status_native.rs",
        "thread_status_oracle.rs", "thread_status_kernel_tests.rs")]
    for path in files:
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, contract, work, report)
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed during invocation")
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
    report = dict(
        schema="codex.hia.app-thread-status-abi.v1", passed=False, skipped=0,
        native_calls=0, native_abi_passed=False, whole_app_server_migrated=False,
        scope="Complete pure thread-status reducer/projection compared with literal f46 state methods "
              "and closures, u32 saturation, late-release semantics, all status tags and ABI guards. "
              "Mutex/map ownership, watches, actual Active Vecs and notification I/O require product tests.")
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
