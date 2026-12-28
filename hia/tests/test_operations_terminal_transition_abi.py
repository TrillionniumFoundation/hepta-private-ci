#!/usr/bin/env python3
"""Qualify the terminal reducer's borrowed-buffer contract on actual native bytes.

The byte model is transparent and source-bound. Equivalence to the retained
original Rust expressions is additionally checked by the owner's native tests
using the real DurableOperationRecord, Generation, Digest32 and StableId types.
"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import threading

import operations_terminal_transition_vectors as vectors

ROOT = Path(__file__).resolve().parents[2]
GUARD = bytes(range(1, 34))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class NativeProbe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_operations_terminal_transition
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, case):
        label, raw, capacity, workspace = case
        expected_return, payload = vectors.expected(raw, capacity)
        buffers = [bytearray(GUARD + value + GUARD)
                   for value in (raw, b"\xa5" * capacity, workspace)]
        before = tuple(bytes(value) for value in buffers)
        views = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in views]
        returned = self.function(pointers[0], len(raw), pointers[1], capacity,
                                 pointers[2], len(workspace))
        expected_output = bytearray(before[1])
        expected_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label] += 1
            self.counts["accepted" if returned == vectors.REPLY_BYTES else "refused"] += 1
        require(returned == expected_return and buffers[0] == before[0]
                and buffers[1] == expected_output and buffers[2] == before[2],
                json.dumps(dict(label=label, request_hex=raw.hex(), capacity=capacity,
                                expected_return=expected_return, returned=returned,
                                expected_output=bytes(expected_output).hex(),
                                actual_output=bytes(buffers[1]).hex(),
                                source_unchanged=buffers[0] == before[0],
                                workspace_unchanged=buffers[2] == before[2])))


def verify(args, report):
    source = ROOT / "hia/operations_terminal_transition.hepta"
    contract_path = ROOT / "hia/operations_terminal_transition.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.operations-terminal-transition-buffer-contract.v1"
            and contract["source_sha256"] == digest(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size,
            "terminal source and contract differ")
    fixture_path = ROOT / contract["original_fixture"]["path"]
    fixture_raw = fixture_path.read_bytes()
    require(digest(fixture_raw) == contract["original_fixture"]["sha256"],
            "original terminal source fixture differs")
    fixture = json.loads(fixture_raw)
    require(fixture["revision"] == "2f52184ee0493e557503c07022bb19f7f2ac66a4",
            "original source revision differs")
    for name, row in fixture["files"].items():
        raw = row["content"].encode()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == row["git_blob"] and digest(raw) == row["sha256"]
                and len(raw) == row["bytes"], "original source fixture changed: " + name)

    for name, expected_hash in contract["qualification_inputs"].items():
        require(digest((ROOT / name).read_bytes()) == expected_hash,
                "terminal qualification source differs: " + name)

    from test_network_host_abi import native_inputs, recheck_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    library = directory / "libcodex_hia_operations_terminal_transition.so"
    require(str(library) in report["inputs"], "native terminal library not admitted")
    for path in (Path(__file__).resolve(), Path(vectors.__file__).resolve(), source,
                 contract_path, fixture_path, ROOT / "codex-rs/Cargo.lock",
                 ROOT / "codex-rs/hepta-operations/src/durable_store.rs",
                 ROOT / "codex-rs/hepta-operations/src/terminal_transition.rs",
                 ROOT / "codex-rs/hepta-operations/src/terminal_transition_oracle.rs",
                 ROOT / "codex-rs/hepta-operations/src/terminal_transition_native.rs",
                 ROOT / "codex-rs/utils/hia-native/src/terminal_transition.rs"):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == value for path, value in before.items()),
            "qualification input changed before execution")
    corpus = list(vectors.cases())
    require(corpus, "empty terminal ABI corpus")
    report["finite_corpus_size"] = len(corpus)
    probe = NativeProbe(library)
    try:
        for case in corpus:
            probe.call(case)
        concurrent = [("concurrent", *case[1:]) for case in corpus[:256]]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(probe.call, concurrent))
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(report["native_calls"] == len(corpus) + len(concurrent),
            "incomplete terminal ABI execution")
    require(all(digest(Path(path).read_bytes()) == value for path, value in before.items()),
            "qualification input changed during execution")
    require(recheck_inputs(report), "native build input changed")
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents, "report must be outside the checkout")
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.operations-terminal-transition-abi.v1",
                  passed=False, skipped=0, native_calls=0, native_abi_passed=False,
                  original_rust_execution_in_this_gate=False,
                  whole_operations_store_migrated=False,
                  scope="Two pure terminal decisions, complete receipt tuple bytes, checked u64 "
                        "counters, refusal precedence, unaligned borrowed buffers, output guards "
                        "and workspace immutability. Original Rust differential and SQLite "
                        "transaction rollback are separate current-owner test obligations.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "skipped", "native_calls")}))


if __name__ == "__main__":
    main()
