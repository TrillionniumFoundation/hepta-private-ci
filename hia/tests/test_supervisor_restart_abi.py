#!/usr/bin/env python3
"""Compare the native restart calculator with retained original Rust expressions."""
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

from supervisor_restart_oracle import compile_original
from test_network_host_abi import native_inputs, recheck_inputs

U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
INVALID = U32
SHORT = U32 - 1
HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cases():
    rows = [(1, 1, 1000, 1, 3, now, 100, 1, 1010) for now in [1100, 1101, 10000]]
    pairs = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 1), (U32 - 1, U32), (U32, U32)]
    for schema, start, (attempt, maximum) in itertools.product([0, 1, 2, U32], [0, 1, U64 - 1, U64], pairs):
        for now, window, pending in itertools.product(sorted({0, max(0, start - 1), start, min(U64, start + 1), U64}), [0, 1, 10, U64], [0, 1]):
            for eligible in sorted({0, now, U64}):
                rows.append((1, schema, start, attempt, maximum, now, window, pending, eligible))
    for attempt, nanos in itertools.product([0, 1, 2, 3, 16, 17, 18, U32], [0, 1, 999, 500_000_000, 999_999_999]):
        multiplier = 1 << min(max(attempt - 1, 0), 16)
        # Only generate inputs at boundaries. The original Rust supplies all answers.
        carry = nanos * multiplier // 1_000_000_000
        limit = (U64 - carry) // multiplier
        for seconds in sorted({0, 1, max(0, limit - 1), limit, min(U64, limit + 1), U64}):
            rows.append((2, attempt, seconds, nanos, 0, 0, 0, 0, 0))
    rng = random.Random(0x5355504552564953)
    for _ in range(4096):
        start = rng.getrandbits(64) or 1
        now = min(U64, start + rng.randrange(0, 1000))
        attempt = rng.choice([0, 1, U32, rng.getrandbits(32)])
        maximum = rng.choice([0, attempt, U32])
        rows.append((1, 1, start, attempt, maximum, now, rng.choice([0, 1, 100, U64]), rng.randrange(2), rng.getrandbits(64)))
        rows.append((2, rng.getrandbits(32), rng.getrandbits(rng.choice([0, 8, 32, 64])), rng.randrange(1_000_000_000), 0, 0, 0, 0, 0))
    return list(dict.fromkeys(rows))


def request(row):
    return struct.pack("<11Q", 1, *row, 0)


class Guard:
    def __init__(self, data):
        self.data = bytes(data)
        self.raw = (ctypes.c_ubyte * (33 + len(data) + 49))()
        ctypes.memset(self.raw, 0xA5, len(self.raw))
        if data:
            ctypes.memmove(ctypes.addressof(self.raw) + 33, data, len(data))
        self.pointer = ctypes.cast(ctypes.byref(self.raw, 33), ctypes.c_void_p)
        self.before = bytes(self.raw)

    def verify(self, expected):
        expected = self.before[:33] + bytes(expected) + self.before[33 + len(self.data):]
        assert bytes(self.raw) == expected, "buffer body, prefix or suffix changed unexpectedly"


class Probe:
    def __init__(self, path, symbol, output):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol = symbol
        self.output = output
        self.lock = threading.Lock()
        self.counts = Counter()

    def call(self, raw, expected_code, expected_body, label, capacity=120, workspace=b""):
        source = Guard(raw)
        output = Guard(bytes([0x6D]) * capacity)
        work = Guard(workspace)
        code = self.function(source.pointer, len(raw), output.pointer, capacity, work.pointer, len(workspace))
        record = {"symbol": self.symbol, "label": label, "request_hex": raw.hex(), "capacity": capacity,
                  "workspace_hex": workspace.hex(), "actual_code": code, "expected_code": expected_code,
                  "output_hex": bytes(output.raw)[33:33 + capacity].hex()}
        with self.lock:
            self.output.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert code == expected_code, record
        source.verify(raw)
        work.verify(workspace)
        expected = output.data if expected_body is None else expected_body + output.data[len(expected_body):]
        output.verify(expected)


