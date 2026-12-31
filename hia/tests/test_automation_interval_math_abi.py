#!/usr/bin/env python3
"""Compare both real native entries with the compiled fixed original arithmetic."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import threading
import time

from automation_interval_math_cases import cases, malformed, request
from automation_interval_math_oracle import MANIFEST, command, compile_original, identity
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID = (1 << 32) - 1
SHORT = INVALID - 1


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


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
        self.verified = Counter()

    def call(self, raw, expected_code, expected_body, label, capacity=80, workspace=b""):
        source = Guard(raw)
        output = Guard(bytes([0x6D]) * capacity)
        work = Guard(workspace)
        code = self.function(source.pointer, len(raw), output.pointer, capacity, work.pointer, len(workspace))
        record = {"symbol": self.symbol, "label": label, "request_hex": raw.hex(), "capacity": capacity,
                  "workspace_hex": workspace.hex(), "actual_code": code, "expected_code": expected_code,
                  "output_hex": bytes(output.raw)[33:33 + capacity].hex()}
        category = label.split("/", 1)[0]
        with self.lock:
            self.output.write(json.dumps(record, sort_keys=True) + "\n")
            self.output.flush()
            self.counts[category] += 1
        assert code == expected_code, record
        source.verify(raw)
        work.verify(workspace)
        expected = output.data if expected_body is None else expected_body + output.data[len(expected_body):]
        output.verify(expected)
        with self.lock:
            self.verified[category] += 1


def run(args, report):
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", hia / "network_host.hepta", args.build_profile, report)
    assert "automation_interval_math" in json.loads((directory / "build.json").read_bytes())["modules"]
    contract_path = hia / "automation_interval_math.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.automation-interval-math-buffer-contract.v1"
    kernel = hia / "automation_interval_math.hepta"
    assert (kernel.stat().st_size, sha(kernel)) == (contract["source_bytes"], contract["source_sha256"])
    assert contract["request"]["bytes"] == 64 and contract["reply"]["bytes"] == 80
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__).resolve(), HERE / "automation_interval_math_cases.py",
             HERE / "automation_interval_math_oracle.py", MANIFEST, contract_path]
    paths += [hia.parent / row["path"] for row in manifest["files"].values()]
    for path in paths:
        report["inputs"][str(path)] = sha(path)
    for row in contract["qualification_inputs"]:
        path = hia.parent / row["path"]
        assert (path.stat().st_size, sha(path)) == (row["bytes"], row["sha256"]), path
        report["inputs"][str(path)] = row["sha256"]
    rows = cases()
    assert len(rows) == len(set(rows)) and {row[0] for row in rows} == {1, 2, 3, 4}
    oracle = compile_original(work, args.rustc, report)
    input_path = work / "original-input.bin"
    input_path.write_bytes(b"".join(request(row) for row in rows))
    answer_path = command([oracle], work, "original-execute", report, stdin_path=input_path)
    answers_raw = answer_path.read_bytes()
    report["original_answers_emitted"] = len(answers_raw) // 80
    assert len(answers_raw) == len(rows) * 80, "partial original output"
    expected = [answers_raw[start:start + 80] for start in range(0, len(answers_raw), 80)]
    statuses = Counter()
    for row, body in zip(rows, expected):
        words = struct.unpack("<10Q", body)
        assert words[:2] == (1, row[0]) and words[4:9] == row[1:] and words[9] == 0
        assert words[2] in (0, 1, 2)
        assert words[2] == 0 or words[3] == 0
        if words[2] == 2:
            assert row[0] in (2, 3) and row[2] == 0 and row[1] <= row[3]
        statuses[words[2]] += 1
    assert set(statuses) == {0, 1, 2}, statuses
    report["original_cases"] = len(rows)
    report["original_status_counts"] = dict(statuses)
    report["original_input"] = identity(input_path)
    report["original_output"] = identity(answer_path)
    report["inputs"][str(input_path)] = sha(input_path)
    report["inputs"][str(answer_path)] = sha(answer_path)
    valid = (2, 0, 1, 0, 0, 0)
    valid_index = rows.index(valid)
    report["native_symbols"] = []
    for filename, symbol in [("automation_interval_math.so", "f0"),
                             ("libcodex_hia_automation_interval_math.so", "codex_hia_automation_interval_math")]:
        transcript = work / f"{symbol}.jsonl"
        entry = {"filename": filename, "symbol": symbol, "attempted": {}, "verified": {}}
        report["native_symbols"].append(entry)
        with transcript.open("x", encoding="utf-8") as out:
            probe = Probe(directory / filename, symbol, out)
            try:
                for index, (row, body) in enumerate(zip(rows, expected)):
                    probe.call(request(row), 80, body, f"oracle/{index}")
                for capacity in range(80):
                    probe.call(request(valid), SHORT, None, f"capacity/{capacity}", capacity=capacity)
                for capacity in [81, 88, 257]:
                    probe.call(request(valid), 80, expected[valid_index], f"capacity/{capacity}", capacity=capacity)
                for label, raw in malformed(valid):
                    for capacity in [0, 79, 80, 129]:
                        probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
                for length in [1, 8, 33]:
                    for capacity in [0, 79, 80, 129]:
                        probe.call(request(valid), INVALID, None, f"workspace/{length}-{capacity}",
                                   capacity=capacity, workspace=bytes([0x57]) * length)

                def concurrent(index):
                    chosen = (index * 71) % len(rows)
                    probe.call(request(rows[chosen]), 80, expected[chosen], f"concurrent/{index}")

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                out.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry["attempted"] == entry["verified"], entry
    report["native_calls"] = sum(sum(p["verified"].values()) for p in report["native_symbols"])
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], default="current-locked")
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix(".originals").exists(), "fresh output required"
    report = {"schema": "codex.hia.automation-interval-math-abi.v1", "passed": False,
              "inputs": {}, "original_cases": 0, "native_calls": 0, "skipped": 0, "retries": 0,
              "sqlite_scheduler_recovery_qualification": False,
              "semantic_reference": "Exact original fixed-550 Rust expressions and complete original error enum, with display-only derives removed; no Python arithmetic oracle."}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report["passed"] = False
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        report["native_calls"] = sum(sum(p["verified"].values()) for p in report.get("native_symbols", []))
        report["native_attempts_observed"] = sum(sum(p["attempted"].values()) for p in report.get("native_symbols", []))
        try:
            report["inputs_unchanged"] = recheck_inputs(report)
            if not report["inputs_unchanged"]:
                raise RuntimeError("raw qualification input changed")
        except BaseException as error:
            report["passed"] = False
            report["input_recheck_error"] = f"{type(error).__name__}: {error}"
            if failure is None:
                failure = error
        report["elapsed_seconds"] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    if failure is not None:
        raise failure
    print(json.dumps({"passed": report["passed"], "original_cases": report["original_cases"],
                      "native_calls": report["native_calls"]}, sort_keys=True))


if __name__ == "__main__":
    main()
