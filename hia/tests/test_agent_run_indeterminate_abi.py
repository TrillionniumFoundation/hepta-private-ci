#!/usr/bin/env python3
"""Compare native mark-unresolved effects with the exact frozen original method."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time

import test_agent_run_start_cancel_abi as base

HERE, FIXTURE = base.HERE, base.FIXTURE
INPUT, OUTPUT, INVALID, SHORT = base.INPUT, base.OUTPUT, base.INVALID, base.SHORT


def cases():
    rows = []
    for label, raw in base.cases():
        if base.word(raw, 8) == 1:
            packet = bytearray(raw)
            base.put(packet, 0, 3)
            base.put(packet, 1, 3)
            rows.append((label, bytes(packet)))
    for phase in range(8):
        packet = bytearray(base.cancel_request(phase, 7, 8, base.MASK, 1, None, b'', b'stop'))
        base.put(packet, 0, 3)
        base.put(packet, 1, 3)
        rows.append(('present-empty-reason', bytes(packet)))
    return rows


def original(work, rustc, rows, report):
    manifest = json.loads((FIXTURE / 'manifest.json').read_bytes())
    extension = json.loads((FIXTURE / 'indeterminate_manifest.json').read_bytes())
    frozen = (FIXTURE / manifest['full_fixture']).read_bytes()
    assert hashlib.sha256(frozen).hexdigest() == manifest['original_sha256'] == extension['original_sha256']
    projection = (FIXTURE / manifest['projection']).read_bytes()
    types = (FIXTURE / 'original_types.rs').read_bytes()
    methods = (FIXTURE / extension['projection']).read_bytes()
    assert hashlib.sha256(projection).hexdigest() == manifest['projection_sha256'] == extension['helper_projection_sha256']
    assert hashlib.sha256(types).hexdigest() == manifest['types_sha256']
    assert hashlib.sha256(methods).hexdigest() == extension['projection_sha256']
    for row in manifest['blocks'] + extension['blocks']:
        raw = frozen[row['start_byte']:row['end_byte']]
        assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
        assert raw in projection or raw in types or raw in methods
    paths = [Path(__file__), Path(base.__file__), rustc, *sorted(FIXTURE.iterdir())]
    before = {str(path.resolve()): base.sha(path) for path in paths if path.is_file()}
    report['inputs'].update(before)
    binary = work / 'original-indeterminate-observer'
    argv = [str(rustc), '--edition=2024', '-C', 'overflow-checks=yes', str(FIXTURE / 'indeterminate_observer.rs'), '-o', str(binary)]
    result = subprocess.run(argv, capture_output=True, timeout=60)
    (work / 'compile.stdout').write_bytes(result.stdout)
    (work / 'compile.stderr').write_bytes(result.stderr)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    report['original_compile_argv'] = argv
    report['original_binary_sha256_before'] = base.sha(binary)
    source, target = work / 'original-input.bin', work / 'original-output.bin'
    source.write_bytes(b''.join(raw for _, raw in rows))
    with source.open('rb') as inp, target.open('xb') as out, (work / 'original.stderr').open('xb') as err:
        result = subprocess.run([str(binary)], stdin=inp, stdout=out, stderr=err, timeout=60)
    assert result.returncode == 0
    observed = target.read_bytes()
    assert len(observed) == 576 * len(rows)
    assert all(base.sha(path) == digest for path, digest in before.items())
    assert base.sha(binary) == report['original_binary_sha256_before']
    report.update(original_executed=True, original_reference=extension, original_cases=len(rows),
                  original_input_sha256=base.sha(source), original_output_sha256=base.sha(target))
    return [observed[i:i + 576] for i in range(0, len(observed), 576)]


def observation(raw, output):
    assert base.word(output, 0) == 3 and output[64:] == raw
    copied = bytearray(output)
    base.put(copied, 0, 1)
    result = bytearray(base.observation(raw, bytes(copied)))
    status, phase = base.word(output, 8), base.word(output, 16)
    assert status in (0, 1, 6)
    if base.word(raw, 16) in (2, 3):
        assert phase == 7
        assert struct.unpack_from('<3Q', output, 32) == (int(base.word(raw, 72) == 0), 1, 0)
        if status == 6:
            assert base.word(raw, 24) == base.MASK == base.word(output, 24)
            assert base.word(output, 56) == 3
        else:
            assert status == 0 and base.word(output, 24) == base.word(raw, 24) + 1
            assert base.word(output, 56) == 1
    else:
        assert status == 1
        assert struct.unpack_from('<6Q', output, 16) == (base.word(raw, 16), base.word(raw, 24), 0, 0, 0, 0)
    base.put(result, 0, 6 if status == 6 else 0)
    base.put(result, 7, 3 if status == 6 else int(status == 0))
    return bytes(result)


class Probe(base.Probe):
    def call(self, raw, expected, answer, label, capacity=OUTPUT, workspace=b''):
        source, output, work = base.Guard(raw), base.Guard(b'm' * capacity), base.Guard(workspace)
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
    assert len(rows) == 18120, 'original indeterminate case inventory changed'
    answers = original(work, rustc, rows, report)
    malformed = []
    for version, operation in ((1, 2), (1, 3), (2, 0), (2, 1), (2, 3), (3, 0), (3, 1), (3, 2), (0, 3), (4, 3), (3, 4)):
        raw = bytearray(rows[0][1]);base.put(raw, 0, version);base.put(raw, 1, operation)
        malformed.append((f'namespace-{version}-{operation}', bytes(raw)))
    for index, value in ((2, 8), (7, 2), (8, 1), (9, 2), (10, 1), (10, 513), (11, 0), (11, 513), (12, 1), (15, 1)):
        raw = bytearray(rows[0][1]);base.put(raw, index, value)
        malformed.append((f'word-{index}-{value}', bytes(raw)))
    for offset in (128, 639, 644, 1151):
        raw = bytearray(rows[0][1]);raw[offset] = 1
        malformed.append((f'padding-{offset}', bytes(raw)))
    for length in (0, INPUT - 8, INPUT - 1, INPUT + 1, INPUT + 8):
        malformed.append((f'length-{length}', rows[0][1][:length] + bytes(max(0, length - INPUT))))
    report['native_symbols'] = []
    for library, symbol in libraries:
        report['inputs'][str(library.resolve())] = base.sha(library)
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
            for size in (1, 8):
                for capacity in (0, OUTPUT - 1, OUTPUT, OUTPUT + 17):
                    probe.call(rows[0][1], INVALID, None, f'workspace/{size}-{capacity}', capacity, b'w' * size)
            def concurrent(index):
                chosen = index * 71 % len(rows)
                probe.call(rows[chosen][1], OUTPUT, answers[chosen], f'concurrent/{index}')
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(concurrent, range(256)))
        assert dict(probe.counts) == {'original': len(rows), 'capacity': OUTPUT + 3,
                                     'malformed': 4 * len(malformed), 'workspace': 8, 'concurrent': 256}
        report['native_symbols'].append({'library': str(library), 'symbol': symbol, 'counts': dict(probe.counts),
                                         'transcript': str(transcript), 'transcript_sha256': base.sha(transcript)})
    assert all(base.sha(path) == digest for path, digest in report['inputs'].items())
    report.update(inputs_unchanged=True, passed=True,
                  native_calls=sum(sum(row['counts'].values()) for row in report['native_symbols']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--library-dir', type=Path, required=True)
    parser.add_argument('--build-profile', choices=['current-locked'], default='current-locked')
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists(), 'reports are immutable'
    report = {'schema': 'codex.hia.agent-run-indeterminate-abi.v1', 'passed': False, 'inputs': {},
              'product_runtime_qualification': False, 'skipped': 0, 'retries': 0}
    started = time.monotonic()
    try:
        from test_network_host_abi import native_inputs
        native_inputs(args.library_dir / 'network_host.so', HERE.parent / 'network_host.hepta', args.build_profile, report)
        contract = json.loads((HERE.parent / 'agent_run_start_cancel.buffer_contract.json').read_bytes())
        source = HERE.parent / 'agent_run_start_cancel.hepta'
        assert contract['source_sha256'] == base.sha(source) and contract['source_bytes'] == source.stat().st_size
        assert (contract['input_bytes'], contract['output_min_bytes'], contract['workspace_bytes']) == (INPUT, OUTPUT, 0)
        for name in ('agent_run_start_cancel.hepta', 'agent_run_start_cancel.buffer_contract.json'):
            report['inputs'][str((HERE.parent / name).resolve())] = base.sha(HERE.parent / name)
        exercise([(args.library_dir / 'agent_run_start_cancel.so', 'f0'),
                  (args.library_dir / 'libcodex_hia_agent_run_start_cancel.so', 'codex_hia_agent_run_start_cancel')],
                 args.report.with_suffix('.originals'), args.rustc, report)
    finally:
        report['seconds'] = time.monotonic() - started
        args.report.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
