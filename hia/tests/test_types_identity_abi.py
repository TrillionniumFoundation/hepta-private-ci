#!/usr/bin/env python3
"""Compare native ID grammars with the complete frozen Rust public owner."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
from pathlib import Path
import struct
import threading

from types_identity_oracle import (
    AUTHORITIES, ROOT, corpus, execute_original, native_frame, originals, require, sha,
)

INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))


class Probe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.entry = self.library.codex_hia_types_identity
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.calls = 0
        self.lock = threading.Lock()

    def check(self, source, expected, returned=32, capacity=32, workspace=b""):
        src = ctypes.create_string_buffer(GUARD + source + GUARD)
        dst = ctypes.create_string_buffer(GUARD + b"\xd6" * capacity + GUARD)
        work = ctypes.create_string_buffer(GUARD + workspace + GUARD)
        source_before, output_before, work_before = src.raw, dst.raw, work.raw
        with self.lock:
            self.calls += 1
        result = self.entry(ctypes.addressof(src) + len(GUARD), len(source),
                            ctypes.addressof(dst) + len(GUARD), capacity,
                            ctypes.addressof(work) + len(GUARD), len(workspace))
        require(result == returned, f"return differs: {result} != {returned}; {source.hex()}")
        require(src.raw == source_before and work.raw == work_before,
                "source or unused workspace was changed")
        wanted = output_before
        if returned == 32:
            require(len(expected) == 32, "test expected an incomplete reply")
            wanted = wanted[:len(GUARD)] + expected + wanted[len(GUARD) + 32:]
        require(dst.raw == wanted, "decision or output guard differs: " + source.hex())


def exercise(library, work, report):
    rows = corpus()
    wanted = execute_original(rows, work, report)
    probe = Probe(library)
    try:
        for index, (_, profile, raw) in enumerate(rows):
            probe.check(native_frame(profile, raw), wanted[index * 32:index * 32 + 32],
                        capacity=32 + index % 9, workspace=b"\xa7" * (index % 19))
        valid = native_frame(4, b"schema:a..b")
        for size in range(176):
            if size != len(valid):
                raw = (valid + bytes(176))[:size]
                for capacity in (0, 31, 32):
                    probe.check(raw, b"", INVALID, capacity)
        for position, values in ((0, (0, 2, MAX)), (8, (8, 1 << 63, MAX)),
                                 (16, (0, 1, 128, 129, MAX))):
            for value in values:
                changed = bytearray(valid)
                struct.pack_into("<Q", changed, position, value)
                for capacity in (0, 31, 32, 64):
                    probe.check(bytes(changed), b"", INVALID, capacity)
        for profile in range(8):
            for raw in (b"", b"\0", b"A::x", b"a" * 129):
                for capacity in range(32):
                    probe.check(native_frame(profile, raw), b"", SHORT, capacity)
            for length in (129, 1 << 32, 1 << 63, MAX):
                raw = struct.pack("<3Q", 1, profile, length) + b"\0" * 128
                expected = struct.pack("<4Q", 1, profile, 2, length)
                probe.check(raw, expected, capacity=47, workspace=bytes(range(256)))
        pairs = [(native_frame(profile, raw), wanted[index * 32:index * 32 + 32])
                 for index, (_, profile, raw) in enumerate(rows) if index % 37 == 0]
        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(lambda pair: probe.check(*pair), pairs))
    finally:
        report["native_calls"] = probe.calls
        report["oracle_cases"] = len(rows)
        report["case_categories"] = dict(Counter(category for category, _, _ in rows))
    report["native_abi_passed"] = True


def verify(args, report):
    originals()
    source = ROOT / "hia/types_identity.hepta"
    contract_path = ROOT / "hia/types_identity.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.types-identity-buffer-contract.v1"
            and contract["source_sha256"] == sha(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size
            and contract["source_authorities"] == AUTHORITIES,
            "identity source, immutable authority or contract differs")
    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_types_identity.so"
    require(str(library) in report["inputs"], "native identity library was not admitted")
    from types_identity_oracle import __file__ as oracle_file
    files = [Path(__file__).resolve(), Path(oracle_file).resolve(), source, contract_path]
    files.extend(ROOT / authority["fixture"] for authority in AUTHORITIES.values())
    for path in files:
        report["inputs"][str(path)] = sha(path.read_bytes())
    before = dict(report["inputs"])
    require(all(sha(Path(path).read_bytes()) == digest for path, digest in before.items()),
            "qualification input changed before invocation")
    exercise(library, args.report.parent / (args.report.stem + "-work"), report)
    require(report["oracle_cases"] > 0 and report["native_calls"] >= report["oracle_cases"],
            "qualification did not execute the original and native decisions")
    require(all(sha(Path(path).read_bytes()) == digest for path, digest in before.items()),
            "qualification input changed during invocation")
    require(recheck_inputs(report), "native build inputs changed")
    report["production_admission"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "report and work output must be outside the checkout")
    require(not args.report.exists(), "preserve previous evidence; use a new report")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "codex.hia.types-identity-abi.v1", "passed": False, "skipped": 0,
              "native_calls": 0, "production_admission": False, "native_abi_passed": False,
              "whole_types_domain_qualified": False,
              "scope": "Eight existing ID grammars and bound/error precedence; "
                       "profile lookup, monotonic IDs and authority postures remain outside this slice."}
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
