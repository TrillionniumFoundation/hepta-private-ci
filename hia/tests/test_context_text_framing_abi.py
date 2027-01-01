#!/usr/bin/env python3
"""Check exact Context V3 framing and untouched buffers on native HIA code."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import struct


ROOT = Path(__file__).resolve().parents[1]
GUARD = bytes(range(1, 18))
ROLES = (b'trusted-instruction', b'schema', b'untrusted-evidence')


def frame(operation, value, content=0, identifier=b'', version=1):
    return struct.pack('<4Q', version, operation, value, content) + identifier


def corpus():
    rows = []
    for count in (0, 1, 9, 10, 99, 100, 999, 1000, 4095, 4096):
        expected = b'hepta.context-canonical-text.v3\nitems ' + str(count).encode() + b'\n'
        rows.append((f'header-{count}', frame(0, count), expected))
    identifiers = (b'a', b'with-dash_2', b'x' * 99, b'x' * 100, b'x' * 128)
    for role, spelling in enumerate(ROLES):
        for identifier in identifiers:
            for count in (1, 9, 10, 99, 100, 999999, 1000000, 1048576):
                expected = (b'\nitem ' + str(len(identifier)).encode() + b' ' + spelling
                            + b' ' + str(count).encode() + b'\n' + identifier + b'\n')
                rows.append((f'item-{role}-{len(identifier)}-{count}',
                             frame(1, role, count, identifier), expected))
    invalid = [(f'short-source-{count}', b'\0' * count) for count in range(32)]
    invalid += [
        ('long-source', frame(1, 0, 1, b'x' * 129)),
        ('header-id', frame(0, 1, identifier=b'x')),
        ('header-content', frame(0, 1, content=1)),
        ('header-count', frame(0, 4097)),
        ('header-max-count', frame(0, (1 << 64) - 1)),
        ('empty-id', frame(1, 0, 1)),
        ('invalid-role', frame(1, 3, 1, b'x')),
        ('max-role', frame(1, (1 << 64) - 1, 1, b'x')),
        ('empty-content', frame(1, 0, 0, b'x')),
        ('large-content', frame(1, 0, 1048577, b'x')),
        ('max-content', frame(1, 0, (1 << 64) - 1, b'x')),
        ('unknown-operation', frame(2, 0)),
        ('max-operation', frame((1 << 64) - 1, 0)),
        ('zero-version', frame(0, 0, version=0)),
        ('unknown-version', frame(0, 0, version=2)),
    ]
    rows.extend((name, raw, None) for name, raw in invalid)
    return rows


def exercise(function, report):
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64
    rows = corpus()
    for name, raw, expected in rows:
        capacities = (0, 31, 224) if expected is None else (0, len(expected) - 1, len(expected), 224)
        for capacity in capacities:
            for fill in (0, 0xa5):
                for workspace_raw in (b'', b'unchanged workspace'):
                    source = bytearray(GUARD + raw + GUARD)
                    output = bytearray(GUARD + bytes([fill]) * capacity + GUARD)
                    workspace = bytearray(GUARD + workspace_raw + GUARD)
                    before = tuple(bytes(value) for value in (source, output, workspace))
                    buffers = [(ctypes.c_ubyte * len(value)).from_buffer(value)
                               for value in (source, output, workspace)]
                    pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
                                for value in buffers]
                    returned = function(pointers[0], len(raw), pointers[1], capacity,
                                        pointers[2], len(workspace_raw))
                    wanted = bytearray(before[1])
                    status = 0xffffffff if expected is None else 0xfffffffe
                    if expected is not None and capacity >= len(expected):
                        status = len(expected)
                        wanted[len(GUARD):len(GUARD) + len(expected)] = expected
                    passed = (returned == status and bytes(output) == bytes(wanted)
                              and bytes(source) == before[0] and bytes(workspace) == before[2])
                    report['calls'].append({'case': name, 'source_bytes': len(raw),
                                            'capacity': capacity, 'fill': fill,
                                            'workspace_bytes': len(workspace_raw),
                                            'returned': returned, 'passed': passed})
                    if not passed:
                        raise RuntimeError(f'Context text framing mismatch: {name}, capacity={capacity}')
    report['corpus_cases'] = len(rows)
    report['native_calls'] = len(report['calls'])
    report['valid_cases'] = sum(expected is not None for _, _, expected in rows)
    report['invalid_cases'] = sum(expected is None for _, _, expected in rows)


def main():
    from test_network_host_abi import native_inputs, recheck_inputs

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library-dir', type=Path, required=True)
    parser.add_argument('--build-profile', choices=['current-locked'], default='current-locked')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        raise SystemExit('report must be new; preserve prior results')
    directory = args.library_dir.resolve(strict=True)
    report = {'schema': 'codex.hia.context-text-framing-abi.v1', 'passed': False, 'calls': [],
              'scope': 'Complete current native build admission and raw framing ABI; Rust consumers are separate.'}
    try:
        source = ROOT / 'context_text_framing.hepta'
        native_inputs(directory / 'network_host.so', ROOT / 'network_host.hepta',
                      'current-locked', report)
        if report['native_build']['current_manifest_verified'] is not True:
            raise RuntimeError('current complete native build was not admitted')
        contract_path = ROOT / 'context_text_framing_buffer_contract.json'
        contract_bytes = contract_path.read_bytes()
        contract = json.loads(contract_bytes)
        if (contract['schema'] != 'codex.hia.context-text-framing-buffer.v1'
                or contract['source_sha256'] != hashlib.sha256(source.read_bytes()).hexdigest()
                or contract['entry_profile'] != 'borrowed-buffers-u32-v1'):
            raise RuntimeError('Context framing contract/source binding differs')
        report['inputs'][str(contract_path)] = hashlib.sha256(contract_bytes).hexdigest()
        report['inputs'][str(Path(__file__).resolve())] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        library = ctypes.CDLL(str(directory / 'context_text_framing.so'))
        exercise(library.f0, report)
        if not recheck_inputs(report):
            raise RuntimeError('bound build/source changed during native execution')
        report['passed'] = True
    except BaseException as error:
        report['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x') as stream:
            stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'passed': True, 'native_calls': report['native_calls'],
                      'corpus_cases': report['corpus_cases']}))


if __name__ == '__main__':
    main()
