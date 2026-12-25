#!/usr/bin/env python3
"""Original-Rust differential and borrowed-buffer gate for actual Agentd lease plans."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import threading
import time

from cognitive_context_lease_oracle import compile_original
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
U64 = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
MAX_TIME = U64 * 1_000_000_000 + 999_999_999


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def put(raw, at, value):
    struct.pack_into("<Q", raw, at, value)


def clock(raw, at, value):
    seconds, nanos = divmod(abs(value), 1_000_000_000)
    struct.pack_into("<3Q", raw, at, int(value >= 0), seconds, nanos)


def optional(raw, at, value):
    if value is not None:
        put(raw, at, 1)
        raw[at + 8:at + 40] = bytes([value]) * 32


def row(key, expiry, wire=1, retrieval=None, ranker=None, authenticated=1, request=2):
    raw = bytearray(192)
    struct.pack_into("<2Q", raw, 0, key, wire)
    clock(raw, 16, expiry)
    raw[40:72] = bytes([authenticated]) * 32
    raw[72:104] = bytes([request]) * 32
    optional(raw, 104, retrieval)
    optional(raw, 144, ranker)
    return bytes(raw)


def frame(rows, now=0, *, key=None, wire=1, retrieval=None, ranker=None):
    raw = bytearray(160)
    struct.pack_into("<3Q", raw, 0, 1, int(key is not None), len(rows))
    clock(raw, 40, now)
    put(raw, 144, 1024)
    if key is not None:
        struct.pack_into("<2Q", raw, 24, key, wire)
        optional(raw, 64, retrieval)
        optional(raw, 104, ranker)
    return bytes(raw) + b"".join(rows)


def cases():
    values = []
    times = [-MAX_TIME, -((1 << 63) * 1_000_000_000), -1_000_000_001,
             -1_000_000_000, -1, 0, 1, 999_999_999, 1_000_000_000,
             1_000_000_001, (1 << 63) * 1_000_000_000, MAX_TIME]
    for expiry, now in itertools.product(times, repeat=2):
        values.append(frame([row(1, expiry)], now))
        values.append(frame([row(U64, expiry, wire=U64)], now, key=U64, wire=U64))
    # Every combination retains the original first-error priority.
    for flags in itertools.product([False, True], repeat=7):
        unknown, expired, receipt, retrieval, ranker, authenticated, request = flags
        values.append(frame([row(1, -1 if expired else 1, wire=1,
                                retrieval=3, ranker=4,
                                authenticated=0 if authenticated else 1,
                                request=0 if request else 2)],
                            key=2 if unknown else 1, wire=2 if receipt else 1,
                            retrieval=5 if retrieval else 3, ranker=6 if ranker else 4))
    for actual, queried in itertools.product([None, 0, 1, 255], repeat=2):
        values.append(frame([row(1, 1, retrieval=actual)], key=1, retrieval=queried))
        values.append(frame([row(1, 1, ranker=actual)], key=1, ranker=queried))
    for count in [0, 1, 2, 1023, 1024]:
        for shape in ["ties", "reverse", "expired", "mixed"]:
            rows = [row(index + 1,
                        1 if shape == "ties" else
                        count - index if shape == "reverse" else
                        -1 if shape == "expired" else (index % 3) - 1)
                    for index in range(count)]
            values.append(frame(rows))
        values.append(frame([row(index + 1, 1) for index in range(count)], key=count + 1))
    rng = random.Random(0x434F4E544558544C)
    for _ in range(1024):
        count = rng.randrange(10)
        keys = sorted(rng.sample(range(1, 1000), count))
        now = rng.choice(times)
        rows = [row(key, rng.choice(times), wire=rng.choice([1, 7, U64]),
                    retrieval=rng.choice([None, 0, 8]), ranker=rng.choice([None, 0, 9]),
                    authenticated=rng.randrange(2), request=rng.randrange(2)) for key in keys]
        if rng.randrange(2):
            values.append(frame(rows, now, key=rng.choice(keys + [U64]),
                                wire=rng.choice([1, 7, U64]),
                                retrieval=rng.choice([None, 0, 8]), ranker=rng.choice([None, 0, 9])))
        else:
            values.append(frame(rows, now))
    return list(dict.fromkeys(values))


def needed(raw):
    operation, count = struct.unpack_from("<2Q", raw, 8)
    return 32 + len(raw) + (8 * count if operation == 0 else 0)


def answer(raw, original):
    status, *removed = original
    return struct.pack("<4Q", 1, status, len(removed), 0) + raw + b"".join(
        struct.pack("<Q", index) for index in removed)


class Guard:
    def __init__(self, data):
        self.data = bytes(data)
        self.raw = (ctypes.c_ubyte * (33 + len(data) + 49))()
        ctypes.memset(self.raw, 0xA5, len(self.raw))
        if data:
            ctypes.memmove(ctypes.addressof(self.raw) + 33, data, len(data))
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)
        self.before = bytes(self.raw)

    def verify(self, body):
        assert bytes(self.raw) == self.before[:33] + body + self.before[33 + len(self.data):]


class Probe:
    def __init__(self, path, symbol, stream):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream, self.lock, self.counts = stream, threading.Lock(), Counter()

    def call(self, raw, expected, label, *, capacity=None, code=None, workspace=b""):
        capacity = needed(raw) if capacity is None else capacity
        code = len(expected) if code is None else code
        source, output, work = Guard(raw), Guard(b"\x6d" * capacity), Guard(workspace)
        actual = self.function(source.pointer, len(raw), output.pointer, capacity,
                               work.pointer, len(workspace))
        body = bytes(output.raw)[33:33 + capacity]
        record = {"label": label, "source_sha256": sha(raw), "source_bytes": len(raw),
                  "capacity": capacity, "workspace_bytes": len(workspace), "actual_code": actual,
                  "expected_code": code, "output_sha256": sha(body)}
        with self.lock:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert actual == code, record
        source.verify(raw)
        work.verify(workspace)
        if expected is None:
            output.verify(output.data)
        else:
            assert body[:len(expected)] == expected, record
            output.verify(expected + output.data[len(expected):])


def malformed(sample):
    values = [(f"length-{length}", sample[:length]) for length in range(160)]
    values += [("short-row", sample[:-1]), ("extra-byte", sample + b"\0"),
               ("over-capacity", frame([row(i + 1, 1) for i in range(1025)]))]
    for at, variants in [(0, [0, 2, U64]), (8, [2, U64]), (16, [1025, U64]),
                         (24, [0]), (32, [0]), (40, [2, U64]), (56, [1_000_000_000, U64]),
                         (64, [2, U64]), (104, [2, U64]), (144, [0, 1023, 1025, U64]),
                         (152, [1, U64]), (160, [0]), (168, [0]), (176, [2, U64]),
                         (192, [1_000_000_000, U64]), (264, [2, U64]),
                         (304, [2, U64]), (344, [1, U64])]:
        for value in variants:
            raw = bytearray(sample)
            put(raw, at, value)
            values.append((f"field-{at}-{value}", bytes(raw)))
    for at in [40, 176]:
        raw = bytearray(sample)
        raw[at:at + 24] = bytes(24)
        values.append((f"negative-zero-{at}", bytes(raw)))
    for at in [64, 104, 264, 304]:
        raw = bytearray(sample)
        put(raw, at, 0)
        raw[at + 8] = 1
        values.append((f"absent-digest-{at}", bytes(raw)))
    for at in [24, 32, 64, 104]:
        raw = bytearray(frame([row(1, 1)]))
        put(raw, at, 1)
        values.append((f"cleanup-query-{at}", bytes(raw)))
    values += [("duplicate-keys", frame([row(1, 1), row(1, 2)])),
               ("unsorted-keys", frame([row(2, 1), row(1, 2)]))]
    return values


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    paths = [Path(__file__), HERE / "cognitive_context_lease_oracle.py",
             HERE.parent / "cognitive_context_lease.hepta",
             HERE.parent / "cognitive_context_lease.buffer_contract.json"]
    paths += list((HERE / "fixtures/cognitive_context_lease").iterdir())
    for path in paths:
        report["inputs"][str(path.resolve())] = sha(path.read_bytes())
    rows = cases()
    oracle = compile_original(work, args.rustc, report)
    inp, out = work / "original-input.hex", work / "original-output.txt"
    inp.write_text("".join(raw.hex() + "\n" for raw in rows))
    with inp.open("rb") as src, out.open("xb") as dst, (work / "oracle.stderr").open("xb") as err:
        completed = subprocess.run([str(oracle)], stdin=src, stdout=dst, stderr=err, timeout=60)
    assert completed.returncode == 0
    originals = [tuple(map(int, line.split())) for line in out.read_text().splitlines()]
    assert len(originals) == len(rows)
    assert set(first[0] for first in originals) == set(range(7))
    expected = [answer(raw, value) for raw, value in zip(rows, originals)]
    report.update(original_cases=len(rows),
                  original_status_counts=dict(Counter(value[0] for value in originals)),
                  original_input_sha256=sha(inp.read_bytes()), original_output_sha256=sha(out.read_bytes()))
    sample = frame([row(1, 1, retrieval=3, ranker=4)], key=1, retrieval=3, ranker=4)
    rejects = malformed(sample)
    report["native_symbols"] = []
    for filename, symbol in [("cognitive_context_lease.so", "f0"),
                             ("libcodex_hia_cognitive_context_lease.so", "codex_hia_cognitive_context_lease")]:
        transcript = work / f"{symbol}.jsonl"
        with transcript.open("x") as stream:
            probe = Probe(directory / filename, symbol, stream)
            for index, (raw, result) in enumerate(zip(rows, expected)):
                probe.call(raw, result, f"original/{index}")
            for raw in [frame([]), frame([row(1, -1), row(2, 1)]), sample]:
                minimum = needed(raw)
                for capacity in sorted({0, 1, 31, 32, minimum - 1}):
                    probe.call(raw, None, f"capacity/{len(raw)}-{capacity}", capacity=capacity, code=SHORT)
            for label, raw in rejects:
                for capacity in [0, needed(sample), needed(sample) + 17]:
                    probe.call(raw, None, f"malformed/{label}-{capacity}", capacity=capacity, code=INVALID)
            for length in [1, 8, 33]:
                probe.call(sample, None, f"workspace/{length}", code=INVALID, workspace=b"\x57" * length)
            result = answer(sample, (0,))
            probe.call(sample, result, "extra-output/17", capacity=needed(sample) + 17)
            def concurrent(index):
                chosen = index * 71 % len(rows)
                probe.call(rows[chosen], expected[chosen], f"concurrent/{index}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        report["native_symbols"].append({"file": filename, "symbol": symbol,
                                         "calls": dict(probe.counts),
                                         "transcript": str(transcript),
                                         "transcript_sha256": sha(transcript.read_bytes())})
    report["native_calls"] = sum(sum(row["calls"].values()) for row in report["native_symbols"])
    assert recheck_inputs(report), "raw gate inputs changed during execution"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    assert not args.report.exists()
    report = {"schema": "codex.hia.cognitive-context-lease.abi.v1", "status": "running",
              "started": time.time(), "inputs": {}, "workspace_bytes": 0,
              "private_lease_capacity": 1024, "lease_duration_seconds": 1}
    try:
        run(args, report)
        report["status"] = "passed"
    except BaseException as error:
        report.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        report["finished"] = time.time()
        args.report.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
