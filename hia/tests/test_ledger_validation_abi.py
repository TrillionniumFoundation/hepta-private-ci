"""Compare the native borrowed ABI with independently compiled original Rust bodies."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import traceback

INVALID, SHORT, U64 = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))


def require(value, message):
    if not value:
        raise AssertionError(message)


def encode(words):
    return struct.pack(f"<{len(words)}Q", *words)


def cases():
    rows = []
    times = (0, 1, 2, (1 << 63) - 1, 1 << 63, U64)
    for epoch, terminality, flags, timestamps in itertools.product((0, 1, U64), range(3), itertools.product((0, 1), repeat=5), itertools.product(times, repeat=3)):
        rows.append([1, 0, epoch, terminality, *flags, *timestamps])
    vectors = ([], [0], [1], [2], [0, 1], [1, 0])
    for count, legal, selected, delivered, assignment, delivery, exposed, published in itertools.product(range(4), vectors, vectors, vectors, (0, 1 << 32), (0, 1 << 32), (0, 1), (0, 1)):
        rows.append([1, 1, count, len(legal), len(selected), len(delivered), assignment, delivery, exposed, published, *legal, *selected, *delivered])
    for count in (0, 1, 16, 17, 511, 512, 513):
        for selected_count in (0, 1, 16, 17, 512):
            for delivered_count in (0, 1, 16, 17, 512):
                legal = list(range(min(count, 512)))
                selected = list(range(selected_count))
                delivered = list(range(delivered_count))
                rows.append([1, 1, count, len(legal), len(selected), len(delivered), 1, 1, int(bool(delivered)), int(bool(delivered)), *legal, *selected, *delivered])
    for index in (0, 1, 15, 16, 255, 256, 511, 512, (1 << 32) - 1):
        for location in range(3):
            vectors = [[0], [0], [0]]
            vectors[location] = [index]
            for assignment, delivery in itertools.product((0, 1), repeat=2):
                rows.append([1, 1, 512, 1, 1, 1, assignment, delivery, 1, 1, *sum(vectors, [])])
    rng = random.Random(0x4C4544474552)
    extremes = (-(1 << 63), -(1 << 63) + 1, -1, 0, 1, (1 << 63) - 2, (1 << 63) - 1)
    for count in (0, 1, 2, 3, 15, 16, 255, 256):
        samples = [[value] * count for value in extremes]
        samples += [[rng.choice(extremes) for _ in range(count)] for _ in range(64)]
        samples += [[(-1 if i % 2 else 1) * ((1 << 63) - 1) for i in range(count)]]
        for credits in samples:
            residual = rng.choice(extremes)
            total = sum(credits) + residual
            expected = total if -(1 << 63) <= total < (1 << 63) else 0
            for terminal in (expected, expected ^ 1):
                rows.append([1, 2, count, residual & U64, terminal & U64, 0, *(value & U64 for value in credits)])
    for credits, residual, terminal in [([-(1 << 63), -(1 << 63)], 0, 0), ([(1 << 63) - 1, (1 << 63) - 1, 2], 0, 0), ([1, -1], -(1 << 63), -(1 << 63)), ([U64 >> 1, -(U64 >> 1)], 0, 0)]:
        rows.append([1, 2, len(credits), residual & U64, terminal & U64, 0, *(v & U64 for v in credits)])
    return rows


class Probe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, capacity=16, workspace=0, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in (source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace)]
        before = [bytes(body) for body in buffers]
        arrays = [(ctypes.c_ubyte * len(body)).from_buffer(body) for body in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        result = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], workspace)
        require(result == (len(expected) if isinstance(expected, bytes) else expected), "exact native return")
        require(bytes(buffers[0]) == before[0], "complete source and guards unchanged")
        require(bytes(buffers[2]) == before[2], "complete workspace and guards unchanged")
        desired = bytearray(before[1])
        if isinstance(expected, bytes):
            desired[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == desired, "complete reply, output tail and guards")
        return bytes(buffers[1][len(GUARD):len(GUARD) + 16]) if isinstance(expected, bytes) else result


def malformed():
    originals = ([1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0], [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0], [1, 2, 1, 0, 0, 0, 0])
    values = []
    for words in originals:
        raw = encode(words)
        values.extend(raw[:length] for length in range(len(raw)))
        values.extend((raw + b"\0", raw + b"\0" * 8))
        for index, replacements in [(0, (0, 2, U64)), (1, (3, U64))]:
            for value in replacements:
                changed = words.copy(); changed[index] = value
                values.append(encode(changed))
    for index in range(3, 9):
        for value in ((3, U64) if index == 3 else (2, U64)):
            words = list(originals[0]); words[index] = value
            values.append(encode(words))
    for index in (3, 4, 5):
        for value in (513, 1 << 63, U64):
            words = list(originals[1]); words[index] = value
            values.append(encode(words))
    for index in (8, 9):
        for value in (2, U64):
            words = list(originals[1]); words[index] = value
            values.append(encode(words))
    for index, replacements in [(2, (257, 1 << 63, U64)), (5, (1, U64))]:
        for value in replacements:
            words = list(originals[2]); words[index] = value
            values.append(encode(words))
    return values


def prepare(directory):
    directory.mkdir()
    rows = cases()
    inputs = ("\n".join(" ".join(str(value) for value in row) for row in rows) + "\n").encode()
    (directory / "original-reference-input.txt.gz").write_bytes(gzip.compress(inputs, mtime=0))
    manifest = {"cases": len(rows), "input_bytes": len(inputs), "input_sha256": hashlib.sha256(inputs).hexdigest(),
        "packed_input_sha256": hashlib.sha256((directory / "original-reference-input.txt.gz").read_bytes()).hexdigest(),
        "domains": {str(kind): sum(row[1] == kind for row in rows) for kind in range(3)},
        "test_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (directory / "case-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


def run(args):
    require(not args.report.exists(), "new independent actual execution receipt")
    report = {"schema": "codex.hia.ledger-validation-abi.v1", "passed": False,
        "whole_product_qualified": False, "typed_owner_qualified": False,
        "full_original_crate_executed": False, "skipped": 0, "failed": 0,
        "reference_cases": 0, "native_calls": 0, "malformed_cases": 0,
        "reference_scope": "Exact original retrieval/outcome bodies and original credit-conservation suffix, compiled as projected Rust inputs at O0/O3."}
    try:
        root = Path(__file__).resolve().parents[2]
        source = root / "hia/ledger_validation.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", root / "hia/network_host.hepta",
                          args.build_profile, report)
            args.library = directory / "libcodex_hia_ledger_validation.so"
            args.symbol = "codex_hia_ledger_validation"
            build = json.loads((directory / "build.json").read_bytes())
            component = build["modules"]["ledger_validation"]
            require(component["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
                    and component["codex_link_abi"]["library_sha256"]
                    == hashlib.sha256(args.library.read_bytes()).hexdigest(),
                    "current Ledger source and linked library differ")
            report["production_admission"] = True
        else:
            report["production_admission"] = False
        bound = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (
            source, Path(__file__).resolve(),
            Path(__file__).parent / "ledger_validation_original.py",
            Path(__file__).parent / "fixtures/ledger_validation_original_predicates.rs.txt",
        )}
        from ledger_validation_original import prepare_reference
        prepare_reference(args, prepare)
        manifest = json.loads((args.cases / "case-manifest.json").read_bytes())
        require(manifest["test_source_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "test source changed after case preparation")
        inputs = gzip.decompress((args.cases / "original-reference-input.txt.gz").read_bytes())
        require(hashlib.sha256(inputs).hexdigest() == manifest["input_sha256"], "original oracle input digest")
        rows = cases()
        actual_input = ("\n".join(" ".join(str(value) for value in row) for row in rows) + "\n").encode()
        require(inputs == actual_input and len(rows) == manifest["cases"], "complete exact input sequence")
        reference = json.loads(args.reference_receipt.read_bytes())
        require(reference["passed"] is True and reference["input_sha256"] == manifest["input_sha256"]
                and reference["source_commit"] == "a2d84a2d4cb3a6fdff163596deeb2b73ac7a8ea9"
                and reference["original_ledger_sha256"] == "391374c52e45a583347225ac2aa690d4a6f99f90e158f7c71a0f2e0b0c13410f"
                and reference["exact_predicate_bodies"] is True and reference["postflight_errors"] == [], "actual unchanged original Rust execution")
        outputs = []
        for level, path in [(0, args.reference_O0), (3, args.reference_O3)]:
            raw = path.read_bytes()
            result = reference["executions"][str(level)]
            require(result["exit_code"] == 0 and result["compiled_exit_code"] == 0
                    and result["output_sha256"] == hashlib.sha256(raw).hexdigest()
                    and result["output_bytes"] == len(raw), "actual Rust output binding")
            values = [int(line) for line in raw.decode().splitlines()]
            require(len(values) == len(rows) and all(0 <= value <= 10 for value in values), "all reference results")
            outputs.append(values)
        require(outputs[0] == outputs[1], "original Rust O0/O3 results differ")
        library = args.library.resolve()
        before = library.read_bytes()
        report["library"] = {"path": str(library), "bytes": len(before), "sha256": hashlib.sha256(before).hexdigest()}
        report["reference_receipt_sha256"] = hashlib.sha256(args.reference_receipt.read_bytes()).hexdigest()
        report["case_manifest"] = manifest
        probe = Probe(library, args.symbol)
        counts = {status: 0 for status in range(11)}
        first = {}
        wanted, actual = bytearray(), bytearray()
        for index, (words, status) in enumerate(zip(rows, outputs[0])):
            counts[status] += 1
            first.setdefault(status, words)
            expected = struct.pack("<2Q", 1, status)
            wanted.extend(expected)
            frame = encode(words)
            for capacity, workspace, fill in ((16, 0, 0), (17, 0, 0xA5), (41, 19, 0xCC)):
                try:
                    result = probe.call(frame, expected, capacity, workspace, fill)
                except BaseException:
                    report["failing_case"] = {"index": index, "words": words, "expected_status": status}
                    raise
                report["native_calls"] += 1
                if capacity == 16:
                    actual.extend(result)
            report["reference_cases"] += 1
        for words in first.values():
            for capacity in range(16):
                probe.call(encode(words), SHORT, capacity, 21)
                report["native_calls"] += 1
        for invalid in malformed():
            for capacity in (0, 16, 33):
                probe.call(invalid, INVALID, capacity, 17)
                report["native_calls"] += 1
            report["malformed_cases"] += 1
        work = [(rows[index * 577 % len(rows)], outputs[0][index * 577 % len(rows)]) for index in range(128)]
        def concurrent(item):
            words, status = item
            return probe.call(encode(words), struct.pack("<2Q", 1, status), 35, 19)
        with ThreadPoolExecutor(max_workers=8) as executor:
            completed = list(executor.map(concurrent, work))
        require(len(completed) == 128, "complete concurrent invocations")
        report["native_calls"] += len(completed)
        report["concurrent_calls"] = len(completed)
        require(all(count > 0 for count in counts.values()), "every original error and success observed")
        require(wanted == actual and library.read_bytes() == before, "complete output equality and original native image")
        (args.report.parent / "ledger-reference-output.bin").open("xb").write(wanted)
        (args.report.parent / "ledger-native-output.bin").open("xb").write(actual)
        require(all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest
                    for p, digest in bound.items()), "Ledger source/reference inputs changed")
        if args.library_dir is not None:
            require(recheck_inputs(report), "current native build inputs changed")
        report["source_and_reference"] = bound
        report.update(passed=True, status_counts=counts, source_and_workspace_unchanged=True,
            guards_and_output_tails_unchanged=True, native_library_unchanged=True,
            complete_output_sha256=hashlib.sha256(actual).hexdigest())
    except BaseException:
        report["failed"] += 1
        report["error"] = traceback.format_exc()
    args.report.open("x").write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-cases", type=Path)
    parser.add_argument("--cases", type=Path)
    libraries = parser.add_mutually_exclusive_group()
    libraries.add_argument("--library", type=Path)
    libraries.add_argument("--library-dir", type=Path)
    parser.add_argument("--symbol", default="codex_hia_ledger_validation")
    parser.add_argument("--build-profile", default="current-locked")
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--reference-O0", type=Path)
    parser.add_argument("--reference-O3", type=Path)
    parser.add_argument("--reference-receipt", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.prepare_cases:
        prepare(args.prepare_cases)
    else:
        if args.report is None or (args.library is None and args.library_dir is None):
            parser.error("execution requires a native library or current bundle and a report")
        raise SystemExit(run(args))
