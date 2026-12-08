"""Frozen-source four-crate gate. Only parent launches this reviewed phase."""
import argparse
from pathlib import Path
import re
import time
import traceback

from catalog import assess, listing, require_names
from phase_io import (CARGO, CRATES, HELD_TEST, JUST, OLD_ROOT, OLD_SOURCE, OLD_SOURCE_SHA,
                      PYTHON, ROOT, command, decode, encode, environment, pinned, read,
                      require, save, sha, snapshot, successful)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started, owned, results = time.perf_counter_ns(), False, {}
    expected, old = None, None
    try:
        raw = pinned(args.freeze, args.freeze_sha256)
        freeze = decode(raw)
        require(freeze['schema'] == 'hepta.native-v8-reviewed-test-freeze.v1', 'reviewed freeze schema')
        require(re.fullmatch('[0-9a-f]{40}', freeze['source_commit']), 'full final Git commit')
        require(freeze['crates'] == CRATES and freeze['native_tasks_authorized'] is False,
                'four scoped crates, no scientific workload')
        source_phase = Path(freeze['source_phase']['directory'])
        source_result = decode(pinned(source_phase / 'RESULT.json', freeze['source_phase']['result_sha256']))
        require(source_result['result'] == 'SOURCE_BAZEL_PASS_AWAITING_REVIEWED_GIT_FREEZE', 'actual Bazel phase pass')
        expected_raw = pinned(source_phase / 'SOURCE-AFTER-BAZEL.json', freeze['source_phase']['source_sha256'])
        expected = decode(expected_raw)
        require(snapshot(ROOT, expected) == expected, 'exact final full source before any catalog build')
        for row in freeze['final_git_files']:
            require(expected[row['path']] == row['sha256'], 'reviewed Git final-file identity')
        old = decode(pinned(OLD_SOURCE, OLD_SOURCE_SHA))
        require(snapshot(OLD_ROOT, old) == old, 'old v2 untouched')
        for row in freeze['phase_scripts']:
            require(sha(read(Path(__file__).with_name(row['path']))) == row['sha256'], 'frozen gate script')
        require(args.output.is_absolute() and not args.output.exists(), 'new create-only gate output')
        args.output.mkdir(mode=0o700)
        owned = True
        save(args.output / 'FREEZE.json', raw)
        save(args.output / 'SOURCE-BEFORE.json', expected_raw)
        intent = {'schema': 'hepta.integrated-native-preflight-gate.v8',
                  'source_commit': freeze['source_commit'], 'source_tree': freeze['source_tree'],
                  'source_files': len(expected), 'freeze_sha256': args.freeze_sha256,
                  'source_preparation_result_sha256': freeze['source_phase']['result_sha256'],
                  'format_baseline': source_result['format_baseline'],
                  'no_science_tasks': True, 'automatic_retries': 0, 'production_ttl_or_budget_changed': False,
                  'tests_before_fix_fmt': True, 'old_v7_binary_preserved': source_result['preserved_v7_binary'],
                  'held_fixture_python': PYTHON, 'independent_science_n': 0, 'adoption': 'NO_ADOPTION'}
        save(args.output / 'INTENT.json', encode(intent))
        metadata = command([CARGO, 'metadata', '--no-deps', '--format-version=1', '--locked', '--offline'],
                           args.output, 'METADATA')
        require(successful(metadata), 'real scoped Cargo metadata')
        meta_path = str(args.output / 'METADATA.stdout')
        meta = decode(read(meta_path))
        require(meta['workspace_root'] == str(ROOT / 'codex-rs'), 'actual native workspace metadata')
        require(set(CRATES) <= {p['name'] for p in meta['packages']}, 'four real packages')
        # Same explicit selection and local profile as the repository just-test
        # wrapper; no deps()/rdeps() filter or all-features expansion.
        cfg = read(ROOT / 'codex-rs/.config/nextest.toml').decode()
        require(not re.search(r'\b(?:rdeps|deps)\s*\(', cfg), 'scoped catalog requires graph-free repository config')
        packages = [arg for name in CRATES for arg in ['-p', name]]
        list_base = [CARGO, 'nextest', 'list', '--message-format', 'json', '--cargo-metadata', meta_path, '--locked']
        core_catalog = listing(args.output, 'LIST-CORE', command(list_base + packages, args.output, 'LIST-CORE'), False)
        required = require_names(core_catalog, freeze['required_core_tests'])
        require(set(CRATES) <= {r['package'] for r in core_catalog['all_tests']}, 'actual catalog covers all four crates')
        cli_args = ['-p', 'codex-hepta-agentd', '--bin', 'hepta-learning-research']
        cli_catalog = listing(args.output, 'LIST-CLI', command(list_base + cli_args, args.output, 'LIST-CLI'), False)
        cli_required = require_names(cli_catalog, freeze['required_cli_tests'])
        held = [r for r in core_catalog['all_tests'] if r['test'].endswith('::' + HELD_TEST)]
        require(len(held) == 1 and held[0]['ignored'] and held[0]['package'] == 'codex-hepta-agentd',
                'one exact ignored held-bootstrap mechanism test')
        held_args = ['-p', 'codex-hepta-agentd', '-E', 'test(=' + held[0]['test'] + ')', '--run-ignored', 'only']
        held_catalog = listing(args.output, 'LIST-HELD', command(list_base + held_args, args.output, 'LIST-HELD'), True)
        require(held_catalog['expected_tests'] == 1, 'only newly requested held fixture')
        held_required = require_names(held_catalog, [HELD_TEST])
        catalogs = {'core': core_catalog, 'cli': cli_catalog, 'held': held_catalog,
                    'all_frozen_before_first_test': True}
        save(args.output / 'CATALOGS-FROZEN.json', encode(catalogs))
        require(snapshot(ROOT, expected) == expected, 'catalog builds changed no frozen source')
        options = ['--retries', '0', '--success-output', 'immediate']
        cases = [('core', 'TEST', packages + ['--test-threads', '2'], core_catalog, required, None),
                 ('cli', 'CLI', cli_args + ['--test-threads', '1'], cli_catalog, cli_required, None),
                 ('held', 'HELD', held_args + ['--test-threads', '1'], held_catalog, held_required,
                  {**environment(), 'HEPTA_RESEARCH_HELD_PROGRAM_PYTHON': PYTHON})]
        for key, label, selection, catalog, anchors, env in cases:
            actual = command([JUST, 'test', *selection, *options], args.output, label, env=env)
            results[key] = assess(args.output, label, actual, catalog, anchors)
            if results[key]['result'] != 'PASS':
                break
        after = snapshot(ROOT, expected)
        save(args.output / 'SOURCE-AFTER.json', encode(after))
        old_ok = snapshot(OLD_ROOT, old) == old
        passed = all(results.get(key, {}).get('result') == 'PASS' for key in ['core', 'cli', 'held'])
        report = {'intent': intent, **{key: results.get(key) for key in ['core', 'cli', 'held']},
                  'source_unchanged': after == expected, 'old_source_unchanged': old_ok,
                  'tests_after_fix_or_fmt': 0, 'postfix_complete': False,
                  'result': 'TEST_PASS_POSTFIX_PENDING' if passed and after == expected and old_ok else 'FAILED_OR_MISSING_COVERAGE',
                  'actual_catalogs_sha256': sha(read(args.output / 'CATALOGS-FROZEN.json')),
                  'whole_wall_ns': time.perf_counter_ns() - started, 'automatic_retry': False}
        save(args.output / 'RESULT.json', encode(report))
        print(encode(report).decode(), flush=True)
        return 0 if report['result'] == 'TEST_PASS_POSTFIX_PENDING' else 1
    except BaseException as error:
        failure = {'error': repr(error), 'traceback': traceback.format_exc(), 'actual_returns': results,
                   'wall_ns': time.perf_counter_ns() - started, 'automatic_retry': False}
        print(encode(failure).decode(), flush=True)
        if owned:
            for label, path_root, graph in [('SOURCE-AFTER-FAILURE', ROOT, expected), ('OLD-SOURCE-AFTER-FAILURE', OLD_ROOT, old)]:
                if graph is None:
                    continue
                try:
                    actual = snapshot(path_root, graph)
                    save(args.output / (label + '.json'), encode(actual))
                    failure[label] = {'sha256': sha(encode(actual)), 'unchanged': actual == graph}
                except Exception as archive_error:
                    failure[label] = {'readback_error': repr(archive_error)}
            save(args.output / 'FAILURE.json', encode(failure))
        raise


if __name__ == '__main__':
    raise SystemExit(main())
