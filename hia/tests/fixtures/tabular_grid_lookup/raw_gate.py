"""Check the complete-search native ABI against original rows and Rust oracles."""
import argparse
import bisect
import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
sha = lambda raw: hashlib.sha256(raw).hexdigest()
word = lambda values: b''.join(struct.pack('<Q', value) for value in values)
INVALID, SHORT = 0xffffffff, 0xfffffffe


def need(value, message):
    if not value:
        raise AssertionError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def slot(key):
    need(1 <= len(key) <= 128, 'raw bounded key')
    return word([len(key), 0]) + key + bytes(128 - len(key))


def index_bytes(rows):
    sensors = sorted({r[0] for r in rows})
    actions = sorted({r[1] for r in rows})
    need([(s, a) for s in sensors for a in actions] == [(r[0], r[1]) for r in rows], 'original admitted rectangle')
    return word([1, len(sensors), len(actions), len(rows)]) + b''.join(slot(k) for k in sensors + actions)


def request(sensor, actions, stop):
    need(1 <= len(sensor) <= 128 and len(actions) <= 512, 'bounded raw request')
    return word([1, len(actions), len(sensor), int(stop)]) + sensor + bytes(128-len(sensor)) + b''.join(slot(a) for a in actions)


def answers(rows, sensor, actions, stop):
    keys = [(r[0], r[1]) for r in rows]
    result = []
    for ordinal, action in enumerate(actions):
        insertion = bisect.bisect_left(keys, (sensor, action))
        found = insertion < len(keys) and keys[insertion] == (sensor, action)
        result.append((ordinal, 0 if found else 1, insertion if found else 0))
        if not found and stop:
            break
    return result


def response(prefix, results):
    return prefix + word([1, len(results)]) + b''.join(word(row) for row in results)


