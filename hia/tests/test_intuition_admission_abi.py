#!/usr/bin/env python3
"""Compare both admission entries with complete original typed Rust requests."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import identity
from intuition_admission_abi_cases import malformed, raw_boundary_cases
from intuition_admission_oracle import compile_originals, paired_cases
from test_automation_interval_math_abi import Probe
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
INVALID = (1 << 32) - 1
SHORT = INVALID - 1


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    report['inputs'][str(path)] = row['sha256']
    return row


def compare_native(directory, work, cases, report):
    valid = next(row for row in cases if row['status'] == 0)
    statuses = {}
    counts = {}
    for row in cases:
        statuses.setdefault(row['status'], row)
        counts.setdefault(struct.unpack_from('<Q', row['frame'], 8)[0], row)
    report['native_symbols'] = []
    for filename, symbol in [('intuition_admission.so', 'f0'),
                             ('libcodex_hia_intuition_admission.so', 'codex_hia_intuition_admission')]:
        library = directory / filename
        track(report, library)
        transcript = work / f'{symbol}.jsonl'
        entry = {'library': str(library), 'symbol': symbol, 'attempted': {}, 'verified': {}}
        report['native_symbols'].append(entry)
        with transcript.open('x') as output:
            probe = Probe(library, symbol, output)
            try:
                for row in cases:
                    probe.call(row['frame'], 24, row['expected'], f"oracle/{row['label']}", capacity=24)
                for status, row in statuses.items():
                    for capacity in range(24):
                        probe.call(row['frame'], SHORT, None, f'short/{status}-{capacity}', capacity=capacity)
                    for extra in [1, 7, 23, 129]:
                        probe.call(row['frame'], 24, row['expected'], f'tail/{status}-{extra}', capacity=24 + extra)
                for count, row in counts.items():
                    probe.call(row['frame'], 24, row['expected'], f'count-tail/{count}', capacity=57)
                for label, frame in malformed(valid['frame']):
                    for capacity in [0, 23, 24, 57]:
                        probe.call(frame, INVALID, None, f'malformed/{label}-{capacity}', capacity=capacity)
                for label, frame, expected in raw_boundary_cases(valid['frame']):
                    probe.call(frame, 24, expected, f'raw-boundary/{label}', capacity=57)
                for length in [1, 8, 33]:
                    for capacity in [0, 23, 24, 57]:
                        probe.call(valid['frame'], INVALID, None, f'workspace/{length}-{capacity}',
                                   capacity=capacity, workspace=bytes([0x57]) * length)
                probe.call(valid['frame'], 24, valid['expected'], 'output-limit/exact', capacity=1 << 20)
                for row in [valid, statuses[1]]:
                    probe.call(row['frame'], INVALID, None, f"output-limit/excess-{row['status']}",
                               capacity=(1 << 20) + 1)

                def concurrent(index):
                    row = cases[(index * 71) % len(cases)]
                    probe.call(row['frame'], 24, row['expected'], f'concurrent/{index}', capacity=47)

                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(concurrent, range(256)))
            finally:
                output.flush()
                entry.update(attempted=dict(probe.counts), verified=dict(probe.verified),
                             transcript=identity(transcript))
        assert entry['attempted'] == entry['verified'], entry


def run(args, report):
    work = args.report.with_suffix('.originals')
    work.mkdir(parents=True)
    hia = HERE.parent
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / 'network_host.so', hia / 'network_host.hepta', args.build_profile, report)
    build = json.loads((directory / 'build.json').read_bytes())
    assert 'intuition_admission' in build['modules'] and 'intuition_calibrated' in build['modules']
    contract_path = hia / 'intuition_admission.buffer_contract.json'
    contract = json.loads(contract_path.read_bytes())
    kernel = track(report, hia / 'intuition_admission.hepta')
    assert contract['schema'] == 'codex.hia.intuition-admission-buffer-contract.v1'
    assert (kernel['bytes'], kernel['sha256']) == (contract['source_bytes'], contract['source_sha256'])
    assert (contract['workspace_bytes'], contract['maximum_input_bytes'], contract['maximum_reply_bytes']) == (0, 22304, 24)
    for path in [Path(__file__), HERE / 'intuition_admission_abi_cases.py',
                 HERE / 'intuition_admission_oracle.py', contract_path,
                 HERE / 'automation_interval_math_oracle.py', HERE / 'test_automation_interval_math_abi.py',
                 HERE / 'automation_interval_math_cases.py', HERE / 'test_network_host_abi.py']:
        track(report, path)
    binaries = compile_originals(work, args.rustc, report, cargo=args.cargo)
    cases = paired_cases(work, binaries, report)
    assert cases and len(cases) == len({row['label'] for row in cases})
    statuses = Counter(row['status'] for row in cases)
    assert set(range(12)) <= set(statuses) and set(range(256, 272)) <= set(statuses)
    assert any(513 <= value <= 639 for value in statuses)
    assert any(768 <= value <= 895 for value in statuses)
    assert {0, 1, 127, 128, 129} <= {struct.unpack_from('<Q', row['frame'], 8)[0] for row in cases}
    for row in cases:
        count = struct.unpack_from('<Q', row['frame'], 8)[0]
        assert row['expected'] == struct.pack('<3Q', 1, count, row['status'])
        assert row['original_result'] and row['typed_request']
    report.update(original_cases=len(cases), original_status_counts=dict(statuses),
                  original_case_families=dict(Counter(row['label'].split('/', 1)[0] for row in cases)))
    compare_native(directory, work, cases, report)
    report['passed'] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--library-dir', type=Path, required=True)
    parser.add_argument('--build-profile', choices=['current-locked'], default='current-locked')
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--cargo', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix('.originals').exists()
    report = {'schema': 'codex.hia.intuition-admission-abi.v1', 'passed': False, 'inputs': {},
              'original_cases': 0, 'native_calls': 0, 'skipped': 0, 'retries': 0,
              'whole_product_qualified': False, 'daemon_activation_qualified': False,
              'semantic_reference': 'Complete typed requests evaluated by exact original c9ae validation and canonical digest functions under checked/optimized original Rust builds. Byte-only malformed cases are separate ABI checks.'}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f'{type(error).__name__}: {error}')
    finally:
        report['native_calls'] = sum(sum(row['verified'].values()) for row in report.get('native_symbols', []))
        report['native_attempts_observed'] = sum(sum(row['attempted'].values()) for row in report.get('native_symbols', []))
        try:
            report['inputs_unchanged'] = recheck_inputs(report)
            assert report['inputs_unchanged'], 'raw qualification input changed'
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f'{type(error).__name__}: {error}')
            failure = failure or error
        report['elapsed_seconds'] = time.monotonic() - started
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x', encoding='utf-8') as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write('\n')
    if failure is not None:
        raise failure
    print(json.dumps({'passed': report['passed'], 'original_cases': report['original_cases'],
                      'native_calls': report['native_calls']}, sort_keys=True))


if __name__ == '__main__':
    main()
