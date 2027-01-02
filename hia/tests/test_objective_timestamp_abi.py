#!/usr/bin/env python3
"""Qualify Objective UTC parsing against the complete frozen Rust owner."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
from pathlib import Path
import struct
import threading

from objective_timestamp_oracle import (
    AUTHORITY, ROOT, corpus, execute_original, frame, original, require, save, sha,
)

INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1


class Probe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.entry = getattr(self.library, symbol)
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.calls = 0
        self.lock = threading.Lock()

    def check(self, source, expected=b"", returned=32, capacity=32, salt=0):
        lead, tail = b"\xa7" * (17 + salt % 8), b"\x3b" * 19
        workspace = b"\xe6" * (salt % 23)
        buffers = [ctypes.create_string_buffer(lead + value + tail)
                   for value in (source, b"\xd6" * capacity, workspace)]
        before = [buffer.raw for buffer in buffers]
        with self.lock:
            self.calls += 1
        result = self.entry(ctypes.addressof(buffers[0]) + len(lead), len(source),
                            ctypes.addressof(buffers[1]) + len(lead), capacity,
                            ctypes.addressof(buffers[2]) + len(lead), len(workspace))
        require(result == returned, f"return differs: {result} != {returned}; {source.hex()}")
        require(buffers[0].raw == before[0] and buffers[2].raw == before[2],
                "source or unused workspace/guards changed")
        wanted = before[1]
        if returned == 32:
            require(len(expected) == 32, "expected reply extent differs")
            wanted = wanted[:len(lead)] + expected + wanted[len(lead) + 32:]
        require(buffers[1].raw == wanted, "reply, output guard or unused tail differs")


def exercise(library, symbol, work, report):
    rows = corpus()
    expected, inputs = execute_original(rows, work, report)
    save(work / "inventory.json", (json.dumps(
        [{"name": name, "bytes": len(raw), "sha256": sha(raw)} for name, raw in rows],
        indent=2) + "\n").encode())
    probe = Probe(library, symbol)
    try:
        for index, (_, raw) in enumerate(rows):
            wanted = expected[index * 32:(index + 1) * 32]
            probe.check(frame(raw), wanted, capacity=32 + index % 11, salt=index)
        valid = frame(b"2000-02-29T12:34:56.123456Z")
        for size in range(96):
            if size != len(valid):
                raw = (valid + bytes(96))[:size]
                for capacity in (0, 31, 32):
                    probe.check(raw, returned=INVALID, capacity=capacity)
        for position, values in ((0, (0, 2, MAX)), (8, (0, 1, 19, 20, 26))):
            for value in values:
                raw = bytearray(valid)
                struct.pack_into("<Q", raw, position, value)
                for capacity in (0, 31, 32, 63):
                    probe.check(bytes(raw), returned=INVALID, capacity=capacity)
        for raw in (b"", b"\0", b"1970-01-01T00:00:00Z", b"x" * 64):
            for capacity in range(32):
                probe.check(frame(raw), returned=SHORT, capacity=capacity)
        for length in (28, 64, 1 << 32, 1 << 63, MAX):
            raw = struct.pack("<2Q", 1, length) + b"\0" * 27
            probe.check(raw, struct.pack("<4Q", 1, 1, length, 0), capacity=45)
        pairs = [(frame(rows[index][1]), expected[index * 32:(index + 1) * 32], index)
                 for index in range(0, len(rows), 157)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda pair: probe.check(pair[0], pair[1], salt=pair[2]), pairs))
        report["concurrent_calls"] = len(pairs)
    finally:
        report["native_calls"] = probe.calls
        report["oracle_cases"] = len(rows)
    require((len(rows), report["concurrent_calls"], probe.calls) == (40039, 256, 40745),
            "complete original, boundary and concurrent timestamp inventory differs")
    report["boundary_calls"] = 450
    report["native_abi_passed"] = True
    return inputs


QUALIFICATION_PATHS = (
    'codex-rs/hepta-objective/src/objective_admission.rs',
    'codex-rs/hepta-objective/src/objective_timestamp_native.rs',
    'codex-rs/hepta-objective/src/objective_admission_tests.rs',
    'codex-rs/hepta-objective/src/objective_timestamp_native_tests.rs',
    'codex-rs/hepta-objective/src/objective_timestamp_tests.rs',
    'codex-rs/utils/hia-native/src/objective_timestamp.rs',
    'codex-rs/hepta-intelligence/src/objective_run.rs',
    'codex-rs/hepta-agentd/src/objective_runtime.rs',
    'hia/tests/fixtures/objective_timestamp_admission_original.rs.txt',
    'hia/tests/objective_timestamp_oracle.py',
    'hia/tests/test_objective_timestamp_abi.py',
)


def qualification_sources(contract, report):
    import hashlib

    rows = contract.get("qualification_sources")
    require(isinstance(rows, list)
            and all(isinstance(row, dict) for row in rows)
            and [row.get("path") for row in rows] == list(QUALIFICATION_PATHS),
            "current timestamp qualification source inventory differs")
    files = []
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification source fields differ")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "qualification source must be regular")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                "current timestamp qualification source changed: " + row["path"])
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
        files.append(path)
    require(json.loads((ROOT / "hia/toolchain.json").read_bytes())["revision"]
            == contract["hepta_revision"] == "dc7c2d68440cc030426054e19665b6f20a85290a"
            and json.loads((ROOT / "hia/toolchain.json").read_bytes())["bootstrap_sha256"]
            == "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a", "timestamp integration/compiler binding differs")
    report["current_qualification_sources"] = rows
    return files


def verify(args, report):
    original()
    source = ROOT / "hia/objective_timestamp.hepta"
    contract_path = ROOT / "hia/objective_timestamp.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.objective-timestamp-buffer-contract.v1"
            and contract["source_sha256"] == sha(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size
            and contract["source_authority"] == AUTHORITY, "timestamp contract/source drift")
    qualification_files = qualification_sources(contract, report)
    formal = args.library_dir is not None
    if formal:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        library = directory / "libcodex_hia_objective_timestamp.so"
        require(str(library) in report["inputs"], "timestamp library was not admitted")
        symbol = "codex_hia_objective_timestamp"
    else:
        library, symbol = args.development_library.resolve(strict=True), args.development_symbol
        report["development_scope"] = "Isolated raw kernel; complete build admission remains required."
    from objective_timestamp_oracle import __file__ as oracle_file
    files = [Path(__file__).resolve(), Path(oracle_file).resolve(), source, contract_path,
             ROOT / AUTHORITY["fixture"], library, *qualification_files]
    report.setdefault("inputs", {}).update({str(path): sha(path.read_bytes()) for path in files})
    before = dict(report["inputs"])
    require(all(sha(Path(path).read_bytes()) == value for path, value in before.items()),
            "qualification inputs changed before invocation")
    inputs = exercise(library, symbol, args.report.parent / (args.report.stem + "-work"), report)
    report["inputs"].update(inputs)
    require(all(sha(Path(path).read_bytes()) == value for path, value in report["inputs"].items()),
            "native, original or qualification inputs changed")
    if formal:
        require(recheck_inputs(report), "complete native build inputs changed")
    report["production_admission"] = formal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--development-library", type=Path)
    parser.add_argument("--development-symbol", default="f0")
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "report/work must be outside the checkout")
    require(not args.report.exists(), "preserve prior evidence; select a new report")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "codex.hia.objective-timestamp-abi.v1", "passed": False, "skipped": 0,
              "native_calls": 0, "production_admission": False, "native_abi_passed": False,
              "whole_objective_domain_qualified": False,
              "scope": "Existing pure UTC parser only; observation/deadline admission order, "
                       "trusted time, authentication and durable publication remain with their owners."}
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        save(args.report, (json.dumps(report, indent=2) + "\n").encode())
    print(json.dumps({key: report[key] for key in
                      ("passed", "skipped", "oracle_cases", "native_calls", "production_admission")}))


if __name__ == "__main__":
    main()