def run(args):
    need(not args.report.exists(), 'new report only')
    need(sha(args.scalar_gate.read_bytes()) == 'ae3b35b5661a8b2f37ace5f93ceec4c472e8d26d9b85ea8b3b5f92913cb1463b', 'exact original oracle')
    spec = importlib.util.spec_from_file_location('original_scalar_gate', args.scalar_gate)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)

    class RequestProbe(base.Probe):
        def call_request(self, source, prefix, expected, capacity, workspace, fill):
            output = (prefix + bytes([fill]) * max(0, capacity-len(prefix)))[:capacity]
            buffers = [bytearray(base.GUARD + body + base.GUARD) for body in
                       (source, output, bytes([fill ^ 0xff]) * workspace)]
            before = [bytes(value) for value in buffers]
            arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
            pointers = [ctypes.cast(ctypes.byref(value, len(base.GUARD)), ctypes.c_void_p) for value in arrays]
            result = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], workspace)
            self.calls += 1
            need(result == (len(expected) if isinstance(expected, bytes) else expected), 'native return')
            need(bytes(buffers[0]) == before[0], 'complete immutable key index and guards')
            need(bytes(buffers[2]) == before[2], 'complete workspace and guards')
            desired = bytearray(before[1])
            if isinstance(expected, bytes):
                desired[len(base.GUARD):len(base.GUARD)+len(expected)] = expected
            need(buffers[1] == desired, 'exact input-output request, reply, tail and guards or global no-write')

    pins = [Path(__file__).resolve(), args.scalar_gate, args.library, *args.reference]
    before = [identity(path) for path in pins]
    report = {'schema': 'hepta.tabular-grid.actual-native-raw-differential.v1', 'passed': False,
              'preliminary': args.preliminary, 'product_qualified': False, 'full_crate_executed': False,
              'original_rust_reference_executed': False, 'retries': 0, 'skips': 0}
    try:
        need(len(args.reference) == 2 or (args.preliminary and not args.reference), 'two original independent Rust binaries')
        data = base.cases()
        corpus, original = base.corpus_and_answers(data)
        corpus_path = args.report.with_name(args.report.stem + '.original-corpus.bin')
        with corpus_path.open('xb') as f:
            f.write(corpus)
        report['corpus'] = identity(corpus_path)
        references = []
        for ordinal, binary in enumerate(args.reference):
            process = subprocess.run([str(binary)], input=corpus, capture_output=True, timeout=120)
            files = {}
            for name, raw in [('stdout', process.stdout), ('stderr', process.stderr)]:
                path = args.report.with_name(args.report.stem + f'.reference{ordinal}.{name}')
                with path.open('xb') as f:
                    f.write(raw)
                files[name] = identity(path)
            need(process.returncode == 0 and process.stderr == b'' and process.stdout.decode().splitlines() == original,
                 'actual original Rust complete prediction fields')
            references.append({'binary': identity(binary), 'exit_code': process.returncode, **files})
        report['reference_runs'] = references
        report['original_rust_reference_executed'] = len(references) == 2
        probe = RequestProbe(args.library, args.symbol)
        counts = {'valid_frames': 0, 'complete_predictions': 0, 'malformed_global_frames': 0,
                  'malformed_ordinal_frames': 0, 'unsigned_key_frames': 0, 'first_error_frames': 0}
        trace = hashlib.sha256()

        def check(index, prefix, outcome, n, tag='valid_frames'):
            capacity = len(prefix) + 16 + 24*n
            expected = response(prefix, outcome) if isinstance(outcome, list) else outcome
            for fill, tail, workspace in [(0xa5, 0, 0), (0x5a, 29, 37)]:
                probe.call_request(index, prefix, expected, capacity+tail, workspace, fill)
            counts[tag] += 1
            trace.update(index); trace.update(prefix)
            trace.update(expected if isinstance(expected, bytes) else word([expected]))

        actual = []
        for rows, queries in data:
            index = index_bytes(rows)
            # Only group consecutive requests with the same sensor; no ordering
            # or query result is changed by the raw-gate transport adaptation.
            start = 0
            while start < len(queries):
                sensor = queries[start][0]
                end = start + 1
                while end < len(queries) and end-start < 512 and queries[end][0] == sensor:
                    end += 1
                actions = [q[1] for q in queries[start:end]]
                out = answers(rows, sensor, actions, False)
                prefix = request(sensor, actions, False)
                check(index, prefix, out, len(actions))
                for _, code, cell_index in out:
                    if code:
                        actual.append('U')
                    else:
                        s, a, score, digest = rows[cell_index]
                        actual.append(f'F {score} {digest.hex()} {s.decode()} {a.decode()} artifact:lookup-projection true true true')
                start = end
        need(actual == original, 'every native complete lookup equals original independent corpus')
        counts['complete_predictions'] = len(actual)

        rows = [(b'sensor', f'action{i:03}'.encode(), i, bytes([i+1])*32) for i in range(128)]
        index = index_bytes(rows)
        for n in [0, 1, 2, 127, 128, 129, 511, 512]:
            actions = [f'action{i % 128:03}'.encode() for i in range(n)]
            for stop in [False, True]:
                prefix = request(b'sensor', actions, stop)
                check(index, prefix, answers(rows, b'sensor', actions, stop), n)
        actions = [f'action{i:03}'.encode() for i in range(512)]
        for stop in [False, True]:
            prefix = request(b'sensor', actions, stop)
            check(index, prefix, answers(rows, b'sensor', actions, stop), 512, 'first_error_frames')
            prefix = request(b'absent-sensor', actions, stop)
            check(index, prefix, answers(rows, b'absent-sensor', actions, stop), 512, 'first_error_frames')

        actions = [f'action{i % 128:03}'.encode() for i in range(512)]
        for position in [0, 1, 127, 128, 511]:
            for at, value in [(0, 0), (0, 129), (0, 0xffffffffffffffff), (8, 1)]:
                for stop in [False, True]:
                    prefix = bytearray(request(b'sensor', actions, stop))
                    offset = 160 + position*144 + at
                    prefix[offset:offset+8] = word([value])
                    out = answers(rows, b'sensor', actions, False)
                    out[position] = (position, 2, 0)
                    if stop:
                        out = out[:position+1]
                    check(index, bytes(prefix), out, 512, 'malformed_ordinal_frames')
        # Missing earlier request wins over later malformed record; conversely
        # the malformed earlier request wins over a later missing key.
        for missing, bad in [(1, 127), (127, 1)]:
            actions2 = actions.copy(); actions2[missing] = b'missing'
            for stop in [False, True]:
                prefix = bytearray(request(b'sensor', actions2, stop))
                at = 160 + bad*144
                prefix[at:at+8] = word([129])
                out = answers(rows, b'sensor', actions2, False); out[bad] = (bad, 2, 0)
                if stop:
                    out = out[:min(missing, bad)+1]
                check(index, bytes(prefix), out, 512, 'first_error_frames')
        # A malformed reached dictionary key is a transport failure for its
        # ordinal, not a fictitious UnsupportedCell.
        damaged = bytearray(index); damaged[32:40] = word([129])
        for stop in [False, True]:
            prefix = request(b'sensor', actions, stop)
            out = [(i, 2, 0) for i in range(1 if stop else 512)]
            check(bytes(damaged), prefix, out, 512, 'malformed_ordinal_frames')

        prefix = request(b'sensor', actions, False)
        bad_indices = [index[:n] for n in range(32)] + [index[:-1], index+b'\0']
        for at, value in [(0, 0), (0, 2), (8, 0), (8, 4097), (16, 0), (16, 129), (24, 0), (24, 262145)]:
            bad = bytearray(index); bad[at:at+8] = word([value]); bad_indices.append(bytes(bad))
        for bad in bad_indices:
            check(bad, prefix, INVALID, 512, 'malformed_global_frames')
        for at, value in [(0, 0), (0, 2), (8, 513), (8, 0xffffffffffffffff), (16, 0), (16, 129), (24, 2)]:
            bad = bytearray(prefix); bad[at:at+8] = word([value])
            check(index, bytes(bad), INVALID, 512, 'malformed_global_frames')
        for capacity in [0, 1, 159, len(prefix)-1, len(prefix)+16+24*512-1]:
            probe.call_request(index, prefix, INVALID if capacity < 160 else SHORT, capacity, 37, 0xcc)
            counts['malformed_global_frames'] += 1

        for byte in range(256):
            raw_rows = [(bytes([byte])*128, b'a\0\xff', 0, bytes(32))]
            idx = index_bytes(raw_rows)
            for sensor, action in [(bytes([byte])*128, b'a\0\xff'), (bytes([255-byte])*128, b'a\0\xff'),
                                   (bytes([byte])*128, b'a\0'), (bytes([byte])*127, b'a\0\xff')]:
                req = request(sensor, [action], False)
                check(idx, req, answers(raw_rows, sensor, [action], False), 1, 'unsigned_key_frames')
        # Exercise actual dictionary capacity boundaries separately from the
        # 13 original complete-prediction Rust corpus models. No large table is
        # copied to the kernel: only the original rectangular key projection.
        counts['maximum_bound_frames'] = 0
        for sensor_count, action_count, sensor_len, action_len in [
            (4096, 64, 12, 10), (2048, 128, 128, 50),
            (4096, 1, 12, 10), (1, 128, 128, 128),
        ]:
            sensors = [b's' * (sensor_len - 7) + f'{i:07}'.encode() for i in range(sensor_count)]
            actions_bound = [b'a' * (action_len - 7) + f'{i:07}'.encode() for i in range(action_count)]
            bounded_index = word([1, sensor_count, action_count, sensor_count * action_count]) + b''.join(slot(k) for k in sensors + actions_bound)
            need(len(bounded_index) <= 608288 and sensor_count * action_count <= 262144,
                 'original maximum cells and compact dictionary bound')
            for sensor_at in sorted({0, sensor_count // 2, sensor_count - 1}):
                for stop in [False, True]:
                    queries = [actions_bound[i % action_count] for i in range(512)]
                    if stop:
                        queries[128] = b'absent'
                    outcomes = [(i, 0, sensor_at * action_count + i % action_count)
                                for i in range(128 if stop else 512)]
                    if stop:
                        outcomes.append((128, 1, 0))
                    check(bounded_index, request(sensors[sensor_at], queries, stop), outcomes,
                          512, 'maximum_bound_frames')
        # Both individual dictionary caps do not override the original product
        # cap: 4096 x 128 exceeds 262144 and must fail before any write.
        oversized_grid = word([1, 4096, 128, 262144]) + b''.join(
            slot(f's{i:07}'.encode()) for i in range(4096)) + b''.join(
            slot(f'a{i:07}'.encode()) for i in range(128))
        check(oversized_grid, request(b's0000000', [b'a0000000'], False), INVALID, 1,
              'malformed_global_frames')
        report.update(passed=True, models=len(data), **counts, native_calls=probe.calls,
                      trace_sha256=trace.hexdigest(), all_three_buffers_request_prefix_tail_and_guards_checked=True,
                      original_Probe_ffi_signature_inherited=True, no_host_search_in_native_execution=True)
    except BaseException:
        report['error'] = traceback.format_exc()
    finally:
        report['inputs_before'] = before
        report['inputs_after'] = [identity(path) for path in pins]
        report['inputs_unchanged'] = report['inputs_before'] == report['inputs_after']
        report['passed'] = report['passed'] and report['inputs_unchanged']
        with args.report.open('xb') as f:
            f.write((json.dumps(report, indent=2)+'\n').encode())
    print(json.dumps({'passed': report['passed'], 'report': identity(args.report),
                      'native_calls': report.get('native_calls'), 'error': report.get('error')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--scalar-gate', type=Path, required=True)
    parser.add_argument('--symbol', default='f0')
    parser.add_argument('--reference', type=Path, action='append', default=[])
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--preliminary', action='store_true')
    raise SystemExit(run(parser.parse_args()))
