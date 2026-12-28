#!/usr/bin/env python3
"""Qualify the complete native V2 frame digest against the frozen Rust owner."""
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

from wire_digest_oracle import (
    AUTHORITIES, ROOT, SHA2_PACKAGE, build_original, evaluate, frozen_sources, require, sha,
)

INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
LIMIT = 1_048_576
GUARD = bytes(range(1, 34))


def workspace(schema, producer, generation, fill=0):
    result = bytearray([fill] * 608)
    result[:32] = struct.pack("<4Q", 1, len(schema), len(producer), generation)
    result[32:32 + len(schema) + len(producer)] = schema + producer
    return bytes(result)


def corpus():
    rows, categories, seen = [], [], set()

    def add(category, schema, producer, generation, payload):
        row = (schema, producer, generation, payload)
        if row not in seen:
            seen.add(row)
            rows.append(row)
            categories.append(category)

    add("existing-golden", b"s", b"p", 1, bytes([1, 2, 3]))
    for ns, np, size in itertools.product(
            (1, 2, 7, 8, 31, 32, 55, 56, 63, 64, 127, 128),
            (1, 2, 7, 31, 64, 128),
            (1, 18, 19, 20, 26, 27, 28, 55, 56, 63, 64, 65, 127, 128, 129)):
        add("padding-and-id-boundaries", b"s" * ns, b"p" * np, MAX,
            bytes((index * 17 + size) % 256 for index in range(size)))
    for size in range(1, 257):
        add("all-padding-remainders", b"schema.a", b"producer.a", 1,
            bytes(index % 256 for index in range(size)))
    generations = {1, MAX}
    for bit in range(64):
        generations.update(value for value in ((1 << bit) - 1, 1 << bit, (1 << bit) + 1)
                           if 1 <= value <= MAX)
    for generation in sorted(generations):
        add("full-u64-generation", b"schema:A_0.-", b"producer:Z_9.-", generation, b"payload\0")
    rng = random.Random(0x5749524544494745)
    alphabet = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
    for _ in range(512):
        schema = bytes(rng.choice(alphabet) for _ in range(rng.randrange(1, 129)))
        producer = bytes(rng.choice(alphabet) for _ in range(rng.randrange(1, 129)))
        add("deterministic-arbitrary-bytes", schema, producer, rng.randrange(1, MAX + 1),
            rng.randbytes(rng.randrange(1, 4097)))
    for size, (ns, np, byte) in itertools.product(
            (65536, LIMIT - 1, LIMIT), ((1, 128, 0), (128, 1, 255), (128, 128, 90))):
        add("maximum-payload", b"s" * ns, b"p" * np, MAX, bytes([byte]) * size)
    return rows, categories


class Probe:
    def __init__(self, library, report):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_wire_digest
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.calls = 0
        self.report = report
        self.lock = threading.Lock()

    def call(self, payload, metadata, capacity, expected, label):
        inputs = (payload, bytes([0xD6]) * capacity, metadata)
        buffers = [ctypes.create_string_buffer(GUARD + raw + GUARD, len(raw) + 2 * len(GUARD))
                   for raw in inputs]
        pointers = [ctypes.byref(buffer, len(GUARD)) for buffer in buffers]
        before = [buffer.raw for buffer in buffers]
        result = int(self.function(pointers[0], len(payload), pointers[1], capacity,
                                   pointers[2], len(metadata)))
        with self.lock:
            self.calls += 1
            self.report.update(native_calls=self.calls, checks=self.calls, last_case=label)
        require(result == expected, f"{label}: native return {result} != {expected}")
        after = [buffer.raw for buffer in buffers]
        require(after[0] == before[0], label + ": source or source guards changed")
        for index in (1, 2):
            require(after[index][:len(GUARD)] == GUARD
                    and after[index][-len(GUARD):] == GUARD,
                    label + ": buffer guard changed")
        if expected in (INVALID, SHORT):
            require(after == before, label + ": failure wrote a borrowed buffer")
            return b""
        require(expected == 72, label + ": unsupported success")
        require(after[1][len(GUARD) + 72:] == before[1][len(GUARD) + 72:],
                label + ": output tail changed")
        require(after[2][:len(GUARD) + 320] == before[2][:len(GUARD) + 320],
                label + ": input metadata changed")
        return after[1][len(GUARD):len(GUARD) + 72]


