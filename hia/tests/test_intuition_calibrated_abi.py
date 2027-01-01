#!/usr/bin/env python3
"""Check both real calibrated entries against two exact-original Rust oracles."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import time

from automation_interval_math_oracle import command, identity
from intuition_calibrated_cases import MASK, ONE, cases, malformed, reply_size, request
from intuition_calibrated_oracle import MANIFEST, compile_originals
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


def parse_original(rows, raw):
    answers = []
    offset = 0
    for row in rows:
        length = reply_size(row)
        body = raw[offset:offset + length]
        assert len(body) == length, 'partial original output'
        words = struct.unpack(f'<{8 + row[1]}Q', body)
        assert words[0] == 1 and words[5] == row[1]
        assert words[1] in (0, 1, 2, 3, 5)
        assert all(value <= ONE for value in words[6:])
        if words[1]:
            assert words[2:4] == (3, 0) and not any(words[6:])
            assert words[4] < row[1] if words[1] == 5 else words[4] == MASK
        else:
            assert words[2] in (0, 1, 2)
            assert sum(words[6:]) == ONE
            if words[2] == 0:
                assert words[3] == 0 and words[4] < row[1]
            else:
                assert words[4] == MASK
                assert words[3] in ((1, 2, 3, 4) if words[2] == 1 else (1, 2))
        answers.append(body)
        offset += length
    assert offset == len(raw), 'extra original output'
    return answers


def compare_native(directory, work, rows, labels, expected, valid_index, report):
    report['native_symbols'] = []
    valid = rows[valid_index]
    longest_index = next(i for i, row in enumerate(rows) if row[1] == 128)
    status_indexes = {}
    count_indexes = {}
    for index, (row, body) in enumerate(zip(rows, expected)):
        status_indexes.setdefault(struct.unpack_from('<Q', body, 8)[0], index)
        count_indexes.setdefault(row[1], index)
    for filename, symbol in [('intuition_calibrated.so', 'f0'),
                             ('libcodex_hia_intuition_calibrated.so', 'codex_hia_intuition_calibrated')]:
        library = directory / filename
        track(report, library)
        transcript = work / f'{symbol}.jsonl'
        entry = {'filename': filename, 'symbol': symbol, 'attempted': {}, 'verified': {}}
        report['native_symbols'].append(entry)
        with transcript.open('x', encoding='utf-8') as output:
            probe = Probe(library, symbol, output)
            try:
                for row, label, body in zip(rows, labels, expected):
                    probe.call(request(row), len(body), body, f'oracle/{label}', capacity=len(body))
                for index in sorted(set(count_indexes.values()) | set(status_indexes.values())):
                    row, body = rows[index], expected[index]
                    for extra in [1, 7, 23, 129]:
                        probe.call(request(row), len(body), body, f'tail/{index}-{extra}',
                                   capacity=len(body) + extra)
                for index in [valid_index, longest_index]:
                    row = rows[index]
                    for capacity in range(reply_size(row)):
                        probe.call(request(row), SHORT, None, f'short/{row[1]}-{capacity}',
                                   capacity=capacity)
                for status, index in status_indexes.items():
                    if status:
                        row = rows[index]
                        for capacity in [0, reply_size(row) - 1]:
                            probe.call(request(row), SHORT, None,
                                       f'short-before-domain/{status}-{capacity}', capacity=capacity)
                for label, raw in malformed(valid):
                    for capacity in [0, 71, 72, 1089]:
                        probe.call(raw, INVALID, None, f'malformed/{label}-{capacity}',
                                   capacity=capacity)
                for length in [1, 8, 33]:
                    for capacity in [0, 71, 72, 1089]:
                        probe.call(request(valid), INVALID, None,
                                   f'workspace/{length}-{capacity}', capacity=capacity,
                                   workspace=bytes([0x57]) * length)
                probe.call(request(valid), len(expected[valid_index]), expected[valid_index],
                           'output-limit/exact-maximum', capacity=1 << 20)
                for index in [valid_index, status_indexes[1]]:
                    probe.call(request(rows[index]), INVALID, None,
                               f'output-limit/excess-{index}', capacity=(1 << 20) + 1)

                def concurrent(index):
                    chosen = (index * 71) % len(rows)
                    body = expected[chosen]
                    probe.call(request(rows[chosen]), len(body), body,
                               f'concurrent/{index}', capacity=len(body) + 23)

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
    native_inputs(directory / 'network_host.so', hia / 'network_host.hepta',
                  args.build_profile, report)
    build = json.loads((directory / 'build.json').read_bytes())
    assert 'intuition_calibrated' in build['modules']
    contract_path = hia / 'intuition_calibrated.buffer_contract.json'
    contract = json.loads(contract_path.read_bytes())
    assert contract['schema'] == 'codex.hia.intuition-calibrated-buffer-contract.v1'
    kernel = track(report, hia / 'intuition_calibrated.hepta')
    assert (kernel['bytes'], kernel['sha256']) == (contract['source_bytes'], contract['source_sha256'])
    assert contract['request']['bytes'] == '80 + 48 * count'
    assert (contract['request']['count_minimum'], contract['request']['count_maximum']) == (1, 128)
    assert contract['reply']['bytes'] == '64 + 8 * count'
    assert (contract['workspace_bytes'], contract['maximum_input_bytes'],
            contract['maximum_reply_bytes']) == (0, 6224, 1088)
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / 'intuition_calibrated_cases.py',
             HERE / 'intuition_calibrated_oracle.py', MANIFEST, contract_path,
             HERE / 'automation_interval_math_oracle.py',
             HERE / 'test_automation_interval_math_abi.py',
             HERE / 'automation_interval_math_cases.py', HERE / 'test_network_host_abi.py']
    paths += [hia.parent / row['path'] for row in manifest['files'].values()]
    paths.append(hia.parent / manifest['framing']['path'])
    for path in paths:
        track(report, path)
    rows, labels, precedence, valid_index = cases()
    assert rows and len(rows) == len(labels) == len(set(labels))
    assert {row[1] for row in rows} >= {1, 2, 3, 16, 127, 128}
    binaries = compile_originals(work, args.rustc, report)
    input_path = work / 'original-input.bin'
    input_path.write_bytes(b''.join(request(row) for row in rows))
    report['original_input'] = track(report, input_path)
    answers = {}
    for name, oracle in binaries.items():
        path = command([oracle], work, f'execute-{name}', report, stdin_path=input_path)
        answers[name] = path.read_bytes()
        report.setdefault('original_outputs', {})[name] = track(report, path)
    assert answers['checked'] == answers['optimized'], 'original depends on overflow profile'
    expected = parse_original(rows, answers['checked'])
    statuses = Counter(struct.unpack_from('<Q', body, 8)[0] for body in expected)
    assert set(statuses) == {0, 1, 2, 3, 5}, statuses
    report['precedence_cases'] = []
    for row in precedence:
        actual = list(struct.unpack_from('<8Q', expected[row['case']]))
        assert actual == row['expected_header'], (row, actual)
        report['precedence_cases'].append(dict(row, actual_header=actual))
    report.update(original_cases=len(rows), original_status_counts=dict(statuses),
                  original_case_families=dict(Counter(label.split('/', 1)[0] for label in labels)),
                  original_profiles_equal=True)
    compare_native(directory, work, rows, labels, expected, valid_index, report)
    report['passed'] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--library-dir', type=Path, required=True)
    parser.add_argument('--build-profile', choices=['current-locked'], default='current-locked')
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    assert not args.report.exists() and not args.report.with_suffix('.originals').exists()
    report = {'schema': 'codex.hia.intuition-calibrated-abi.v1', 'passed': False,
              'inputs': {}, 'original_cases': 0, 'native_calls': 0, 'skipped': 0, 'retries': 0,
              'whole_product_qualified': False, 'daemon_activation_qualified': False,
              'semantic_reference': 'Exact numeric body, validate_assignment, select and output_distribution from c9ae calibrated.rs, with original fixed-point and identifier types, compiled under checked and optimized overflow profiles. Framing serializes every disposition, exact offending index and propensity. Typed identity/artifact/receipt validation remains in the original caller and its full-receipt native tests.'}
    started = time.monotonic()
    failure = None
    try:
        run(args, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f'{type(error).__name__}: {error}')
    finally:
        report['native_calls'] = sum(sum(row['verified'].values()) for row in report.get('native_symbols', []))
        report['native_attempts_observed'] = sum(sum(row['attempted'].values())
                                                for row in report.get('native_symbols', []))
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
