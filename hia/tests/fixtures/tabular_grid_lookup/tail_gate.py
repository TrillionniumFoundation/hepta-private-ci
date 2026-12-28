"""Supplement the unchanged grid gate with physical-slot tail-padding cases."""
import argparse
import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import traceback

sys.dont_write_bytecode = True
sha = lambda raw: hashlib.sha256(raw).hexdigest()
word = lambda values: b''.join(struct.pack('<Q', value) for value in values)


def need(value, message):
    if not value:
        raise AssertionError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def module(path, name, expected):
    need(sha(path.read_bytes()) == expected, 'fixed original ' + name)
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def run(args):
    need(not args.report.exists(), 'new supplemental report')
    paths = [Path(__file__).resolve(), args.library, args.scalar_gate, args.grid_gate]
    before = [identity(path) for path in paths]
    report = {'schema': 'hepta.tabular-grid.actual-masked-tail-boundaries.v1',
              'passed': False, 'supplements_original_grid_gate': True,
              'replaces_original_grid_gate': False, 'product_qualified': False,
              'full_crate_executed': False, 'original_Rust_gate_required_separately': True,
              'retries': 0, 'skips': 0}
    try:
        base = module(args.scalar_gate, 'original_scalar_probe',
                      'ae3b35b5661a8b2f37ace5f93ceec4c472e8d26d9b85ea8b3b5f92913cb1463b')
        grid = module(args.grid_gate, 'original_grid_oracle',
                      '07d9759049299ffa62c70bd3caac597286d4ba0d3a3f3fabb1010f2c30f86c94')
        probe = base.Probe(args.library, args.symbol)
        trace = hashlib.sha256()
        counts = {'tail_length_and_alignment_pairs': 0, 'sensor_frames': 0,
                  'action_frames': 0, 'unsigned_tail_frames': 0,
                  'logical_queries': 0, 'native_calls': 0}

        def poisoned_index(rows, fill):
            result = bytearray(grid.index_bytes(rows))
            sensors = sorted({row[0] for row in rows})
            actions = sorted({row[1] for row in rows})
            for ordinal, key in enumerate(sensors + actions):
                start = 32 + ordinal * 144 + 16 + len(key)
                result[start:32 + (ordinal + 1) * 144] = bytes([fill]) * (128 - len(key))
            return bytes(result)

        def poisoned_request(sensor, actions, fill):
            result = bytearray(grid.request(sensor, actions, False))
            result[32 + len(sensor):160] = bytes([fill]) * (128 - len(sensor))
            for ordinal, key in enumerate(actions):
                start = 160 + ordinal * 144 + 16 + len(key)
                result[start:160 + (ordinal + 1) * 144] = bytes([fill]) * (128 - len(key))
            return bytes(result)

        def check(rows, sensor, actions, index_fill, request_fill, group):
            source = poisoned_index(rows, index_fill)
            prefix = poisoned_request(sensor, actions, request_fill)
            expected = grid.response(prefix, grid.answers(rows, sensor, actions, False))
            capacity = len(expected) + 23
            output = prefix + bytes([0xa5]) * (capacity - len(prefix))
            buffers = [bytearray(base.GUARD + body + base.GUARD)
                       for body in (source, output, bytes([0x5a]) * 37)]
            originals = [bytes(value) for value in buffers]
            arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
            pointers = [ctypes.cast(ctypes.byref(value, len(base.GUARD)), ctypes.c_void_p)
                        for value in arrays]
            returned = probe.function(pointers[0], len(source), pointers[1], capacity, pointers[2], 37)
            desired = bytearray(originals[1])
            desired[len(base.GUARD):len(base.GUARD) + len(expected)] = expected
            need(returned == len(expected), 'actual f0 exact response length')
            need(bytes(buffers[0]) == originals[0], 'all original index bytes and guards unchanged')
            need(bytes(buffers[2]) == originals[2], 'all workspace bytes and guards unchanged')
            need(buffers[1] == desired, 'complete prefix, results, unused output and guards')
            counts[group] += 1
            counts['logical_queries'] += len(actions)
            counts['native_calls'] += 1
            trace.update(source)
            trace.update(prefix)
            trace.update(expected)

        for consumed in range(0, 128, 8):
            for remaining in range(1, 8):
                prefix = bytes([0x4d]) * consumed
                tail = bytes([0x80 + i % 3 for i in range(remaining)])
                key = prefix + tail
                keys = {key, key + b'\0'}
                if len(key) > 1:
                    keys.add(key[:-1])
                # Every possible first differing tail byte is tested with the
                # following bytes reversed, so later bytes cannot win.
                for position in range(remaining):
                    keys.add(prefix + tail[:position] + b'\x7f' + b'\xff' * (remaining - position - 1))
                    keys.add(prefix + tail[:position] + b'\x83' + b'\0' * (remaining - position - 1))
                ordered = sorted(keys)
                queries = ordered + [prefix + b'\x84' * remaining, prefix + b'\x7e' * remaining]
                need(all(1 <= len(value) <= 128 for value in queries), 'all complete physical slots')
                rows = [(b's', action, index, bytes(32)) for index, action in enumerate(ordered)]
                sensor_rows = [(sensor, b'a', index, bytes(32)) for index, sensor in enumerate(ordered)]
                for index_fill, request_fill in ((0xff, 0x00), (0x00, 0xff)):
                    check(rows, b's', queries, index_fill, request_fill, 'action_frames')
                    for sensor in queries:
                        check(sensor_rows, sensor, [b'a'], index_fill, request_fill, 'sensor_frames')
                counts['tail_length_and_alignment_pairs'] += 1

        # Exhaust the leading unsigned byte of a masked tail, including NUL,
        # high-bit bytes, and 0xff, with distinct nonsemantic padding.
        for consumed in (0, 8, 120):
            prefix = b'\x44' * consumed
            for byte in range(256):
                key = prefix + bytes([byte])
                rows = [(key, key, byte, bytes(32))]
                other = prefix + bytes([byte ^ 0x80])
                check(rows, key, [key, other], 0xff, 0x00, 'unsigned_tail_frames')
                check(rows, other, [key], 0x00, 0xff, 'unsigned_tail_frames')
        need(counts['tail_length_and_alignment_pairs'] == 112, 'all 16 aligned offsets and 7 tails')
        need(counts['action_frames'] == 224 and counts['unsigned_tail_frames'] == 1536,
             'complete focused boundary counts')
        report.update(passed=True, **counts, trace_sha256=trace.hexdigest(),
                      padding_is_not_part_of_key=True, all_three_buffers_and_guards_checked=True,
                      first_differing_byte_precedes_later_opposite_bytes=True,
                      original_Probe_ffi_signature_inherited=True,
                      actual_native_symbol=args.symbol, no_host_search_in_native_execution=True)
    except BaseException:
        report['error'] = traceback.format_exc()
    finally:
        report['inputs_before'] = before
        report['inputs_after'] = [identity(path) for path in paths]
        report['inputs_unchanged'] = report['inputs_before'] == report['inputs_after']
        report['passed'] = report['passed'] and report['inputs_unchanged']
        with args.report.open('xb') as stream:
            stream.write((json.dumps(report, indent=2) + '\n').encode())
    print(json.dumps({'passed': report['passed'], 'report': identity(args.report),
                      'native_calls': report.get('native_calls'), 'error': report.get('error')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--library', required=True, type=Path)
    parser.add_argument('--symbol', default='f0')
    parser.add_argument('--scalar-gate', required=True, type=Path)
    parser.add_argument('--grid-gate', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    raise SystemExit(run(parser.parse_args()))
