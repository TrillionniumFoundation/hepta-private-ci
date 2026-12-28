#!/usr/bin/env python3
"""Exhaust all declared state pairs and verify the complete borrowed ABI."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import traceback

INVALID, SHORT, U64 = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
LIFECYCLE_EDGES = {
    (0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 9), (8, 9),
    (0, 8), (1, 8), (2, 8), (3, 8), (4, 8), (5, 8), (6, 8),
    (0, 7), (1, 7), (2, 7), (3, 7), (4, 7),
}
ITERATION_EDGES = {(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8)}


def require(value, message):
    if not value:
        raise AssertionError(message)


def frame(kind, prior, following, actor):
    return struct.pack('<6Q', 1, kind, prior, following, actor, 0)


def reference(kind, prior, following, actor):
    if kind == 0:
        if actor and following in {2, 5, 6, 7, 8}:
            return 1
        return 0 if (prior, following) in LIFECYCLE_EDGES else 2
    if kind == 1:
        if prior in {8, 9, 10, 11}:
            return 3
        return 0 if (prior, following) in ITERATION_EDGES or following in {9, 10, 11} else 4
    require(kind == 2, 'reference registry domain')
    if actor:
        return 5
    if prior == 2:
        return 6
    return 7 if prior == following else 0


class Probe:
    def __init__(self, path, symbol):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, capacity=16, workspace=0, fill=0xA5):
        buffers = [bytearray(GUARD + body + GUARD) for body in (
            source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace)]
        before = [bytes(body) for body in buffers]
        arrays = [(ctypes.c_ubyte * len(body)).from_buffer(body) for body in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p) for array in arrays]
        actual = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], workspace)
        require(actual == (len(expected) if isinstance(expected, bytes) else expected), 'exact native return')
        require(bytes(buffers[0]) == before[0], 'complete source and guards unchanged')
        require(bytes(buffers[2]) == before[2], 'complete unused workspace and guards unchanged')
        wanted = bytearray(before[1])
        if isinstance(expected, bytes):
            wanted[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == wanted, 'complete output, capacity tail and guards')
        return bytes(buffers[1][len(GUARD):len(GUARD) + 16]) if isinstance(expected, bytes) else actual


def cases():
    return [(kind, prior, following, actor)
        for kind, bound in enumerate((10, 12, 3))
        for prior in range(bound) for following in range(bound)
        for actor in ((0,) if kind == 1 else (0, 1))]


def malformed():
    original = frame(0, 0, 1, 0)
    values = [original[:length] for length in range(len(original))]
    values.extend((original + b'\0', original + b'\0' * 8))
    for offset, replacements in ((0, (0, 2, U64)), (8, (3, U64)),
            (16, (10, 1 << 63, U64)), (24, (10, 1 << 63, U64)),
            (32, (2, U64)), (40, (1, U64))):
        for replacement in replacements:
            raw = bytearray(original)
            struct.pack_into('<Q', raw, offset, replacement)
            values.append(bytes(raw))
    values.extend(frame(kind, prior, following, actor) for kind, prior, following, actor in (
        (1, 12, 0, 0), (1, 0, 12, 0), (1, U64, U64, 0), (1, 0, 1, 1),
        (2, 3, 0, 0), (2, 0, 3, 0), (2, U64, U64, 0)))
    return values


def run(args):
    report_path = args.report.resolve()
    require(not report_path.exists(), 'new independent native result')
    report = {'schema': 'codex.hia.artifact-lifecycle-abi.v1', 'passed': False,
        'whole_product_qualified': False, 'typed_rust_qualified': False,
        'complete_original_rust_oracle_executed': False,
        'reference': 'Independent explicit state-edge sets and original ordered error predicates.',
        'reference_cases': 0, 'native_calls': 0, 'malformed_cases': 0,
        'concurrent_calls': 0, 'failed': 0, 'skipped': 0}
    try:
        root = Path(__file__).resolve().parents[2]
        source = root / "hia/artifact_lifecycle.hepta"
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve()
            native_inputs(directory / "network_host.so", root / "hia/network_host.hepta",
                          args.build_profile, report)
            args.library = directory / "libcodex_hia_artifact_lifecycle.so"
            args.symbol = "codex_hia_artifact_lifecycle"
            component = json.loads((directory / "build.json").read_bytes())["modules"]["artifact_lifecycle"]
            require(component["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
                    and component["codex_link_abi"]["library_sha256"]
                    == hashlib.sha256(args.library.read_bytes()).hexdigest(),
                    "current Artifact source and linked library differ")
            report["production_admission"] = True
        else:
            report["production_admission"] = False
        source_before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (source, Path(__file__).resolve())}
        library = args.library.resolve()
        raw_library = library.read_bytes()
        report['library'] = {'path': str(library), 'bytes': len(raw_library), 'sha256': hashlib.sha256(raw_library).hexdigest()}
        probe, oracle, actual = Probe(library, args.symbol), bytearray(), bytearray()
        rows, statuses = cases(), {code: 0 for code in range(8)}
        for row in rows:
            status = reference(*row)
            statuses[status] += 1
            expected = struct.pack('<2Q', 1, status)
            oracle.extend(expected)
            for capacity, workspace, fill in ((16, 0, 0), (17, 0, 0xA5), (32, 19, 0xCC)):
                output = probe.call(frame(*row), expected, capacity, workspace, fill)
                report['native_calls'] += 1
                if capacity == 16:
                    actual.extend(output)
            report['reference_cases'] += 1
        for row in ((0, 0, 1, 0), (0, 9, 6, 1), (1, 8, 9, 0), (2, 2, 2, 1)):
            for capacity in range(16):
                probe.call(frame(*row), SHORT, capacity, 21)
                report['native_calls'] += 1
        for source in malformed():
            for capacity in (0, 16, 33):
                probe.call(source, INVALID, capacity, 17)
                report['native_calls'] += 1
            report['malformed_cases'] += 1
        work = [rows[index % len(rows)] for index in range(96)]
        def concurrent(row):
            return probe.call(frame(*row), struct.pack('<2Q', 1, reference(*row)), 35, 19)
        with ThreadPoolExecutor(max_workers=8) as executor:
            outputs = list(executor.map(concurrent, work))
        require(len(outputs) == len(work), 'all concurrent native invocations completed')
        report['native_calls'] += len(work)
        report['concurrent_calls'] = len(work)
        require(all(count > 0 for count in statuses.values()), 'every declared domain result observed')
        require(actual == oracle, 'all complete original-domain reply bytes match')
        require(library.read_bytes() == raw_library, 'native library unchanged')
        directory = report_path.parent / (report_path.stem + '-work')
        directory.mkdir()
        (directory / 'reference-output.bin').write_bytes(oracle)
        (directory / 'native-output.bin').write_bytes(actual)
        (directory / 'case-index.json').write_text(json.dumps(rows, indent=2) + '\n')
        require(all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest
                    for p, digest in source_before.items()), "Artifact source inputs changed")
        if args.library_dir is not None:
            require(recheck_inputs(report), "current native build inputs changed")
        report["source_and_library"] = source_before
        report.update(passed=True, status_counts=statuses,
            complete_reference_output_sha256=hashlib.sha256(oracle).hexdigest(),
            complete_native_output_sha256=hashlib.sha256(actual).hexdigest(),
            native_library_unchanged=True)
    except BaseException:
        report['failed'] += 1
        report['error'] = traceback.format_exc()
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    libraries = parser.add_mutually_exclusive_group(required=True)
    libraries.add_argument('--library', type=Path)
    libraries.add_argument('--library-dir', type=Path)
    parser.add_argument('--build-profile', default='current-locked')
    parser.add_argument('--symbol', default='codex_hia_artifact_lifecycle')
    parser.add_argument('--report', type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
