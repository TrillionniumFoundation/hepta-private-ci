#!/usr/bin/env python3
"""Native production factory decisions; original SQLx writer qualification is separate."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path

from production_lease_head_oracle import cases, expected, well_formed_cases

ROOT = Path(__file__).resolve().parents[2]
GUARD = bytes(range(1, 34))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exercise(library, report):
    loaded = ctypes.CDLL(str(library))
    entry = loaded.codex_hia_production_lease_head
    entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    entry.restype = ctypes.c_uint64

    def invoke(case):
        label, source, capacity = case
        expected_status, reply = expected(source, capacity)
        bodies = (source, b"\xa5" * capacity, b"\x67" * 7)
        buffers = [bytearray(GUARD + body + GUARD) for body in bodies]
        before = [bytes(buffer) for buffer in buffers]
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        status = entry(pointers[0], len(source), pointers[1], capacity, pointers[2], 7)
        expected_output = bytearray(before[1])
        expected_output[len(GUARD):len(GUARD) + len(reply)] = reply
        require(status == expected_status and buffers[0] == before[0]
                and buffers[1] == expected_output and buffers[2] == before[2],
                f"production lease head ABI mismatch: {label}; actual={status}; expected={expected_status}")
        return label

    counts = Counter()
    for case in cases():
        counts[invoke(case)] += 1
        report["native_calls"] += 1
    concurrent = list(well_formed_cases())[-32:]
    with ThreadPoolExecutor(max_workers=4) as executor:
        for _ in executor.map(invoke, concurrent):
            counts["reentrant-complete-frames"] += 1
            report["native_calls"] += 1
    report["case_groups"] = dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents and not args.report.exists(), "fresh output outside source required")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "codex.hia.production-lease-head-abi.v1", "passed": False,
              "native_calls": 0, "skipped": 0, "native_abi_passed": False,
              "whole_writer_qualified": False, "digest_algorithm_changed": False,
              "scope": "Original production open lease-head choices only. Original SQLx effects, authority verification, writer lock, current-cut recovery and the retained pool remain independent prerequisites; this gate cannot qualify their replacement."}
    try:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
        library = directory / "libcodex_hia_production_lease_head.so"
        require(str(library) in report["inputs"], "current full build did not admit production lease head library")
        contract_path = ROOT / "hia/production_lease_head.buffer_contract.json"
        contract = json.loads(contract_path.read_bytes())
        require(contract["schema"] == "codex.hia.production-lease-head-buffer-contract.v1", "wrong contract")
        source = ROOT / "hia/production_lease_head.hepta"
        require(source.stat().st_size == contract["source_bytes"] and digest(source) == contract["source_sha256"], "Core source differs")
        for item in contract["qualification_sources"]:
            path = ROOT / item["path"]
            require(path.stat().st_size == item["bytes"] and digest(path) == item["sha256"], "qualification input differs: " + item["path"])
            report["inputs"][str(path)] = item["sha256"]
        report["inputs"][str(contract_path)] = digest(contract_path)
        require(recheck_inputs(report), "inputs changed before native invocation")
        reference = ROOT / "codex-rs/hepta-memory/src/production_lease_head_reference.rs"
        text = reference.read_text()
        start = text.index("    pub(super) async fn open_original<V>(")
        end = text.rindex("}\n")
        fixed = text[start:end].replace("pub(super) async fn open_original<V>", "pub async fn open<V>", 1).encode()
        authority = contract["source_authority"]["original_open_function"]
        require(len(fixed) == authority["bytes"] and hashlib.sha256(fixed).hexdigest() == authority["sha256"], "fixed full factory reference differs")
        exercise(library, report)
        require(recheck_inputs(report), "inputs changed during native invocation")
        require(report["native_calls"] == contract["raw_case_plan"]["total_calls"], "case inventory differs")
        report.update(passed=True, native_abi_passed=True, source_and_native_inputs_unchanged=True)
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(json.dumps({key: report[key] for key in ("passed", "skipped", "native_calls")}))


if __name__ == "__main__":
    main()
