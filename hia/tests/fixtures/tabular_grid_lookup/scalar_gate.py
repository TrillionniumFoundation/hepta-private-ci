"""Exact buffers, bounded full continuations, and original Rust lookup results."""
import argparse
import bisect
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import traceback

U64 = (1 << 64) - 1
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
GUARD = bytes(range(1, 34))


def need(value, message):
    if not value:
        raise AssertionError(message)


def words(values):
    return struct.pack('<' + 'Q' * len(values), *values)


def frame(query, probe, count, left, right, index, initial=False):
    keys = (*query, *(probe or (b'', b'')))
    return words([1, int(not initial), count, left, right, index, *(len(key) for key in keys)]) + b''.join(keys)


def expected_step(query, probe, count, left, right, index, initial=False):
    if not initial:
        if probe == query:
            return words([1, 2, count, left, right, index])
        if probe < query:
            left = index + 1
        else:
            right = index
    return words([1, int(left != right), count, left, right, left + (right - left) // 2])


class Probe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.calls = 0

    def call(self, source, expected, capacity, workspace, fill):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace)]
        before = [bytes(value) for value in buffers]
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        result = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], workspace)
        self.calls += 1
        need(result == (len(expected) if isinstance(expected, bytes) else expected), 'native return')
        need(bytes(buffers[0]) == before[0], 'complete source and guards unchanged')
        need(bytes(buffers[2]) == before[2], 'complete workspace and guards unchanged')
        desired = bytearray(before[1])
        if isinstance(expected, bytes):
            desired[len(GUARD):len(GUARD) + len(expected)] = expected
        need(buffers[1] == desired, 'complete reply, tail and guards, or no writes on failure')
        return bytes(buffers[1][len(GUARD):len(GUARD) + 48])


