#!/usr/bin/env python3
"""Actual borrowed ABI gate. Run only against a fresh complete locked build."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path

from production_final_use_dispatch_oracle import cases, expected, well_formed_cases

ROOT = Path(__file__).resolve().parents[2]
GUARD = bytes(range(1, 34))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exercise(library, report):
    loaded = ctypes.CDLL(str(library))
    entry = loaded.codex_hia_production_final_use_dispatch_binding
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
                f"final-use ABI mismatch: {label}; actual={status}; expected={expected_status}")
        return label

    counts = Counter()
    for case in cases():
        counts[invoke(case)] += 1
        report["native_calls"] += 1
    with ThreadPoolExecutor(max_workers=4) as executor:
        for _ in executor.map(invoke, list(well_formed_cases())[-32:]):
            counts["reentrant-complete-pieces"] += 1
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
    report = {
        "schema": "codex.hia.production-final-use-dispatch-abi.v1",
        "passed": False,
        "native_calls": 0,
        "skipped": 0,
        "native_abi_passed": False,
        "whole_writer_qualified": False,
        "signature_or_digest_algorithm_changed": False,
        "scope": "The five original binding comparisons only. Full variable-length strings use bounded pieces; all three original digest decoders stay in original order. External verifier, final-use signature/nonce consumption, SQLite claims and the sole production writer remain unchanged.",
    }
    try:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
        library = directory / "libcodex_hia_production_final_use_dispatch_binding.so"
        require(str(library) in report["inputs"], "current full build did not admit final-use binding library")
        contract_path = ROOT / "hia/production_final_use_dispatch_binding.buffer_contract.json"
        contract = json.loads(contract_path.read_bytes())
        require(contract["schema"] == "codex.hia.production-final-use-dispatch-buffer-contract.v1", "wrong contract")
        source = ROOT / "hia/production_final_use_dispatch_binding.hepta"
        require(source.stat().st_size == contract["source_bytes"] and digest(source) == contract["source_sha256"], "Core source differs")
        for item in contract["qualification_sources"]:
            path = ROOT / item["path"]
            body = path.read_bytes()
            require(len(body) == item["bytes"] and hashlib.sha256(body).hexdigest() == item["sha256"], "qualification input differs: " + item["path"])
            if "git_blob" in item:
                require(hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest() == item["git_blob"], "qualification Git blob differs: " + item["path"])
            report["inputs"][str(path)] = item["sha256"]
        report["inputs"][str(contract_path)] = digest(contract_path)
        require(recheck_inputs(report), "inputs changed before native invocation")
        reference = ROOT / "codex-rs/hepta-memory/src/production_final_use_dispatch_reference.rs"
        prefix = b"//! Frozen original predicate and its two original decoders. Test-only.\n\nuse super::*;\n\n"
        body = reference.read_bytes()
        require(body.startswith(prefix), "frozen reference wrapper differs")
        fixed = body[len(prefix):].replace(b"pub(super) fn verify_final_use_dispatch_binding_original(", b"fn verify_final_use_dispatch_binding(", 1)
        authority = contract["source_authority"]["original_predicate_and_decoders"]
        require(len(fixed) == authority["bytes"] and hashlib.sha256(fixed).hexdigest() == authority["sha256"], "fixed original predicate or decoders differ")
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