def exercise(library, work, report):
    rows, categories = corpus()
    binary = build_original(work / "original", report)
    expected = evaluate(binary, rows, work / "original", report)
    require(expected[40:72].hex() ==
            "24c225cf242fbef3f1428af4827091793d13c051c4f01979a47633f0729f1d5e",
            "unchanged public V2 golden digest differs")
    report.update(oracle_cases=len(rows), category_counts=dict(Counter(categories)))
    probe = Probe(library, report)
    for index, (schema, producer, generation, payload) in enumerate(rows):
        reply = probe.call(payload, workspace(schema, producer, generation, index % 256),
                           72 + index % 33, 72, f"original-{index}")
        require(reply == expected[index * 72:(index + 1) * 72],
                f"complete original V2 mismatch at {index}: {categories[index]}")
    # Arbitrary initial scratch and unused metadata must not affect the digest.
    for index in (0, 1, 19, 257, len(rows) - 1):
        schema, producer, generation, payload = rows[index]
        for fill in (0, 1, 0x55, 0xAA, 0xFF):
            reply = probe.call(payload, workspace(schema, producer, generation, fill),
                               96, 72, f"scratch-{index}-{fill}")
            require(reply == expected[index * 72:(index + 1) * 72],
                    "initial scratch affected the digest")
    valid = workspace(b"s", b"p", 1, 0xA6)
    invalid = []
    for size in (0, LIMIT + 1):
        invalid.append((bytes(size), valid, f"payload-{size}"))
    for size in list(range(608)) + [609, 1024]:
        invalid.append((b"x", (valid * 2)[:size], f"workspace-{size}"))
    for field, values in ((0, (0, 2, MAX)), (1, (0, 129, MAX)),
                          (2, (0, 129, MAX)), (3, (0,))):
        for value in values:
            metadata = bytearray(valid)
            struct.pack_into("<Q", metadata, field * 8, value)
            invalid.append((b"x", bytes(metadata), f"metadata-{field}-{value}"))
    for payload, metadata, label in invalid:
        for capacity in (0, 71, 72, 96):
            probe.call(payload, metadata, capacity, INVALID, label)
    for capacity in range(72):
        probe.call(b"x", valid, capacity, SHORT, f"output-{capacity}")
    for capacity in (0, 71, 72, 96):
        probe.call(b"", b"", capacity, INVALID, "all-invalid")
        probe.call(bytes(LIMIT + 1), bytes(608), capacity, INVALID, "both-invalid")

    def concurrent(index):
        selected = index % 257
        schema, producer, generation, payload = rows[selected]
        result = probe.call(payload, workspace(schema, producer, generation, index % 256),
                            80, 72, f"concurrent-{index}")
        require(result == expected[selected * 72:(selected + 1) * 72],
                "concurrent complete digest mismatch")

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(concurrent, range(1024)))
    report.update({
        "oracle_cases": len(rows), "category_counts": dict(Counter(categories)),
        "native_calls": probe.calls, "checks": probe.calls, "skipped": 0,
        "buffer_checks": "unaligned guarded source/output/workspace, immutable input prefix, "
                         "output tail and all failure buffers; arbitrary initial scratch",
        "concurrency": {"threads": 8, "calls": 1024},
    })
    require(report["oracle_cases"] > 0 and report["native_calls"] > report["oracle_cases"],
            "no complete native evidence")


def verify(args, report):
    frozen_sources()
    source = ROOT / "hia/wire_digest.hepta"
    contract_path = ROOT / "hia/wire_digest.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.wire-digest-buffer-contract.v1"
            and contract["source_sha256"] == sha(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size
            and contract["source_authorities"] == AUTHORITIES
            and contract["sha2_package_lock"] == SHA2_PACKAGE,
            "complete digest source, original authorities or locked SHA-256 differs")
    from test_network_host_abi import native_inputs, recheck_inputs
    from wire_digest_oracle import __file__ as oracle_file
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_wire_digest.so"
    require(str(library) in report["inputs"], "native digest library was not admitted")
    files = [Path(__file__).resolve(), Path(oracle_file).resolve(), source, contract_path,
             ROOT / "codex-rs/Cargo.lock"]
    files.extend(ROOT / authority["fixture"] for authority in AUTHORITIES.values())
    for path in files:
        report["inputs"][str(path)] = sha(path.read_bytes())
    before = dict(report["inputs"])
    require(all(sha(Path(path).read_bytes()) == digest for path, digest in before.items()),
            "qualification input changed before invocation")
    work = args.report.parent / (args.report.stem + "-work")
    work.mkdir(exist_ok=False)
    exercise(library, work, report)
    require(all(sha(Path(path).read_bytes()) == digest for path, digest in before.items()),
            "qualification input changed during invocation")
    require(recheck_inputs(report), "native build inputs changed")
    report.update(native_abi_passed=True, production_admission=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "report and work output must be outside the checkout")
    require(not args.report.exists(), "preserve prior evidence; use a fresh report")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.wire-digest-abi.v1", passed=False, skipped=0, checks=0,
                  native_calls=0, production_admission=False, native_abi_passed=False,
                  whole_wire_domain_qualified=False,
                  scope="Complete SHA-256 V2 digest used by new/decode, against complete frozen "
                        "Rust V2 plus locked sha2; encoding and other wire responsibilities "
                        "remain outside this slice.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
                      ("passed", "skipped", "oracle_cases", "native_calls", "production_admission")}))


if __name__ == "__main__":
    main()
