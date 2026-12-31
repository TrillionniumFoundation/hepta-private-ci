#!/usr/bin/env python3
"""Check native V1, V2 and stream header admission against complete frozen Rust owners."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
from functools import partial
import itertools
import json
from pathlib import Path
import random
import struct
import threading

import wire_frame_oracle as oracle

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
require, digest = oracle.require, oracle.digest


def header(*, version=2, schema=1, producer=1, generation=1, payload=1):
    return b"HPTA" + struct.pack(">HHHQ", version, schema, producer, generation) \
        + bytes(32) + struct.pack(">I", payload)


def frame(length, prefix=None, *, profile=1):
    if prefix is None:
        prefix = header(version=1 if profile == 2 else 2)
    return struct.pack("<QQ", profile, length) + prefix[:min(length, 54)]


def canonical(raw):
    if len(raw) < 16:
        return False
    protocol, length = struct.unpack("<QQ", raw[:16])
    return protocol in (1, 2, 3) and len(raw) == 16 + min(length, 54)


def cases(profile=1):
    expected_version = 1 if profile == 2 else 2
    make_header = partial(header, version=expected_version)
    make_frame = partial(frame, profile=profile)
    for field in ("version", "schema", "producer"):
        for value in range(65536):
            yield field, make_frame(57, make_header(**{field: value})), 64, b""
    for index, value in itertools.product(range(4), range(256)):
        changed = bytearray(make_header())
        changed[index] = value
        yield "magic", make_frame(57, changed), 64, b""
    for generation in (0, MAX, *(1 << bit for bit in range(64))):
        yield "generation", make_frame(57, make_header(generation=generation)), 64, b""
    for payload in (0, 1, 1048576, 1048577, (1 << 32) - 1, *(1 << bit for bit in range(32))):
        yield "payload", make_frame(57, make_header(payload=payload)), 64, b""
    for schema, producer, generation, payload in itertools.product(
            (1, 128), (1, 128), (1, MAX), (1, 2, 4096, 1048576)):
        prefix = make_header(schema=schema, producer=producer, generation=generation, payload=payload)
        yield "admitted-bounds", make_frame(54 + schema + producer + payload, prefix), 64, b""
    for version, schema, producer, generation, payload, length in itertools.product(
            (0, expected_version, 3), (0, 1, 129), (0, 1, 129), (0, 1), (0, 1, 1048577), (54, 57, 58)):
        prefix = make_header(version=version, schema=schema, producer=producer,
                        generation=generation, payload=payload)
        yield "error-order", make_frame(length, prefix), 64, b""
    for length in (*range(60), 1048887, (1 << 32) - 1, 1 << 32, 1 << 63, MAX):
        yield "encoded-length", make_frame(length), 64, b""

    valid = make_frame(57)
    for size in range(133):
        yield "source-extent", (valid + bytes(133))[:size], 64, b""
    for raw, capacity in itertools.product((valid, make_frame(0)), range(64)):
        yield "short-output", raw, capacity, b""
    for capacity, workspace in itertools.product((64, 65, 128, 2048),
                                                 (b"", b"\xa5", bytes(range(256)))):
        yield "guards", valid, capacity, workspace
    for protocol, capacity in itertools.product((0, 4, MAX), (0, 63, 64)):
        yield "protocol-precedence", struct.pack("<Q", protocol) + valid[8:], capacity, b""
    rng = random.Random(0x4652414D45)
    for index in range(1024):
        if index % 2:
            length = rng.randrange(513) if index % 3 else rng.getrandbits(64)
            raw = make_frame(length, rng.randbytes(54))
        else:
            raw = rng.randbytes(rng.randrange(133))
        yield "random", raw, rng.choice((0, 63, 64, 128)), b"\x5a" * (index % 17)


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_wire_frame
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case, expected):
        label, raw, capacity, workspace = case
        wanted = INVALID if not canonical(raw) else SHORT if capacity < 64 else 64
        payload = expected[raw] if wanted == 64 else b""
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
            self.counts["accepted" if returned == 64 else "refused"] += 1
        require(returned == wanted and buffers[0] == before[0]
                and buffers[1] == wanted_output and buffers[2] == before[2], json.dumps(dict(
                    label=label, source=raw.hex(), capacity=capacity, wanted=wanted,
                    returned=returned, expected=bytes(wanted_output).hex(),
                    output=bytes(buffers[1]).hex(), source_unchanged=buffers[0] == before[0],
                    workspace_unchanged=buffers[2] == before[2])))


def exercise(library, contract, work, report):
    sources, fixture_inputs = oracle.frozen_sources(contract)
    report["original_fixture_inputs"] = fixture_inputs
    binary = oracle.build_original(sources, work, report)
    corpus = [(label if profile == 1 else f"profile-{profile}-{label}", raw, capacity, workspace)
              for profile in (1, 2, 3)
              for label, raw, capacity, workspace in cases(profile)]
    requests = [raw for _, raw, capacity, _ in corpus if capacity >= 64 and canonical(raw)]
    expected = oracle.evaluate(binary, requests, work, report)
    for profile in (1, 2, 3):
        tags = {struct.unpack("<8Q", value)[1] for raw, value in expected.items()
                if struct.unpack("<Q", raw[:8])[0] == profile}
        require(tags == set(range(7 if profile == 3 else 8)),
                f"all original admission decisions must be exercised for profile {profile}")
    probe = NativeProbe(library)
    try:
        for case in corpus:
            probe.call(case, expected)
        concurrent = [(f"concurrent-profile-{profile}", *case[1:])
                      for profile in (1, 2, 3)
                      for case in itertools.islice(cases(profile), 512)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda case: probe.call(case, expected), concurrent))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] > 0, "no native calls executed")
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in fixture_inputs.items()),
            "original source changed during execution")


def verify(args, report):
    source = ROOT / "hia/wire_frame.hepta"
    contract_path = ROOT / "hia/wire_frame.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require((contract["schema"], contract["source_sha256"], contract["source_bytes"])
            == ("codex.hia.wire-frame-buffer-contract.v1", digest(source.read_bytes()),
                source.stat().st_size), "contract/source differs")
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_wire_frame.so"
    require(str(library) in report["inputs"], "native wire frame library not admitted")
    _, fixtures = oracle.frozen_sources(contract)
    report["inputs"].update(fixtures)
    for path in (Path(__file__).resolve(), Path(oracle.__file__).resolve(), source,
                 contract_path, ROOT / "codex-rs/Cargo.lock"):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, contract, work, report)
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed during invocation")
    require(recheck_inputs(report), "native build inputs changed")
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "report and build output must be outside the checkout")
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.wire-frame-abi.v1", passed=False, skipped=0,
                  native_calls=0, native_abi_passed=False,
                  scope="V1/V2 complete frame headers and stream header admission against "
                        "complete frozen Rust owners; all three request profiles and ABI guards. "
                        "UTF-8, identity, digest, payload and transport state retain their consumers.")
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
