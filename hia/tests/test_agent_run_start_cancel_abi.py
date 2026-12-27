#!/usr/bin/env python3
"""Execute frozen original start/cancel methods and compare complete HIA effects."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import struct
import subprocess
import threading
import time

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / 'fixtures/agent_run_start_cancel'
MASK = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
INPUT = 1152
OUTPUT = 1216


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def word(raw, offset):
    return struct.unpack_from('<Q', raw, offset)[0]


def put(raw, index, value):
    struct.pack_into('<Q', raw, index * 8, value)


def snapshot(identity=b'run'):
    raw = bytearray(480)
    put(raw, 0, len(identity))
    raw[8:8 + len(identity)] = identity
    for index, digit in enumerate(b'12345'):
        raw[136 + 64 * index:200 + 64 * index] = bytes([digit]) * 64
    struct.pack_into('<3Q', raw, 456, 1, 1, MASK)
    return bytes(raw)


def start_request(exists, accepting, active, maximum, retained, incoming=None, current=None):
    raw = bytearray(INPUT)
    struct.pack_into('<8Q', raw, 0, 1, 0, exists, accepting, active, maximum, retained, 0)
    incoming = snapshot() if incoming is None else incoming
    raw[64:544] = incoming
    if exists:
        raw[544:1024] = incoming if current is None else current
    return bytes(raw)


def cancel_request(phase, revision, expected, deadline, now, ack, previous, reason):
    old = b'' if previous is None else previous
    raw = bytearray(INPUT)
    struct.pack_into('<16Q', raw, 0, 1, 1, phase, revision, expected, deadline, now,
                     int(ack is not None), ack or 0, int(previous is not None),
                     len(old), len(reason), 0, 0, 0, 0)
    raw[128:128 + len(old)] = old
    raw[640:640 + len(reason)] = reason
    return bytes(raw)


def cases():
    rows = []
    for exists, accepting, maximum, retained in itertools.product((0, 1), (0, 1), (1, 256), (0, 1, 255, 256, 1023, 1024)):
        if retained < exists:
            continue
        for active in sorted({0, 1, maximum - 1, maximum, retained}):
            if active <= retained:
                rows.append(('start-capacity', start_request(exists, accepting, active, maximum, retained)))
    full = snapshot(b'r' * 128)
    for position in range(8, 456):
        changed = bytearray(full)
        changed[position] = ord('b') if position < 136 else ord('a')
        rows.append((f'start-byte-{position}', start_request(1, 0, 1, 1, 1024, full, bytes(changed))))
    for offset, bit in itertools.product((456, 464, 472), range(64)):
        changed = bytearray(full)
        struct.pack_into('<Q', changed, offset, word(full, offset) ^ (1 << bit))
        rows.append((f'start-number-{offset}-{bit}', start_request(1, 0, 1, 1, 1024, full, bytes(changed))))
    for length in range(1, 129):
        rows.append((f'start-prefix-{length}', start_request(1, 0, 1, 1, 1024, full, snapshot(b'r' * length))))
    reasons = [(None, b'stop'), (b'stop', b'stop'), (b'stop ', b'stop'),
               (('同' * 170 + 'aa').encode(), ('同' * 170 + 'ab').encode())]
    for phase, revision, now in itertools.product(range(8), (0, 1, 9, MASK - 1, MASK),
                                                  (0, 1, 3000, MASK - 3000, MASK - 2999, MASK - 1, MASK)):
        for expected, deadline, ack, pair in itertools.product(
                (revision, revision ^ 1), sorted({0, now, min(MASK, now + 1)}),
                (None, now, min(MASK, now + 1)), reasons):
            rows.append(('cancel-cross-product', cancel_request(phase, revision, expected, deadline, now, ack, *pair)))
    for position in range(512):
        changed = bytearray(b'x' * 512)
        changed[position] = ord('y')
        rows.append((f'cancel-full-reason-{position}', cancel_request(3, 9, 9, MASK, 1, None, b'x' * 512, bytes(changed))))
    unique = {}
    for label, raw in rows:
        unique.setdefault(raw, label)
    return [(label, raw) for raw, label in unique.items()]


def original(work, rustc, rows, report):
    manifest = json.loads((FIXTURE / 'manifest.json').read_bytes())
    frozen = (FIXTURE / manifest['full_fixture']).read_bytes()
    assert len(frozen) == manifest['original_bytes'] and hashlib.sha256(frozen).hexdigest() == manifest['original_sha256']
    projection = (FIXTURE / manifest['projection']).read_bytes()
    assert hashlib.sha256(projection).hexdigest() == manifest['projection_sha256']
    types = (FIXTURE / 'original_types.rs').read_bytes()
    assert hashlib.sha256(types).hexdigest() == manifest['types_sha256']
    for row in manifest['blocks']:
        raw = frozen[row['start_byte']:row['end_byte']]
        assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
        assert raw in projection or raw in types
    paths = [Path(__file__), rustc, *sorted(FIXTURE.iterdir())]
    before = {str(p.resolve()): sha(p) for p in paths if p.is_file()}
    report.setdefault('inputs', {}).update(before)
    binary = work / 'original-observer'
    argv = [str(rustc), '--edition=2024', '-C', 'overflow-checks=yes', str(FIXTURE / 'observer.rs'), '-o', str(binary)]
    built = subprocess.run(argv, capture_output=True, timeout=60)
    (work / 'compile.stdout').write_bytes(built.stdout)
    (work / 'compile.stderr').write_bytes(built.stderr)
    assert built.returncode == 0, built.stderr.decode(errors='replace')
    report['original_compile_argv'] = argv
    report['original_binary_sha256_before'] = sha(binary)
    input_path, output_path = work / 'original-input.bin', work / 'original-output.bin'
    input_path.write_bytes(b''.join(raw for _, raw in rows))
    with input_path.open('rb') as src, output_path.open('xb') as out, (work / 'original.stderr').open('xb') as err:
        run = subprocess.run([str(binary)], stdin=src, stdout=out, stderr=err, timeout=60)
    assert run.returncode == 0
    output = output_path.read_bytes()
    assert len(output) == 576 * len(rows)
    assert all(sha(Path(path)) == digest for path, digest in before.items())
    assert sha(binary) == report['original_binary_sha256_before']
    report.update(original_reference=manifest, original_executed=True, original_cases=len(rows),
                  original_input_sha256=sha(input_path), original_output_sha256=sha(output_path),
                  original_binary_sha256_after=sha(binary))
    return [output[i:i + 576] for i in range(0, len(output), 576)]


class Guard:
    def __init__(self, raw):
        self.body = bytes(raw)
        self.storage = (ctypes.c_ubyte * (33 + len(raw) + 49))()
        ctypes.memset(self.storage, 0xA5, len(self.storage))
        if raw:
            ctypes.memmove(ctypes.addressof(self.storage) + 33, raw, len(raw))
        self.pointer = ctypes.cast(ctypes.byref(self.storage, 33), ctypes.c_void_p)
        self.before = bytes(self.storage)

    def verify(self, body):
        assert bytes(self.storage) == self.before[:33] + body + self.before[33 + len(self.body):]


def observation(raw, output):
    assert len(output) == OUTPUT and output[64:] == raw
    version, status, phase, revision, reason_action, ack_action, ack, disposition = struct.unpack('<8Q', output[:64])
    assert version == 1
    if word(raw, 8) == 0:
        assert status <= 4 and output[16:64] == bytes(48)
        return struct.pack('<8Q', status, 0, 0, 0, 0, 0, 0, 0) + bytes(512)
    assert status <= 6 and phase <= 7 and reason_action <= 2 and ack_action <= 2 and disposition <= 3
    if reason_action == 0:
        present, length = word(raw, 72), word(raw, 80)
        reason = raw[128:128 + length]
    elif reason_action == 1:
        present, length = 1, word(raw, 88)
        reason = raw[640:640 + length]
    else:
        present, reason = 1, b'deadline_elapsed'
        length = len(reason)
    if ack_action == 0:
        assert ack == 0
        has_ack, ack = word(raw, 56), word(raw, 64)
    elif ack_action == 1:
        assert ack == 0
        has_ack, ack = 0, 0
    else:
        has_ack = 1
    return struct.pack('<8Q', status, phase, revision, present, length, has_ack, ack, disposition) + reason + bytes(512 - length)


class Probe:
    def __init__(self, library, symbol, stream):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.stream, self.counts, self.lock = stream, Counter(), threading.Lock()

    def call(self, raw, expected, answer, label, capacity=OUTPUT, workspace=b''):
        source, output, work = Guard(raw), Guard(b'm' * capacity), Guard(workspace)
        code = self.function(source.pointer, len(raw), output.pointer, capacity, work.pointer, len(workspace))
        body = bytes(output.storage)[33:33 + capacity]
        row = {'label': label, 'request_hex': raw.hex(), 'capacity': capacity, 'workspace_bytes': len(workspace),
               'expected_code': expected, 'actual_code': code, 'output_hex': body.hex()}
        with self.lock:
            self.stream.write(json.dumps(row, sort_keys=True) + '\n')
            self.counts[label.split('/', 1)[0]] += 1
        assert code == expected, row
        source.verify(raw)
        work.verify(workspace)
        if answer is None:
            output.verify(output.body)
        else:
            assert observation(raw, body[:OUTPUT]) == answer, row
            output.verify(body[:OUTPUT] + output.body[OUTPUT:])


def exercise(libraries, work, rustc, report):
    work.mkdir(parents=True, exist_ok=False)
    rows = cases()
    assert len(rows) == 19016, 'original case inventory changed'
    answers = original(work, rustc, rows, report)
    report['native_symbols'] = []
    malformed = [('length-' + str(n), rows[0][1][:n] + bytes(max(0, n - INPUT)))
                 for n in list(range(INPUT)) + [INPUT + 1, INPUT + 8, OUTPUT]]
    samples = [start_request(0, 1, 0, 1, 0), cancel_request(2, 1, 1, MASK, 0, None, None, b'stop')]
    bad_fields = [
        [(0, 0), (0, 2), (1, 2), (2, 2), (3, 2), (4, 1), (5, 0), (5, 257), (6, 1025), (7, 1), (8, 0), (8, 129)],
        [(0, 2), (1, 2), (2, 8), (7, 2), (8, 1), (9, 2), (10, 1), (10, 513), (11, 0), (11, 513), (12, 1), (15, 1)],
    ]
    for op, sample in enumerate(samples):
        for index, value in bad_fields[op]:
            changed = bytearray(sample); put(changed, index, value)
            malformed.append((f'op-{op}-word-{index}-{value}', bytes(changed)))
        for offset in ([75, 199, 544, 1023, 1024, 1151] if op == 0 else [128, 639, 644, 1151]):
            changed = bytearray(sample); changed[offset] = 1
            malformed.append((f'op-{op}-padding-{offset}', bytes(changed)))
    for library, symbol in libraries:
        report.setdefault('inputs', {})[str(library.resolve())] = sha(library)
        transcript = work / (symbol + '.jsonl.gz')
        with gzip.open(transcript, 'xt') as stream:
            probe = Probe(library, symbol, stream)
            for index, ((label, raw), answer) in enumerate(zip(rows, answers, strict=True)):
                probe.call(raw, OUTPUT, answer, f'original/{index}/{label}')
            for capacity in range(OUTPUT):
                probe.call(rows[0][1], SHORT, None, f'capacity/{capacity}', capacity)
            for capacity in (OUTPUT + 1, OUTPUT + 17, 2048):
                probe.call(rows[0][1], OUTPUT, answers[0], f'capacity/{capacity}', capacity)
            for label, raw in malformed:
                for capacity in (0, OUTPUT - 1, OUTPUT, OUTPUT + 17):
                    probe.call(raw, INVALID, None, f'malformed/{label}-{capacity}', capacity)
            for size, capacity in itertools.product((1, 8, 33), (0, OUTPUT - 1, OUTPUT, OUTPUT + 17)):
                probe.call(rows[0][1], INVALID, None, f'workspace/{size}-{capacity}', capacity, b'w' * size)
            def concurrent(index):
                chosen = index * 71 % len(rows)
                probe.call(rows[chosen][1], OUTPUT, answers[chosen], f'concurrent/{index}')
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        assert dict(probe.counts) == {'original': 19016, 'capacity': 1219, 'malformed': 4756, 'workspace': 12, 'concurrent': 256}
        report['native_symbols'].append({'library': str(library), 'symbol': symbol, 'counts': dict(probe.counts),
                                         'transcript': str(transcript), 'transcript_sha256': sha(transcript)})
    assert all(sha(Path(path)) == digest for path, digest in report['inputs'].items())
    report['inputs_unchanged'] = True
    report['native_calls'] = sum(sum(row['counts'].values()) for row in report['native_symbols'])
    report['passed'] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--library-dir', type=Path, required=True)
    parser.add_argument('--build-profile', choices=['current-locked'], default='current-locked')
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists(), 'reports are immutable'
    report = {'schema': 'codex.hia.agent-run-start-cancel-abi.v1', 'passed': False, 'inputs': {},
              'product_runtime_qualification': False, 'skipped': 0, 'retries': 0}
    started = time.monotonic()
    try:
        from test_network_host_abi import native_inputs
        native_inputs(args.library_dir / 'network_host.so', HERE.parent / 'network_host.hepta', args.build_profile, report)
        contract = json.loads((HERE.parent / 'agent_run_start_cancel.buffer_contract.json').read_bytes())
        source = HERE.parent / 'agent_run_start_cancel.hepta'
        assert contract['source_sha256'] == sha(source) and contract['source_bytes'] == source.stat().st_size
        assert (contract['input_bytes'], contract['output_min_bytes'], contract['workspace_bytes']) == (INPUT, OUTPUT, 0)
        for name in ('agent_run_start_cancel.hepta', 'agent_run_start_cancel.buffer_contract.json'):
            report['inputs'][str((HERE.parent / name).resolve())] = sha(HERE.parent / name)
        exercise([(args.library_dir / 'agent_run_start_cancel.so', 'f0'),
                  (args.library_dir / 'libcodex_hia_agent_run_start_cancel.so', 'codex_hia_agent_run_start_cancel')],
                 args.report.with_suffix('.originals'), args.rustc, report)
    finally:
        report['seconds'] = time.monotonic() - started
        args.report.write_text(json.dumps(report, indent=2) + '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
