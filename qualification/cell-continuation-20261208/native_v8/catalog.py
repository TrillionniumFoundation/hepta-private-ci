"""Freeze actual nextest test identities, then compare every real PASS line."""
import re

from phase_io import decode, encode, read, require, save, sha


def listing(directory, label, result, ignored):
    require(result['returncode'] == 0 and not result['archive_errors'], 'actual nextest listing completed')
    raw = read(directory / (label + '.stdout'), 64 * 1024 * 1024)
    value = decode(raw)
    require(isinstance(value['rust-suites'], dict), 'actual nextest rust-suites format')
    all_tests, selected = [], []
    for binary_id, suite in value['rust-suites'].items():
        require(suite['binary-id'] == binary_id, 'catalog exact binary identity')
        require(suite['status'] in {'listed', 'skipped'}, 'known suite listing state')
        for name, test in suite.get('testcases', {}).items():
            require(type(test['ignored']) is bool, 'explicit catalog ignored flag')
            row = {'binary_id': binary_id, 'package': suite['package-name'], 'test': name,
                   'ignored': test['ignored'], 'filter_match': test['filter-match']}
            all_tests.append(row)
            status = test['filter-match']['status']
            require(status in {'matches', 'mismatch'}, 'known original test filter state')
            if status == 'matches' and test['ignored'] == ignored:
                selected.append([binary_id, name])
    require(selected and len({tuple(v) for v in selected}) == len(selected), 'nonempty unique actual selected catalog')
    result = {'schema': 'hepta.frozen-actual-nextest-catalog.v1', 'raw_sha256': sha(raw),
              'ignored_only': ignored, 'selected': sorted(selected), 'expected_tests': len(selected),
              'all_tests': all_tests, 'test_count_is_observed_not_guessed': True}
    save(directory / (label + '-CATALOG.json'), encode(result))
    return result


def require_names(catalog, names):
    selected = {tuple(item) for item in catalog['selected']}
    resolved = {}
    for name in names:
        found = [row for row in selected if row[1] == name or row[1].endswith('::' + name)]
        require(len(found) == 1, 'required case resolves uniquely in actual catalog: ' + name)
        resolved[name] = list(found[0])
    return resolved


def assess(directory, label, result, catalog, required):
    logs = '\n'.join(read(directory / (label + suffix), 256 * 1024 * 1024).decode(errors='replace')
                     for suffix in ['.stderr', '.stdout'])
    passes = re.findall(r'^\s*PASS\s+\[[^\]\n]+\]\s+\(\s*\d+/\d+\)\s+(\S+)\s+([^\n]+?)\s*$', logs, re.M)
    expected = {tuple(row) for row in catalog['selected']}
    actual = {(binary, name.strip()) for binary, name in passes}
    summaries = re.findall(r'Summary[^\n]*', logs)
    counts = re.findall(r'Summary[^\n]*?([0-9]+) tests? run', logs)
    count = int(counts[-1]) if counts else None
    value = {**result, 'executed_tests': count, 'expected_tests': len(expected), 'summaries': summaries,
             'catalog_sha256': catalog['raw_sha256'], 'every_catalog_case_passed': expected == actual,
             'missing_passes': sorted(expected - actual), 'unexpected_passes': sorted(actual - expected),
             'required_tests': {name: tuple(row) in actual for name, row in required.items()},
             'result': 'PASS' if (result['returncode'] == 0 and not result['archive_errors']
                                  and count == len(expected) and expected == actual and len(passes) == len(actual)) else 'FAIL'}
    save(directory / (label + '-ASSESSMENT.json'), encode(value))
    return value
