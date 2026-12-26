"""Compare the current types_fixed opcode 6 to the retained actual-crate answers.

The caller binds an already completed, unchanged 17,697-pair actual Rust oracle
and complete legacy 32-byte gate. This module generates no arithmetic answers.
"""

from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import os
from pathlib import Path
import struct

from ndu_fixed_cases import INVALID, MASK, SHORT, Probe, request
from ndu_fixed_support import record, require

TYPE_SOURCE_SHA = "4419e6abbbfa3cd92ffa19e70fde4d64cedc935d965220f9f0d0f2d36adc35f8"
TYPE_CONTRACT_SHA = "eb42ff0e2a8023ad6c20a53ef1b41fd63493e306a50b6dc93724f063f6ba08d9"


def request_types6(left, right):
    return struct.pack("<6Q", 1, 6, left & MASK, right & MASK, 0, 0)


def admit_types6(directory, hia, report):
    source = hia / "types_fixed.hepta"
    contract_path = hia / "types_fixed.buffer_contract.json"
    require(record(source)["sha256"] == TYPE_SOURCE_SHA
            and record(contract_path)["sha256"] == TYPE_CONTRACT_SHA,
            "the reviewed current types_fixed source/contract differs")
    contract = json.loads(contract_path.read_bytes())
    require(contract["source_sha256"] == TYPE_SOURCE_SHA
            and contract["input"]["bytes"] == 48
            and contract["output"]["bytes"] == 24
            and contract["arithmetic_profiles"]["6"] == "signed-q32-nearest-ties-even-v1",
            "types_fixed opcode 6 wire/profile differs")
    build = json.loads((directory / "build.json").read_bytes())
    require(build["modules"].get("types_fixed", {}).get("source_sha256") == TYPE_SOURCE_SHA,
            "current full build does not contain the reviewed types_fixed module")
    for path in (source, contract_path, Path(__file__).resolve(),
                 directory / "types_fixed.so", directory / "libcodex_hia_types_fixed.so"):
        report["inputs"][str(path)] = record(path)["sha256"]
    report["types_fixed_contract"] = contract


def exercise_symbol(probe, rows, answers):
    valid = request_types6(3, 1 << 31)
    expected = answers[rows.index((3, 1 << 31))]
    for index, (pair, body) in enumerate(zip(rows, answers, strict=True)):
        probe.call(request_types6(*pair), 24, body, f"original-rust/{index}")
    for capacity in range(24):
        probe.call(valid, SHORT, None, f"capacity/{capacity}", capacity=capacity)
    for capacity in (25, 32, 64, 257):
        probe.call(valid, 24, expected, f"capacity/{capacity}", capacity=capacity)
    malformed = []
    for length in list(range(48)) + [49, 56, 80, 112]:
        malformed.append(("length-" + str(length), valid[:length] + bytes(max(0, length - 48))))
    # Opcodes 0..5 are other valid types_fixed operations, never malformed opcodes.
    for word, values in ((0, (0, 2, MASK)), (1, (7, MASK)),
                         (4, (1, MASK)), (5, (1, MASK))):
        for value in values:
            data = list(struct.unpack("<6Q", valid))
            data[word] = value
            malformed.append((f"word-{word}-{value}", struct.pack("<6Q", *data)))
    require(len(malformed) == 61, "types_fixed malformed request inventory differs")
    for label, raw in malformed:
        for capacity in (0, 23, 24, 64):
            probe.call(raw, INVALID, None, f"malformed/{label}-{capacity}", capacity=capacity)
    for length in (1, 8, 33, 256, 4096):
        for capacity in (0, 23, 24, 64):
            probe.call(valid, SHORT if capacity < 24 else 24,
                       None if capacity < 24 else expected, f"workspace/{length}-{capacity}",
                       capacity=capacity, workspace=bytes([0x57]) * length)

    def concurrent(index):
        chosen = index * 71 % len(rows)
        probe.call(request_types6(*rows[chosen]), 24, answers[chosen],
                   f"concurrent/{index}", workspace=bytes([index % 256]) * 33)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(concurrent, range(256)))


