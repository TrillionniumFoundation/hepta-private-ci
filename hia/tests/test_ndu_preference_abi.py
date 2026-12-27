#!/usr/bin/env python3
"""Check the complete native preference loop against an exact rational model.

The model uses Fraction and Python's nearest-even round, independently of the
HIA quotient/remainder implementation. The original Rust state, digest, receipt
and error differential remains a separate required typed-consumer gate.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import struct
import sys
import time
import traceback

from ndu_abi_worker import run as run_module

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
ONE, LOW, HIGH, LIMIT, U64 = 1 << 32, 1 << 28, 1 << 30, 4096, (1 << 64) - 1
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
GUARD = bytes(range(1, 34))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frame(current, target, eta, revision=1):
    require(len(current) == len(target), "reference axis dimensions differ")
    return struct.pack("<4Q", 1, len(current), eta, revision) + b"".join(
        struct.pack("<qq", x, y) for x, y in zip(current, target, strict=True)
    )


def reference(current, target, eta, revision):
    n = len(current)
    values = list(current)
    initial = max(abs(x - y) for x, y in zip(values, target))
    if initial <= LIMIT:
        return struct.pack('<8Q', 1, n, 0, 0, initial, initial, initial, 0)
    records, maximum, total = [], initial, 0
    for iteration in range(1, 65):
        proposed = [x + round(Fraction((y - x) * eta, ONE)) for x, y in zip(values, target)]
        following = [min(ONE, max(-ONE, x)) for x in proposed]
        projected = sum(x != y for x, y in zip(proposed, following))
        residual = max(abs(x - y) for x, y in zip(following, target))
        if revision == U64:
            return struct.pack('<8Q', 1, n, 1, 0, 0, 0, 0, 0)
        revision += 1
        maximum = max(maximum, residual)
        total += projected
        records.append(struct.pack('<2Q', residual, projected)
                       + struct.pack('<' + 'q' * n, *following))
        values = following
        if residual <= LIMIT:
            return struct.pack('<8Q', 1, n, 0, iteration, initial, residual, maximum, total) + b''.join(records)
    return struct.pack('<8Q', 1, n, 2, 64, initial, residual, maximum, total)


def sizes(dimensions):
    stride = 16 + 8 * dimensions
    return 64 + 64 * stride, 8 * dimensions + 64 * stride


def cases():
    rows = []

    def add(label, current, target, eta, revision=1):
        rows.append((label, current, target, eta, revision))

    for eta in (LOW, LOW + 1, (LOW + HIGH) // 2, HIGH - 1, HIGH):
        for difference in (0, 1, 4095, 4096, 4097, 8192, ONE, 2 * ONE):
            for sign in (-1, 1):
                current, target = ((0, sign * difference) if difference <= ONE
                                   else (-sign * ONE, sign * ONE))
                add(f"boundary-{eta}-{difference}-{sign}", [current], [target], eta)
    add("positive-negative-half-even-quarter", [0] * 5, [4097, 2, 6, -2, -6], HIGH)
    add("positive-negative-half-even-sixteenth", [0] * 5, [ONE, 8, 24, -8, -24], LOW)
    for revision in (U64, U64 - 1, U64 - 2, U64 - 63, U64 - 64):
        for delta in (0, 4096, 4097, ONE):
            for eta in (LOW, HIGH):
                add(f"revision-{revision}-{delta}-{eta}", [0], [delta], eta, revision)
    for dimensions in (1, 2, 3, 16, 63, 64):
        current = [-ONE if axis % 2 == 0 else ONE for axis in range(dimensions)]
        target = [-value for value in current]
        add(f"extreme-dimensions-{dimensions}", current, target, HIGH)
        add(f"exhaust-dimensions-{dimensions}", current, target, LOW)
    # Derive the final accepted iteration from the independent model, keeping
    # success on step 64 and overflow on that same step distinct from exhaustion.
    lower, upper = LIMIT + 1, ONE
    while lower < upper:
        middle = (lower + upper) // 2
        reply = reference([0], [middle], LOW, 1)
        status, steps = struct.unpack_from("<2Q", reply, 16)
        if status == 0 and steps < 64:
            lower = middle + 1
        else:
            upper = middle
    boundary = lower
    require(struct.unpack_from("<2Q", reference([0], [boundary], LOW, 1), 16)
            == (0, 64), "rational corpus lacks exact step-64 convergence")
    for sign in (-1, 1):
        for revision in (1, U64 - 64, U64 - 63):
            add(f"step-64-{sign}-{revision}", [0], [sign * boundary], LOW, revision)
    rng = random.Random(0x48494150524546)
    for index in range(256):
        dimensions = rng.choice((1, 2, 3, 8, 16, 32, 64))
        current = [rng.randint(-ONE, ONE) for _ in range(dimensions)]
        target = [rng.randint(-ONE, ONE) for _ in range(dimensions)]
        eta = rng.choice((LOW, HIGH, rng.randint(LOW, HIGH)))
        revision = rng.choice((1, 17, U64 - rng.randint(0, 64)))
        add(f"random-{index}", current, target, eta, revision)
    require(len({row[0] for row in rows}) == len(rows), "duplicate rational corpus label")
    return rows


def malformed_cases():
    sample = frame([0], [4097], HIGH)
    rows = [(f"truncated-{length}", sample[:length]) for length in range(len(sample))]
    rows.append(("trailing-input-byte", sample + b"\0"))
    rows.append(("trailing-input-word", sample + b"\0" * 8))
    for offset, values in (
        (0, (0, 2, U64)),
        (8, (0, 65, U64)),
        (16, (0, LOW - 1, HIGH + 1, U64)),
        (24, (0,)),
        (32, (ONE + 1, (-ONE - 1) & U64, 1 << 63)),
        (40, (ONE + 1, (-ONE - 1) & U64, (1 << 63) - 1)),
    ):
        for value in values:
            raw = bytearray(sample)
            struct.pack_into("<Q", raw, offset, value)
            rows.append((f"invalid-{offset}-{value}", bytes(raw)))
    # Late axis validation still precedes every output/workspace write.
    sample = frame([0] * 64, [4097] * 64, HIGH)
    for offset in (32 + 63 * 16, 40 + 63 * 16):
        raw = bytearray(sample)
        struct.pack_into("<q", raw, offset, -ONE - 1)
        rows.append((f"invalid-final-axis-{offset}", bytes(raw)))
    return rows


class Probe:
    def __init__(self, library, symbol):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, capacity, work_size, fill=0xA5):
        code = len(expected) if isinstance(expected, bytes) else expected
        buffers = [bytearray(GUARD + body + GUARD) for body in (
            source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * work_size
        )]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p)
                    for array in arrays]
        actual = self.function(pointers[0], len(source), pointers[1], capacity,
                               pointers[2], work_size)
        require(actual == code, f"native preference returned {actual}, expected {code}")
        require(bytes(buffers[0]) == before[0], "native preference changed input or guards")
        wanted = bytearray(before[1])
        if isinstance(expected, bytes):
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == wanted, "native preference output, trace, tail or guard differs")
        if code in (INVALID, SHORT):
            require(bytes(buffers[2]) == before[2], "native preference wrote workspace on refusal")
        else:
            dimensions = struct.unpack_from("<Q", source, 8)[0]
            _, admitted_workspace = sizes(dimensions)
            require(buffers[2][:len(GUARD)] == before[2][:len(GUARD)]
                    and buffers[2][len(GUARD) + admitted_workspace:]
                    == before[2][len(GUARD) + admitted_workspace:],
                    "native preference changed workspace guard or capacity tail")
        return bytes(buffers[1][len(GUARD):len(GUARD) + code]) if isinstance(expected, bytes) else code


def run_rational(args):
    started = time.monotonic()
    report_path = args.report.resolve()
    require(not report_path.exists(), "preference ABI report already exists")
    work = report_path.parent / (report_path.stem + "-work")
    work.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "codex.hia.ndu-preference-abi.v1", "reference_mode": "rational", "passed": False,
        "production_admission": False, "whole_product_qualified": False,
        "typed_Rust_consumer_qualified": False, "original_Rust_differential_executed": False,
        "reference": "Independent Fraction and nearest-even complete bounded iteration.",
        "reference_cases": 0, "native_calls": 0, "malformed_cases": 0,
        "concurrent_calls": 0, "failed": 0, "skipped": 0,
    }
    bound = {}
    complete_build_admitted = False
    error = None
    try:
        source = ROOT / "hia/ndu_preference.hepta"
        contract_path = ROOT / "hia/ndu_preference.buffer_contract.json"
        contract = json.loads(contract_path.read_bytes())
        require(contract["source_sha256"] == sha(source)
                and contract["source_bytes"] == source.stat().st_size
                and contract["abi"] == "borrowed-buffers-u32-v1",
                "preference buffer contract differs from actual source")
        paths = [source, contract_path, Path(__file__).resolve(),
                 ROOT / "codex-rs/utils/hia-native/src/ndu_preference.rs",
                 ROOT / "codex-rs/utils/hia-native/src/borrowed.rs"]
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                          args.build_profile, report)
            library = directory / "libcodex_hia_ndu_preference.so"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["ndu_preference"]
            require(component["source_sha256"] == sha(source)
                    and component["codex_link_abi"]["library_sha256"] == sha(library),
                    "preference source or namespaced library differs from complete build")
            symbol = "codex_hia_ndu_preference"
            paths.extend((ROOT / "hia/tests/test_network_host_abi.py",
                          ROOT / "hia/tests/toolchain_identity.py"))
            complete_build_admitted = True
        else:
            library, symbol = args.development_library.resolve(), args.development_symbol
            report["development_scope"] = "Isolated numerical ABI only; full Rust/product gates remain separate."
        paths.append(library)
        bound = {str(path): sha(path) for path in paths}
        report["source_and_library"] = bound
        rows = cases()
        reference_rows = [(label, frame(current, target, eta, revision),
                           reference(current, target, eta, revision), len(current))
                          for label, current, target, eta, revision in rows]
        probe = Probe(library, symbol)
        input_path, reference_path, actual_path = (
            work / "reference-input.bin", work / "rational-reference-output.bin",
            work / "native-output.bin"
        )
        index_rows = []
        with input_path.open("xb") as incoming, reference_path.open("xb") as expected_file, \
                actual_path.open("xb") as actual_file:
            for index, (label, raw, expected, dimensions) in enumerate(reference_rows):
                report["current_case"] = label
                capacity, workspace = sizes(dimensions)
                index_rows.append({"label": label, "source_sha256": hashlib.sha256(raw).hexdigest(),
                                   "source_offset": incoming.tell(), "source_bytes": len(raw),
                                   "response_offset": expected_file.tell(), "response_bytes": len(expected),
                                   "status": struct.unpack_from("<Q", expected, 16)[0],
                                   "iterations": struct.unpack_from("<Q", expected, 24)[0]})
                incoming.write(struct.pack("<Q", len(raw)) + raw)
                expected_file.write(struct.pack("<Q", len(expected)) + expected)
                actual = probe.call(raw, expected, capacity, workspace, 0)
                actual_file.write(struct.pack("<Q", len(actual)) + actual)
                report["native_calls"] += 1
                for fill in (0xA5, 0xFF):
                    probe.call(raw, expected, capacity + 17, workspace + 17, fill)
                    report["native_calls"] += 1
                report["reference_cases"] += 1
        report.pop("current_case", None)
        require(sha(reference_path) == sha(actual_path), "complete native/rational output stream differs")
        index_path = work / "reference-index.json"
        index_path.write_text(json.dumps(index_rows, indent=2, sort_keys=True) + "\n")
        for dimensions in (1, 64):
            raw = frame([0] * dimensions, [4097] * dimensions, HIGH)
            capacity, workspace = sizes(dimensions)
            for count in (0, 1, 63, capacity - 1):
                probe.call(raw, SHORT, count, workspace)
                report["native_calls"] += 1
            for count in (0, 1, workspace - 1):
                probe.call(raw, SHORT, capacity, count)
                report["native_calls"] += 1
            # The full capacity contract still applies to a no-op result.
            raw = frame([0] * dimensions, [0] * dimensions, LOW, U64)
            probe.call(raw, SHORT, capacity - 1, workspace)
            probe.call(raw, SHORT, capacity, workspace - 1)
            report["native_calls"] += 2
        malformed = malformed_cases()
        for label, raw in malformed:
            report["current_case"] = label
            for capacity, workspace in ((0, 0), sizes(64)):
                probe.call(raw, INVALID, capacity, workspace)
                report["native_calls"] += 1
        report.pop("current_case", None)
        report["malformed_cases"] = len(malformed)
        parallel = [row for row in reference_rows
                    if struct.unpack_from("<Q", row[2], 16)[0] == 0
                    and struct.unpack_from("<Q", row[2], 24)[0] > 0]
        require(len(parallel) >= 64, "insufficient actual arithmetic concurrency cases")
        selection = [parallel[index * (len(parallel) - 1) // 63] for index in range(64)]
        require(len({row[0] for row in selection}) == 64, "duplicate concurrent reference case")

        def concurrent(row):
            label, raw, expected, dimensions = row
            capacity, workspace = sizes(dimensions)
            probe.call(raw, expected, capacity + 17, workspace + 17, 0x5A)
            return label

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(concurrent, selection))
        require(outcomes == [row[0] for row in selection], "concurrent arithmetic selection differs")
        report["concurrent_cases"] = outcomes
        report["concurrent_calls"] = 64
        report["native_calls"] += 64
        report["status_counts"] = {str(status): sum(row["status"] == status for row in index_rows)
                                   for status in (0, 1, 2)}
        require(all(report["status_counts"].values()), "convergence/arithmetic/exhaustion coverage missing")
        report["evidence_files"] = [{"path": str(path), "bytes": path.stat().st_size, "sha256": sha(path)}
                                    for path in (input_path, reference_path, actual_path, index_path)]
    except BaseException:
        error = traceback.format_exc()
    finally:
        postflight_errors = []
        for path, expected_sha in bound.items():
            try:
                require(sha(path) == expected_sha, "retained input changed: " + path)
            except BaseException:
                postflight_errors.append(traceback.format_exc())
        if complete_build_admitted:
            try:
                require(recheck_inputs(report), "complete native build inputs changed")
            except BaseException:
                postflight_errors.append(traceback.format_exc())
        if error is not None:
            report["error"] = error
        report["postflight_errors"] = postflight_errors
        report["passed"] = error is None and not postflight_errors
        report["production_admission"] = report["passed"] and complete_build_admitted
        report["failed"] = 0 if report["passed"] else 1
        report["elapsed_seconds"] = time.monotonic() - started
        with report_path.open("x") as output:
            output.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1



QUALIFICATION_PATHS = ('codex-rs/hepta-ndu/src/preference.rs', 'codex-rs/hepta-ndu/src/preference_tests.rs', 'codex-rs/hepta-ndu/src/preference_native.rs', 'codex-rs/hepta-ndu/src/preference_native_tests.rs', 'codex-rs/utils/hia-native/src/ndu_preference.rs', 'hia/tests/test_ndu_preference_abi.py', 'codex-rs/hepta-ndu/src/fixed.rs', 'codex-rs/hepta-ndu/src/preference_native_differential_tests.rs', 'hia/tests/fixtures/rewrite_ndu_original/preference.rs.txt', 'hia/tests/fixtures/rewrite_ndu_original/fixed.rs.txt', 'hia/tests/fixtures/rewrite_ndu_original/preference_tests.rs.txt', 'codex-rs/hepta-ndu/src/preference_receipts.rs', 'codex-rs/hepta-ndu/src/protocol.rs', 'codex-rs/hepta-ndu/src/protocol_tests.rs', 'codex-rs/hepta-ndu/src/lib.rs', 'codex-rs/hepta-ndu/tests/public_api_compat.rs', 'codex-rs/hepta-ndu/tests/preference_context.rs')


def run(args):
    if getattr(args, "reference_mode", "original-rust") == "rational":
        return run_rational(args)
    return run_module('ndu_preference', args, QUALIFICATION_PATHS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--development-library", type=Path)
    parser.add_argument("--development-symbol", default="f0")
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--original-report", type=Path)
    parser.add_argument("--original-report-sha256")
    parser.add_argument("--candidate-identity", type=Path)
    parser.add_argument("--candidate-identity-sha256")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--reference-mode", choices=("original-rust", "rational"),
                        default="original-rust",
                        help="Original Rust is the production ABI gate; rational runs the retained exact-arithmetic corpus.")
    args = parser.parse_args()
    if args.reference_mode == "original-rust":
        for field in ("original_report", "original_report_sha256",
                      "candidate_identity", "candidate_identity_sha256"):
            if getattr(args, field) is None:
                parser.error("--" + field.replace("_", "-") + " is required for the original Rust gate")
    raise SystemExit(run(args))