def cases():
    result = []
    special = [b'-', b'.', b'0', b'9', b':', b'A', b'AA', b'A_', b'Z', b'_', b'a', b'a-', b'aa', b'z']
    grids = [(special, special)]
    for sensors, actions, width in [(1, 1, 8), (1, 2, 8), (1, 3, 8), (1, 31, 8),
                                    (1, 127, 8), (1, 128, 8), (3, 43, 8), (3, 85, 8),
                                    (2, 128, 8), (4, 128, 8), (32, 128, 8), (2, 128, 128)]:
        make = lambda prefix, n: [(prefix * (width - 7) + f'{i:07}').encode() for i in range(n)]
        grids.append((make('s', sensors), make('a', actions)))
    values = [-(1 << 63), -(1 << 63) + 1, -1, 0, 1, (1 << 63) - 2, (1 << 63) - 1]
    for grid_number, (sensors, actions) in enumerate(grids):
        rows = []
        for sensor in sensors:
            for action in actions:
                index = len(rows)
                digest = hashlib.sha256(struct.pack('>II', grid_number, index)).digest()
                rows.append((sensor, action, values[index % len(values)], digest))
        keys = [(row[0], row[1]) for row in rows]
        positions = sorted({0, len(rows) - 1, *range(0, len(rows), max(1, len(rows) // 256))})
        queries = [keys[index] for index in positions]
        queries.extend([(b'--', actions[0]), (b'zzzz', actions[-1]), (sensors[0], b'--'),
                        (sensors[0], b'zzzz'), (sensors[0], b'B'), (b'B', actions[0])])
        queries = list(dict.fromkeys(queries))
        need(keys == sorted(set(keys)) and len(queries) <= 1024, 'strict original key order and bounded queries')
        result.append((rows, queries))
    return result


def corpus_and_answers(data):
    corpus = bytearray(b'HEPTLK01' + struct.pack('>I', len(data)))
    answers = []
    for rows, queries in data:
        corpus += struct.pack('>II', len(rows), len(queries))
        lookup = {(sensor, action): (value, digest) for sensor, action, value, digest in rows}
        for sensor, action, value, digest in rows:
            for key in (sensor, action):
                corpus += struct.pack('>H', len(key)) + key
            corpus += struct.pack('>q', value) + digest
        for query in queries:
            for key in query:
                corpus += struct.pack('>H', len(key)) + key
            value = lookup.get(query)
            if value is None:
                answers.append('U')
            else:
                score, digest = value
                answers.append(f'F {score} {digest.hex()} {query[0].decode()} {query[1].decode()} artifact:lookup-projection true true true')
    return bytes(corpus), answers


def malformed_frames():
    sample = frame((b'sensor', b'action'), (b'sensor', b'action'), 31, 0, 31, 15)
    malformed = [sample[:size] for size in range(len(sample))]
    malformed += [sample + b'\0', sample + b'\0' * 8]
    changes = {0: [0, 2, U64], 1: [2, U64], 2: [0, 262145, U64], 3: [16, 32, U64],
               4: [0, 32, U64], 5: [0, 14, 16, U64], 6: [0, 129, U64],
               7: [0, 129, U64], 8: [0, 129, U64], 9: [0, 129, U64]}
    for index, values in changes.items():
        for value in values:
            changed = bytearray(sample)
            changed[index * 8:index * 8 + 8] = struct.pack('<Q', value)
            malformed.append(bytes(changed))
    initial = frame((b's', b'a'), None, 7, 0, 7, U64, initial=True)
    for index, value in [(3, 1), (4, 6), (5, 0), (8, 1), (9, 1)]:
        changed = bytearray(initial)
        changed[index * 8:index * 8 + 8] = struct.pack('<Q', value)
        malformed.append(bytes(changed))
    # Valid extents do not make phase-specific zero lengths legal.
    malformed.append(words([1, 1, 7, 0, 7, 3, 1, 1, 0, 0]) + b'sa')
    malformed.append(words([1, 0, 7, 0, 7, U64, 1, 1, 1, 1]) + b'sasa')
    maximum = frame((b's' * 128, b'a' * 128), (b's' * 128, b'a' * 128), 262144, 0, 262144, 131072)
    malformed += [maximum[:-1], maximum + b'\0']
    return list(dict.fromkeys(malformed))


def run(args):
    need(not args.report.exists(), 'new report only')
    inputs = [Path(__file__).resolve(), args.library, *args.reference]
    before = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}
    report = {'schema': 'hepta.tabular-lookup.actual-native-differential.v1', 'passed': False,
              'original_rust_reference_executed': False, 'retries': 0, 'skips': 0,
              'full_crate_executed': False, 'full_objective_path_executed': False, 'product_qualified': False}
    try:
        data = cases()
        corpus, expected_answers = corpus_and_answers(data)
        corpus_path = args.report.with_name(args.report.stem + '.original-corpus.bin')
        with corpus_path.open('xb') as f:
            f.write(corpus)
        report['corpus'] = {'path': str(corpus_path), 'bytes': len(corpus), 'sha256': hashlib.sha256(corpus).hexdigest()}
        original = []
        for number, binary in enumerate(args.reference):
            result = subprocess.run([str(binary)], input=corpus, capture_output=True, timeout=120)
            stdout_path = args.report.with_name(args.report.stem + f'.original-O{number}.stdout')
            stderr_path = args.report.with_name(args.report.stem + f'.original-O{number}.stderr')
            for path, raw in [(stdout_path, result.stdout), (stderr_path, result.stderr)]:
                with path.open('xb') as f:
                    f.write(raw)
            need(result.returncode == 0 and result.stderr == b'', 'original Rust lookup oracle execution')
            answers = result.stdout.decode().splitlines()
            need(answers == expected_answers, 'complete original prediction fields and independent known-cell map')
            original.append({'path': str(binary), 'exit_code': result.returncode,
                             'stdout': {'path': str(stdout_path), 'bytes': len(result.stdout), 'sha256': hashlib.sha256(result.stdout).hexdigest()},
                             'stderr': {'path': str(stderr_path), 'bytes': len(result.stderr), 'sha256': hashlib.sha256(result.stderr).hexdigest()}})
        need(len(original) in (0, 2), 'two exact optimization-level references or explicitly preliminary Python-only run')
        report['original_rust_reference_executed'] = len(original) == 2
        report['original_reference_runs'] = original
        probe = Probe(args.library, args.symbol)
        native_answers = []
        semantic_calls = []
        frames_checked = 0
        trace_digest = hashlib.sha256()

        def check_frame(source, expected):
            nonlocal frames_checked
            actual = probe.call(source, expected, 48, 0, 0xA5)
            probe.call(source, expected, 67, 37, 0x5A)
            probe.call(source, SHORT, 47, 13, 0xCC)
            trace_digest.update(source)
            trace_digest.update(actual)
            frames_checked += 1
            return struct.unpack('<6Q', actual)

        for rows, queries in data:
            keys = [(row[0], row[1]) for row in rows]
            for query in queries:
                left, right, index, current = 0, len(rows), U64, None
                calls = 0
                while calls < 20:
                    initial = calls == 0
                    source = frame(query, current, len(rows), left, right, index, initial)
                    expected = expected_step(query, current, len(rows), left, right, index, initial)
                    version, status, count, left, right, index = check_frame(source, expected)
                    need(version == 1 and count == len(rows), 'native echo')
                    calls += 1
                    if status == 0:
                        need(left == right == index == bisect.bisect_left(keys, query), 'exact missing insertion position')
                        native_answers.append('U')
                        break
                    if status == 2:
                        sensor, action, score, digest = rows[index]
                        need((sensor, action) == query, 'returned exact original cell')
                        native_answers.append(f'F {score} {digest.hex()} {sensor.decode()} {action.decode()} artifact:lookup-projection true true true')
                        break
                    need(status == 1 and left <= index < right, 'bounded next probe')
                    current = keys[index]
                else:
                    raise AssertionError('complete native lookup exceeded 20 calls')
                semantic_calls.append(calls)
        need(native_answers == expected_answers, 'full native lookups equal all original Rust prediction fields')

        # Raw ABI keys are opaque. StableId grammar is still checked by the
        # unchanged real typed constructor, not reinterpreted by this kernel.
        raw_controls = 0
        for byte in range(256):
            for query, current in [((bytes([byte]), b'a\0\xff'), (bytes([255 - byte]), b'a\0\xff')),
                                   ((b's' * 128, bytes([byte]) * 128), (b's' * 128, bytes([byte]) * 127))]:
                source = frame(query, current, 262144, 0, 262144, 131072)
                check_frame(source, expected_step(query, current, 262144, 0, 262144, 131072))
                raw_controls += 1
        for count in (0, 1, 2, 3, 127, 128, 129, 262143, 262144):
            query = (b's' * 128, b'a' * 128)
            source = frame(query, None, count, 0, count, U64, True)
            check_frame(source, expected_step(query, None, count, 0, count, U64, True))
            raw_controls += 1
        malformed = malformed_frames()
        for source in malformed:
            probe.call(source, INVALID, 0, 0, 0xA5)
            probe.call(source, INVALID, 67, 37, 0x5A)
        report.update(passed=True, admitted_grid_cases=len(data), complete_prediction_queries=len(native_answers),
                      original_prediction_fields_equal=True, valid_frames=frames_checked, raw_only_controls=raw_controls,
                      malformed_frames=len(malformed), native_calls=probe.calls,
                      maximum_complete_lookup_calls=max(semantic_calls),
                      complete_lookup_call_histogram={str(value): semantic_calls.count(value) for value in sorted(set(semantic_calls))},
                      source_and_output_tail_and_workspace_and_guards_exact=True,
                      transcript_sha256=trace_digest.hexdigest(),
                      max_262144_typed_table_and_512_query_timing='Separate original-Rust typed projection test; not inferred from raw frames.')
    except BaseException:
        report['error'] = traceback.format_exc()
    finally:
        unchanged = all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == value for path, value in before.items())
        report['inputs_unchanged'] = unchanged
        report['passed'] = report['passed'] and unchanged
        with args.report.open('x') as f:
            json.dump(report, f, indent=2); f.write('\n')
        print(json.dumps({'passed': report['passed'], 'report': str(args.report),
                          'native_calls': report.get('native_calls'), 'original_rust_reference_executed': report['original_rust_reference_executed'],
                          'error': report.get('error')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--symbol', default='f0')
    parser.add_argument('--reference', type=Path, action='append', default=[])
    parser.add_argument('--report', type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
