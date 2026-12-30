#!/usr/bin/env python3
"""Both native exports against answers emitted by the complete original Rust cache."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import sys
import threading

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires Python assertions; run without -O or PYTHONOPTIMIZE")

from test_automation_interval_math_abi import Guard

INVALID = (1 << 32) - 1
SHORT = INVALID - 1
REPLY_BYTES = 128

class ObservedExport:
    def __init__(self, path, symbol, output):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol = symbol
        self.output = output
        self.lock = threading.Lock()
        self.attempted = Counter()
        self.verified = Counter()

    def call(self, source_bytes, expected_code, expected_reply, label, capacity=128, workspace=b""):
        source = Guard(source_bytes)
        output = Guard(b"\x6d" * capacity)
        scratch = Guard(workspace)
        code = self.function(source.pointer, len(source_bytes), output.pointer, capacity,
                             scratch.pointer, len(workspace))
        body = bytes(output.raw)[33:33 + capacity]
        row = dict(label=label, symbol=self.symbol, source_hex=source_bytes.hex(),
                   workspace_hex=workspace.hex(), capacity=capacity, returned=code,
                   expected_status=expected_code, output_hex=body.hex())
        category = label.split("/", 1)[0]
        with self.lock:
            self.attempted[category] += 1
            self.output.write(json.dumps(row, sort_keys=True) + "\n")
        assert code == expected_code, row
        source.verify(source_bytes)
        scratch.verify(workspace)
        if expected_code == REPLY_BYTES:
            assert len(expected_reply) == REPLY_BYTES and body[:REPLY_BYTES] == expected_reply, row
            output.verify(expected_reply + output.data[REPLY_BYTES:])
        else:
            output.verify(output.data)
        with self.lock:
            self.verified[category] += 1

def reference_cases(inputs, original):
    values = []
    with inputs.open("rb") as source, original.open("rb") as output:
        for raw_case, raw_answer in zip(source, output, strict=True):
            case = json.loads(raw_case)
            if case["operation"] != "numeric":
                continue
            answer = json.loads(raw_answer)
            assert (answer["id"], answer["operation"]) == (case["id"], "numeric")
            result = answer["answer"]
            frame = struct.pack("<" + "Q" * len(case["request_words"]), *case["request_words"])
            reply = (struct.pack("<16Q", *result["reply_words"])
                     if result["status"] == REPLY_BYTES else b"")
            assert result["status"] in (REPLY_BYTES, INVALID)
            values.append((frame, result["status"], reply, case["id"]))
    assert len(values) == 1093
    return values

def run(directory, inputs, original, output_path):
    values = reference_cases(inputs, original)
    streams = []
    probes = []
    report = dict(schema="codex.hia.model-cache-freshness-raw.v1", passed=False,
                  original_rust_numeric_cases=len(values),
                  semantic_reference="complete original cache executable using actual Timestamp and Duration",
                  symbols=[], native_calls=0)
    try:
        for name, symbol in (("model_cache_freshness.so", "f0"),
                             ("libcodex_hia_model_cache_freshness.so", "codex_hia_model_cache_freshness")):
            transcript = output_path.with_name(output_path.stem + "-" + symbol + ".jsonl")
            stream = transcript.open("x")
            streams.append((transcript, stream))
            probes.append(ObservedExport(directory / name, symbol, stream))
        valid = []
        for source, code, reply, identifier in values:
            for probe in probes:
                probe.call(source, code, reply, "original-rust/" + identifier)
            if code == REPLY_BYTES:
                valid.append((source, reply))
        assert valid
        source, reply = valid[0]
        for capacity in range(REPLY_BYTES):
            for probe in probes:
                probe.call(source, SHORT, b"", "short-output/" + str(capacity), capacity)
        for capacity in (REPLY_BYTES, REPLY_BYTES + 1, REPLY_BYTES + 17, REPLY_BYTES + 129):
            for probe in probes:
                probe.call(source, REPLY_BYTES, reply, "output-tail/" + str(capacity), capacity)
        for size in (0, 1, 7, 79, 81, 88, 160):
            malformed = (source + b"\0" * max(0, size - len(source)))[:size]
            for capacity in (0, 127, 128, 145):
                for probe in probes:
                    probe.call(malformed, INVALID, b"", f"source-size/{size}/{capacity}", capacity)
        for size in (1, 8, 33):
            for capacity in (0, 127, 128, 145):
                for probe in probes:
                    probe.call(source, INVALID, b"", f"workspace/{size}/{capacity}",
                               capacity, b"W" * size)
        for frame, code, _, identifier in values:
            if code == INVALID:
                for capacity in (0, 127, 145):
                    for probe in probes:
                        probe.call(frame, INVALID, b"", f"invalid-before-capacity/{identifier}/{capacity}", capacity)
        def concurrent(index):
            frame, expected = valid[index * 17 % len(valid)]
            for probe in probes:
                probe.call(frame, REPLY_BYTES, expected, "concurrent/" + str(index))
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(concurrent, range(256)))
        report["concurrent_calls_per_symbol"] = 256
        report["passed"] = True
    finally:
        for probe, (path, stream) in zip(probes, streams):
            stream.flush()
            stream.close()
            row = dict(symbol=probe.symbol, attempted=dict(probe.attempted),
                       verified=dict(probe.verified), transcript=str(path),
                       bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            report["symbols"].append(row)
            if row["attempted"] != row["verified"]:
                report["passed"] = False
        report["native_calls"] = sum(sum(row["verified"].values()) for row in report["symbols"])
        with output_path.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    assert report["passed"]
    return report

if __name__ == "__main__":
    assert len(sys.argv) == 5
    report = run(Path(sys.argv[1]).resolve(strict=True),
                 Path(sys.argv[2]).resolve(strict=True), Path(sys.argv[3]).resolve(strict=True),
                 Path(sys.argv[4]))
    print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"]}))