def malformed(valid):
    data = request(valid)
    for size in list(range(88)) + [89, 90, 96, 128]:
        yield f"length-{size}", data[:size] + bytes(max(0, size - len(data)))
    for word, values in [(0, [0, 2, U64]), (1, [0, 3, U64]), (10, [1, U64]),
                         (2, [U32 + 1]), (4, [U32 + 1]), (5, [U32 + 1]), (8, [2, U64])]:
        for value in values:
            words = list(struct.unpack("<11Q", data)); words[word] = value
            yield f"claim-word-{word}-{value}", struct.pack("<11Q", *words)
    data = request((2, 1, 0, 0, 0, 0, 0, 0, 0))
    for word, value in [(2, U32 + 1), (4, 1_000_000_000), (4, U64)] + [(word, 1) for word in range(5, 10)]:
        words = list(struct.unpack("<11Q", data)); words[word] = value
        yield f"backoff-word-{word}-{value}", struct.pack("<11Q", *words)


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    for path in [Path(__file__).resolve(), HERE / "supervisor_restart_oracle.py",
                 HERE / "fixtures/supervisor_restart_original.rs",
                 HERE / "fixtures/supervisor_restart_original.manifest.json"]:
        report["inputs"][str(path)] = sha(path)
    rows = cases()
    oracle = compile_original(work, args.rustc, report)
    input_path = work / "original-input.txt"
    input_path.write_text("".join(" ".join(map(str, row)) + "\n" for row in rows))
    output_path = work / "original-output.txt"
    with input_path.open("rb") as inp, output_path.open("xb") as out, (work / "oracle.stderr").open("xb") as err:
        completed = subprocess.run([str(oracle)], stdin=inp, stdout=out, stderr=err, timeout=60)
    assert completed.returncode == 0
    answers = [tuple(map(int, line.split())) for line in output_path.read_text().splitlines()]
    assert len(rows) == len(answers) and all(len(row) == 4 for row in answers)
    statuses = Counter(answer[0] for answer in answers)
    assert set(statuses) == {0, 1, 2, 3, 4, 5}, statuses
    expected = [struct.pack("<15Q", 1, row[0], *answer, *row[1:], 0) for row, answer in zip(rows, answers)]
    report["original_cases"] = len(rows)
    report["original_status_counts"] = dict(statuses)
    report["oracle_input_sha256"] = sha(input_path)
    report["oracle_output_sha256"] = sha(output_path)
    report["native_symbols"] = []
    valid = (1, 1, 1, 0, 1, 1, 10, 0, 0)
    valid_index = rows.index(valid)
    for filename, symbol in [("supervisor_restart.so", "f0"), ("libcodex_hia_supervisor_restart.so", "codex_hia_supervisor_restart")]:
        transcript = work / f"{symbol}.jsonl"
        with transcript.open("x") as out:
            probe = Probe(directory / filename, symbol, out)
            for index, (row, body) in enumerate(zip(rows, expected)):
                probe.call(request(row), 120, body, f"oracle/{index}")
            for capacity in range(120):
                probe.call(request(valid), SHORT, None, f"capacity/{capacity}", capacity=capacity)
            for capacity in [121, 128, 257]:
                probe.call(request(valid), 120, expected[valid_index], f"capacity/{capacity}", capacity=capacity)
            for label, raw in malformed(valid):
                for capacity in [0, 119, 120, 157]:
                    probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
            for length in [1, 8, 33]:
                for capacity in [0, 119, 120, 157]:
                    probe.call(request(valid), INVALID, None, f"workspace/{length}-{capacity}", capacity=capacity, workspace=bytes([0x57]) * length)
            def concurrent(index):
                chosen = (index * 71) % len(rows)
                probe.call(request(rows[chosen]), 120, expected[chosen], f"concurrent/{index}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        report["native_symbols"].append({"filename": filename, "symbol": symbol,
                                         "counts": dict(probe.counts), "transcript": str(transcript),
                                         "transcript_bytes": transcript.stat().st_size,
                                         "transcript_sha256": sha(transcript)})
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["native_calls"] = sum(sum(p["counts"].values()) for p in report["native_symbols"])
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists(), "original report must not be overwritten"
    started = time.monotonic()
    report = {"schema": "codex.hia.supervisor-restart-abi.v1", "passed": False,
              "semantic_reference": "Unmodified state validation, pending-first claim and Duration checked-multiply blocks extracted from retained 0fc06 Rust source; inputs generated independently of answers.",
              "journal_clock_product_qualification": False, "skipped": 0, "retries": 0}
    try:
        run(args, report)
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as output:
            json.dump(report, output, indent=2, sort_keys=True); output.write("\n")
    print(json.dumps({"passed": report["passed"], "original_cases": report["original_cases"], "native_calls": report["native_calls"]}))


if __name__ == "__main__":
    main()
