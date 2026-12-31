#!/usr/bin/env python3
"""Check native budget decisions against independent Rust u128 arithmetic."""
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
import threading
import time

from automation_interval_math_oracle import command, identity
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
U64 = (1 << 64) - 1
INVALID, SHORT = (1 << 32) - 1, (1 << 32) - 2


def cases():
    rows = [(1, 0, 0, 0, 0, 0, 0, 0, 0, 0)]
    for index, value, line_limit, total_limit in itertools.product(
            range(1, 7), [0, 1, 2, U64 - 1, U64], [0, 1, U64], [0, 1, U64]):
        row = [1, 0, 0, 0, 0, 0, 0, line_limit, total_limit, 0]
        row[index] = value
        rows.append(tuple(row))
    for first, second in itertools.combinations(range(1, 7), 2):
        for left, right in [(U64, 1), (U64 - 1, 1), (U64 - 1, 2), (U64, U64)]:
            for line_limit in [0, U64]:
                row = [1, 0, 0, 0, 0, 0, 0, line_limit, U64, 0]
                row[first], row[second] = left, right
                rows.append(tuple(row))
    rng = random.Random(0x494E464255444745)
    for _ in range(4096):
        values = [rng.choice([0, 1, U64, rng.getrandbits(64)]) for _ in range(6)]
        rows.append((1, *values, rng.getrandbits(64), rng.getrandbits(64), 0))
    for _ in range(1024):
        values = [rng.randrange(1 << 24) for _ in range(6)]
        total = sum(values)
        for delta in [-1, 0, 1]:
            rows.append((1, *values, values[1], total + delta, 0))
            rows.append((1, *values, max(0, values[1] + delta), total, 0))
    return list(dict.fromkeys(rows))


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
        assert bytes(self.raw) == self.before[:33] + bytes(expected) + self.before[33 + len(self.data):]


class Probe:
    def __init__(self, path, symbol, stream):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream, self.lock, self.counts = stream, threading.Lock(), Counter()

    def call(self, raw, code, status, label, capacity=112, workspace=b""):
        source, output, work = Guard(raw), Guard(bytes([0x6D]) * capacity), Guard(workspace)
        actual = self.function(source.pointer, len(raw), output.pointer, capacity, work.pointer, len(workspace))
        body = bytes(output.raw)[33:33 + capacity]
        record = dict(label=label, request_hex=raw.hex(), capacity=capacity,
                      workspace_hex=workspace.hex(), actual_code=actual,
                      expected_code=code, expected_status=status, output_hex=body.hex())
        with self.lock:
            self.stream.write(json.dumps(record, sort_keys=True) + "\n")
            self.counts[label.split("/", 1)[0]] += 1
        assert actual == code, record
        source.verify(raw)
        work.verify(workspace)
        expected = output.data if status is None else struct.pack("<2Q", 1, status) + raw + bytes(16) + output.data[112:]
        output.verify(expected)


def run(args, report):
    work = args.report.with_suffix(".work")
    work.mkdir(parents=True)
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", HERE.parent / "network_host.hepta",
                  args.build_profile, report)
    reference = HERE / "fixtures/inference_journal_budget/reference.rs"
    for path in [Path(__file__), reference, HERE / "automation_interval_math_oracle.py",
                 HERE.parent / "inference_journal_budget.buffer_contract.json"]:
        report["inputs"][str(path.resolve())] = identity(path)["sha256"]
    rustc = args.rustc.resolve(strict=True)
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report).read_text().strip())
    tools = {rustc, (sysroot / "bin/rustc").resolve(strict=True)}
    tools.update(p.resolve(strict=True) for pattern in ["*rustc_driver*", "*LLVM*"] for p in (sysroot / "lib").glob(pattern))
    assert any("rustc_driver" in str(p) for p in tools)
    report["reference_tool_inputs"] = {str(p): identity(p) for p in sorted(tools)}
    report["inputs"].update({str(p): identity(p)["sha256"] for p in tools})
    rows = cases()
    raws = [struct.pack("<10Q", *row) for row in rows]
    input_path = work / "reference-input.bin"
    input_path.write_bytes(b"".join(raws))
    answers = []
    for name, opt, checks in [("checked", "0", "yes"), ("optimized", "2", "no")]:
        binary = work / ("reference-" + name)
        command([rustc, "--edition=2024", "--crate-name", "inference_budget_reference",
                 "-C", "opt-level=" + opt, "-C", "overflow-checks=" + checks,
                 reference, "-o", binary], work, "compile-" + name, report)
        report["inputs"][str(binary)] = identity(binary)["sha256"]
        output = command([binary], work, "reference-" + name, report, input_path).read_bytes()
        assert len(output) == 8 * len(rows)
        answers.append([word[0] for word in struct.iter_unpack("<Q", output)])
    assert answers[0] == answers[1] and set(answers[0]) == {0, 1, 2}
    report.update(reference_cases=len(rows), reference_status_counts=dict(Counter(answers[0])),
                  reference_source=identity(reference), native_symbols=[])
    malformed = [(f"length-{n}", raws[0][:n] + bytes(max(0, n - 80))) for n in [*range(80), 81, 88, 160]]
    for index, values in [(0, [0, 2, U64]), (9, [1, U64])]:
        for value in values:
            row = list(rows[0]); row[index] = value
            malformed.append((f"word-{index}-{value}", struct.pack("<10Q", *row)))
    for filename, symbol in [("inference_journal_budget.so", "f0"),
                             ("libcodex_hia_inference_journal_budget.so", "codex_hia_inference_journal_budget")]:
        transcript = work / (symbol + ".jsonl")
        with transcript.open("x") as stream:
            probe = Probe(directory / filename, symbol, stream)
            for index, (raw, status) in enumerate(zip(raws, answers[0])):
                probe.call(raw, 112, status, f"reference/{index}")
            for capacity in range(112):
                probe.call(raws[0], SHORT, None, f"capacity/{capacity}", capacity)
            for capacity in [113, 129, 257]:
                probe.call(raws[0], 112, answers[0][0], f"capacity/{capacity}", capacity)
            for label, raw in malformed:
                for capacity in [0, 111, 112, 137]:
                    probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity)
            for size in [1, 8, 33]:
                for capacity in [0, 111, 112, 137]:
                    probe.call(raws[0], INVALID, None, f"workspace/{size}-{capacity}", capacity, bytes([0x57]) * size)
            def concurrent(index):
                chosen = index * 71 % len(rows)
                probe.call(raws[chosen], 112, answers[0][chosen], f"concurrent/{index}")
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        report["native_symbols"].append(dict(filename=filename, symbol=symbol,
            counts=dict(probe.counts), transcript=identity(transcript)))
    report["inputs_unchanged"] = recheck_inputs(report)
    assert report["inputs_unchanged"]
    report["native_calls"] = sum(sum(x["counts"].values()) for x in report["native_symbols"])
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    assert not args.report.exists(), "reports are immutable"
    started = time.monotonic()
    report = dict(schema="codex.hia.inference-journal-budget-abi.v1", passed=False,
                  semantic_reference="Independent Rust u128 sum, checked before line and journal limits",
                  original_rust_oracle_executed=False, product_runtime_qualification=False,
                  skipped=0, retries=0)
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
    print(json.dumps({key: report[key] for key in ["passed", "reference_cases", "native_calls"]}))


if __name__ == "__main__":
    main()
