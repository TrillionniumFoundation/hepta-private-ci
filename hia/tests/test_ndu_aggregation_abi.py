#!/usr/bin/env python3
"""Native aggregation reducer against arbitrary-precision signed arithmetic."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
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

LOW, HIGH, U64 = -(1 << 63), (1 << 63) - 1, (1 << 64) - 1
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MAX_SLOTS, MAX_UPDATES = 80, 32768
GUARD = bytes(range(1, 34))


def require(value, message):
    if not value:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frame(slots, updates):
    return struct.pack('<4Q', 1, len(slots), len(updates), 0) + b''.join(
        struct.pack('<QQq', operator, present, value) for operator, present, value in slots
    ) + b''.join(struct.pack('<Qq', slot, value) for slot, value in updates)


def reference(slots, updates):
    states = [(bool(present), value) for _, present, value in slots]
    status, applied, failed_slot = 0, len(updates), U64
    for index, (slot, incoming) in enumerate(updates):
        operator = slots[slot][0]
        present, current = states[slot]
        if not present:
            following = incoming
        elif operator == 1:
            following = current + incoming
            if not LOW <= following <= HIGH:
                status, applied, failed_slot = 1, index, slot
                break
        elif operator == 2:
            following = max(current, incoming)
        elif operator == 3:
            following = min(current, incoming)
        else:
            require(operator == 4, 'reference aggregation operator')
            if current != incoming:
                status, applied, failed_slot = 2, index, slot
                break
            following = current
        states[slot] = (True, following)
    state_bytes = b''.join(struct.pack('<Qq', present, value) for present, value in states)
    header = struct.pack('<6Q', 1, len(slots), status, applied, failed_slot, 0)
    return header + state_bytes, state_bytes


class Probe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64

    def call(self, source, expected, expected_workspace, capacity, workspace, fill=0xA5):
        code = len(expected) if isinstance(expected, bytes) else expected
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace)]
        before = [bytes(value) for value in buffers]
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        actual = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], workspace)
        require(actual == code, f'native return {actual}, expected {code}')
        require(bytes(buffers[0]) == before[0], 'input or input guards changed')
        wanted_output, wanted_workspace = bytearray(before[1]), bytearray(before[2])
        if isinstance(expected, bytes):
            wanted_output[len(GUARD):len(GUARD) + len(expected)] = expected
            wanted_workspace[len(GUARD):len(GUARD) + len(expected_workspace)] = expected_workspace
        require(buffers[1] == wanted_output, 'complete output, capacity tail or guards differ')
        require(buffers[2] == wanted_workspace, 'complete workspace, capacity tail or guards differ')
        return bytes(buffers[1][len(GUARD):len(GUARD) + code]) if isinstance(expected, bytes) else code


def corpus():
    rows = [('empty', [], [])]
    values = [LOW, LOW + 1, -1, 0, 1, HIGH - 1, HIGH]
    for operator in range(1, 5):
        for current in values:
            for incoming in values:
                rows.append((f'pair-{operator}-{current}-{incoming}', [(operator, 1, current)], [(0, incoming)]))
        for incoming in values:
            rows.append((f'vacant-{operator}-{incoming}', [(operator, 0, 0)], [(0, incoming)]))
    rows.extend([
        ('positive-prefix-overflow', [(1, 1, HIGH)], [(0, 1), (0, -1)]),
        ('positive-valid-cancellation-order', [(1, 1, HIGH)], [(0, -1), (0, 1)]),
        ('negative-prefix-overflow', [(1, 1, LOW)], [(0, -1), (0, 1)]),
        ('negative-valid-cancellation-order', [(1, 1, LOW)], [(0, 1), (0, -1)]),
        ('mixed-conflict-first', [(1, 1, HIGH), (4, 1, 17)], [(1, 18), (0, 1)]),
        ('mixed-overflow-first', [(1, 1, HIGH), (4, 1, 17)], [(0, 1), (1, 18)]),
        ('complete-accepted-prefix', [(1, 0, 0), (4, 0, 0), (2, 1, LOW), (3, 1, HIGH)],
         [(0, 1), (1, 17), (2, HIGH), (3, LOW), (1, 17), (0, -1), (1, 18)]),
    ])
    for n in (1, 2, 8, 32, 79, 80):
        slots = [(1 + index % 4, 0, 0) for index in range(n)]
        updates = [(index, LOW if index % 2 else HIGH) for index in range(n)]
        rows.append((f'dimensions-{n}', slots, updates))
        rows.append((f'no-updates-{n}', slots, []))
    rng = random.Random(0x484941414747)
    for index in range(512):
        n = rng.choice((1, 2, 3, 8, 16, 32, 80))
        slots = []
        for _ in range(n):
            operator, present = rng.randint(1, 4), rng.randint(0, 1)
            current = rng.choice(values + [rng.randint(LOW, HIGH)]) if present else 0
            slots.append((operator, present, current))
        updates = [(rng.randrange(n), rng.choice(values + [rng.randint(LOW, HIGH)]))
                   for _ in range(rng.choice((0, 1, 2, 7, 32, 128)))]
        rows.append((f'random-{index}', slots, updates))
    slots = [(1 + i % 4, 0, 0) for i in range(MAX_SLOTS)]
    updates = [(i % MAX_SLOTS, 7 if i % 4 == 3 else (i % 31) - 15) for i in range(MAX_UPDATES)]
    rows.append(('maximum-extent-and-every-accepted-update', slots, updates))
    rows.append(('maximum-extent-last-update-overflow', [(1, 1, HIGH)],
                 [(0, 0)] * (MAX_UPDATES - 1) + [(0, 1)]))
    require(len({row[0] for row in rows}) == len(rows), 'unique aggregation corpus labels')
    return rows


def malformed():
    sample = frame([(1, 0, 0), (4, 1, 17)], [(0, 1), (1, 17)])
    rows = [(f'truncated-{i}', sample[:i]) for i in range(len(sample))]
    rows += [('trailing-byte', sample + b'\0'), ('trailing-word', sample + b'\0' * 8)]
    for offset, values in (
        (0, (0, 2, U64)), (8, (MAX_SLOTS + 1, U64)),
        (16, (MAX_UPDATES + 1, U64)), (24, (1, U64)),
        (32, (0, 5, U64)), (40, (2, U64)), (48, (1, 1 << 63, U64)),
        (80, (2, U64)),
    ):
        for value in values:
            data = bytearray(sample)
            struct.pack_into('<Q', data, offset, value)
            rows.append((f'bad-word-{offset}-{value}', bytes(data)))
    rows.append(('empty-slots-with-update', frame([], [(0, 1)])))
    return rows


def run_rational(args):
    started = time.monotonic()
    report_path = args.report.resolve()
    require(not report_path.exists(), 'new aggregation result required')
    report = {'schema': 'codex.hia.ndu-aggregation-abi.v1', 'reference_mode': 'rational', 'passed': False,
              'reference': 'Python arbitrary-precision signed addition with independent checked i64 bounds.',
              'production_admission': False, 'typed_Rust_qualified': False, 'whole_product_qualified': False,
              'reference_cases': 0, 'native_calls': 0, 'malformed_cases': 0,
              'concurrent_calls': 0, 'chunked_sequences': 0, 'failed': 0, 'skipped': 0}
    bound = {}
    complete_build_admitted = False
    try:
        gate_path = Path(__file__).resolve()
        bound[str(gate_path)] = sha(gate_path)
        if args.library_dir is not None:
            require(args.symbol == 'f0', 'current-locked uses the fixed namespaced aggregation symbol')
            source = ROOT / 'hia/ndu_aggregation.hepta'
            paths = [source, ROOT / 'codex-rs/utils/hia-native/src/ndu_aggregation.rs',
                     ROOT / 'codex-rs/utils/hia-native/src/borrowed.rs',
                     ROOT / 'hia/tests/test_network_host_abi.py',
                     ROOT / 'hia/tests/toolchain_identity.py']
            bound.update({str(path): sha(path) for path in paths})
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve(strict=True)
            native_inputs(directory / 'network_host.so', ROOT / 'hia/network_host.hepta',
                          args.build_profile, report)
            library = directory / 'libcodex_hia_ndu_aggregation.so'
            build = json.loads((directory / 'build.json').read_bytes())
            component = build['modules']['ndu_aggregation']
            require(component['source_sha256'] == sha(source)
                    and component['codex_link_abi']['library_sha256'] == sha(library),
                    'aggregation source or namespaced library differs from complete build')
            symbol = 'codex_hia_ndu_aggregation'
            complete_build_admitted = True
        else:
            library, symbol = args.library.resolve(), args.symbol
            report['development_scope'] = 'Isolated numerical ABI only; full Rust/product gates remain separate.'
        raw_library = library.read_bytes()
        bound[str(library)] = hashlib.sha256(raw_library).hexdigest()
        report['retained_inputs'] = bound
        report['library'] = {'path': str(library), 'bytes': len(raw_library),
                             'sha256': hashlib.sha256(raw_library).hexdigest()}
        probe = Probe(library, symbol)
        reference_bytes, actual_bytes, index = bytearray(), bytearray(), []
        status_counts = {0: 0, 1: 0, 2: 0}
        data = corpus()
        for label, slots, updates in data:
            source = frame(slots, updates)
            expected, workspace = reference(slots, updates)
            require(len(source) <= 1048576 and len(expected) <= 1048576, 'unchanged one-MiB bridge bound')
            for fill in (0, 0xA5, 0x5A):
                actual = probe.call(source, expected, workspace, len(expected) + 19, len(workspace) + 23, fill)
                report['native_calls'] += 1
            offset = len(reference_bytes)
            reference_bytes.extend(expected)
            actual_bytes.extend(actual)
            index.append({'label': label, 'offset': offset, 'bytes': len(expected),
                          'input_sha256': hashlib.sha256(source).hexdigest()})
            status_counts[struct.unpack_from('<Q', expected, 16)[0]] += 1
        report['reference_cases'] = len(data)
        report['domain_status_counts'] = status_counts
        for label, source in malformed():
            probe.call(source, INVALID, b'', 2048, 2048)
            probe.call(source, INVALID, b'', 0, 0, 0x5A)
            report['native_calls'] += 2
            report['malformed_cases'] += 1
        for label, slots, updates in data[:20] + data[-3:]:
            expected, workspace = reference(slots, updates)
            source = frame(slots, updates)
            choices = [(0, len(workspace)), (len(expected) - 1, len(workspace))]
            if workspace:
                choices += [(len(expected), 0), (len(expected), len(workspace) - 1)]
            for capacity, work_size in choices:
                probe.call(source, SHORT, b'', capacity, work_size)
                report['native_calls'] += 1

        sequences = [
            ('three-successful-chunks', [(1, 0, 0), (4, 0, 0)],
             [(i % 2, 7 if i % 2 else (i % 31) - 15) for i in range(70000)]),
            ('overflow-on-second-chunk-first-update', [(1, 1, HIGH)], [(0, 0)] * MAX_UPDATES + [(0, 1)]),
            ('conflict-on-third-chunk-first-update', [(4, 1, 17)], [(0, 17)] * (2 * MAX_UPDATES) + [(0, 18)]),
        ]
        for label, slots, updates in sequences:
            entire, _ = reference(slots, updates)
            current = list(slots)
            global_applied = 0
            last = None
            for start in range(0, len(updates), MAX_UPDATES):
                chunk = updates[start:start + MAX_UPDATES]
                expected, workspace = reference(current, chunk)
                last = probe.call(frame(current, chunk), expected, workspace, len(expected), len(workspace))
                report['native_calls'] += 1
                _, n, status, applied, failed_slot, reserved = struct.unpack_from('<6Q', last)
                global_applied += applied
                current = [(old[0], *struct.unpack_from('<Qq', last, 48 + 16 * i))
                           for i, old in enumerate(current)]
                if status:
                    break
            expected_header = list(struct.unpack_from('<6Q', last))
            expected_header[3] = global_applied
            require(struct.pack('<6Q', *expected_header) + last[48:] == entire,
                    'bounded chunk result differs from complete unchunked reference: ' + label)
            report['chunked_sequences'] += 1

        concurrent = data[1:65]
        def invoke(row):
            label, slots, updates = row
            expected, workspace = reference(slots, updates)
            return probe.call(frame(slots, updates), expected, workspace, len(expected) + 13, len(workspace) + 11)
        with ThreadPoolExecutor(max_workers=8) as pool:
            require(len(list(pool.map(invoke, concurrent))) == 64, 'all real concurrent invocations completed')
        report['concurrent_calls'] = 64
        report['native_calls'] += 64
        require(actual_bytes == reference_bytes and library.read_bytes() == raw_library, 'actual complete results or original library changed')
        work = report_path.parent / (report_path.stem + '-work')
        work.mkdir(mode=0o700)
        for name, body in [('reference-output.bin', reference_bytes), ('native-output.bin', actual_bytes)]:
            (work / name).write_bytes(body)
        (work / 'case-index.json').write_text(json.dumps(index, indent=2) + '\n')
        report['complete_outputs'] = {'bytes_each': len(actual_bytes),
                                       'sha256': hashlib.sha256(actual_bytes).hexdigest(), 'equal': True}
        report['passed'] = True
    except BaseException:
        report['error'] = traceback.format_exc()
        report['failed'] += 1
    finally:
        postflight_errors = []
        for path, expected_sha in bound.items():
            try:
                require(sha(path) == expected_sha, 'retained input changed: ' + path)
            except BaseException:
                postflight_errors.append(traceback.format_exc())
        if complete_build_admitted:
            try:
                require(recheck_inputs(report), 'complete native build inputs changed')
            except BaseException:
                postflight_errors.append(traceback.format_exc())
        report['postflight_errors'] = postflight_errors
        report['retained_inputs_unchanged'] = bool(bound) and not postflight_errors
        if postflight_errors:
            report['passed'] = False
            report['failed'] += 1
        report['production_admission'] = report['passed'] and complete_build_admitted
    report['elapsed_seconds'] = time.monotonic() - started
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)
    return 0 if report['passed'] else 1



QUALIFICATION_PATHS = ('codex-rs/hepta-ndu/src/evaluator.rs', 'codex-rs/hepta-ndu/src/evaluator_tests.rs', 'codex-rs/hepta-ndu/src/aggregation_native.rs', 'codex-rs/hepta-ndu/src/aggregation_native_tests.rs', 'codex-rs/utils/hia-native/src/ndu_aggregation.rs', 'hia/tests/test_ndu_aggregation_abi.py', 'codex-rs/hepta-ndu/src/owner.rs', 'hia/tests/fixtures/rewrite_ndu_original/evaluator.rs.txt', 'hia/tests/fixtures/rewrite_ndu_original/evaluator_tests.rs.txt', 'codex-rs/hepta-memory-retrieval/src/engram.rs', 'codex-rs/hepta-memory-retrieval/src/engram_tests.rs', 'codex-rs/hepta-memory-retrieval/src/engram_support_strength.rs', 'codex-rs/hepta-memory-retrieval/src/engram_support_strength_tests.rs', 'codex-rs/hepta-memory-retrieval/Cargo.toml', 'codex-rs/hepta-memory-retrieval/src/lib.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound.rs', 'codex-rs/hepta-memory-retrieval/src/generator.rs', 'codex-rs/hepta-memory-retrieval/src/decision.rs', 'codex-rs/hepta-memory-retrieval/src/engram_order_tests.rs', 'codex-rs/hepta-types/src/fixed.rs', 'codex-rs/hepta-types/src/identity.rs', 'codex-rs/hepta-types/src/bounded.rs', 'codex-rs/hepta-types/src/lib.rs', 'codex-rs/hepta-memory/Cargo.toml', 'codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs', 'codex-rs/hepta-agentd/Cargo.toml', 'codex-rs/utils/hia-native/Cargo.toml', 'codex-rs/utils/hia-native/build.rs', 'codex-rs/utils/hia-native/src/lib.rs', 'codex-rs/utils/hia-native/src/borrowed.rs', 'codex-rs/Cargo.lock', 'hia/joint_module_roles.json', 'hia/consumer_manifest.py', 'hia/toolchain.json', 'bazel/rules/hia_gnu_consumers.bzl', 'codex-rs/hepta-memory-retrieval/src/generation_bound_tests.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup_tests.rs', 'codex-rs/hepta-memory-retrieval/src/generation_bound_support_lookup_reference.rs')


def run(args):
    if getattr(args, "reference_mode", "original-rust") == "rational":
        return run_rational(args)
    return run_module('ndu_aggregation', args, QUALIFICATION_PATHS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--library-dir", type=Path)
    group.add_argument("--library", type=Path)
    parser.add_argument("--symbol", default="f0")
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