def replay_legacy_semantics(directory, rows, answers, work, report):
    """Execute both retained 32-byte symbols on the same actual Rust answers."""
    report["legacy32_replayed_symbols"] = []
    for filename, symbol in (("ndu_fixed.so", "f0"),
                             ("libcodex_hia_ndu_fixed.so", "codex_hia_ndu_fixed")):
        transcript = work / ("legacy32-replay-" + symbol + ".jsonl.gz")
        row = {"filename": filename, "symbol": symbol, "counts": {},
               "transcript": str(transcript), "completed": False}
        report["legacy32_replayed_symbols"].append(row)
        try:
            with gzip.open(transcript, "xt") as stream:
                probe = Probe(directory / filename, symbol, stream)
                try:
                    for index, (pair, body) in enumerate(zip(rows, answers, strict=True)):
                        probe.call(request(*pair), 24, body, f"original-rust/{index}")
                    row["completed"] = True
                finally:
                    row["counts"] = dict(probe.counts)
                    report["legacy32_calls_executed_this_command"] = sum(
                        sum(item["counts"].values()) for item in report["legacy32_replayed_symbols"])
        finally:
            if transcript.exists():
                with transcript.open("rb") as stream:
                    os.fsync(stream.fileno())
                row["transcript_identity"] = record(transcript)
                report["inputs"][str(transcript)] = row["transcript_identity"]["sha256"]
    require(len(report["legacy32_replayed_symbols"]) == 2
            and all(row["completed"] and row["counts"] == {"original-rust": 17697}
                    for row in report["legacy32_replayed_symbols"])
            and report["legacy32_calls_executed_this_command"] == 35394,
            "the actual legacy32 semantic replay set differs")


def compare_types_fixed(directory, rows, answers, work, report):
    prior = report["legacy_reference"]
    require(prior["actual_original_rust_executed"] is True
            and prior["original_cases"] == len(rows) == len(answers) == 17697
            and prior["native_calls"] == 36338,
            "the unchanged original Rust/legacy32 gate must complete first")
    hia = Path(__file__).resolve().parent.parent
    admit_types6(directory, hia, report)
    replay_legacy_semantics(directory, rows, answers, work, report)
    report["types_fixed_native_symbols"] = []
    report["types_fixed_native_calls"] = 0
    report["types_fixed_convergence_passed"] = False
    for filename, symbol in (("types_fixed.so", "f0"),
                             ("libcodex_hia_types_fixed.so", "codex_hia_types_fixed")):
        transcript = work / ("types6-" + symbol + ".jsonl.gz")
        row = {"filename": filename, "symbol": symbol, "counts": {},
               "transcript": str(transcript), "completed": False}
        report["types_fixed_native_symbols"].append(row)
        try:
            with gzip.open(transcript, "xt") as stream:
                probe = Probe(directory / filename, symbol, stream)
                try:
                    exercise_symbol(probe, rows, answers)
                    row["completed"] = True
                finally:
                    row["counts"] = dict(probe.counts)
                    report["types_fixed_native_calls"] = sum(
                        sum(item["counts"].values()) for item in report["types_fixed_native_symbols"])
        finally:
            if transcript.exists():
                with transcript.open("rb") as stream:
                    os.fsync(stream.fileno())
                row["transcript_identity"] = record(transcript)
                report["inputs"][str(transcript)] = row["transcript_identity"]["sha256"]
    expected = {"original-rust": 17697, "capacity": 28,
                "malformed": 244, "workspace": 20, "concurrent": 256}
    require(len(report["types_fixed_native_symbols"]) == 2
            and all(row["completed"] and row["counts"] == expected
                    for row in report["types_fixed_native_symbols"])
            and report["types_fixed_native_calls"] == 36490,
            "the complete types_fixed convergence call inventory differs")
    # Preserve the old complete ABI gate and separately count this semantic replay.
    require(report["legacy_reference"]["native_calls"] == 36338,
            "legacy32 evidence count changed")
    report["native_calls"] = (report["legacy32_calls_executed_this_command"]
                              + report["types_fixed_native_calls"])
    require(report["native_calls"] == 71884, "dual-ABI convergence call set differs")
    report["types_fixed_convergence_passed"] = True
