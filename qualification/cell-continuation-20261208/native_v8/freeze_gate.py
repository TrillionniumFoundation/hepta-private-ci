"""Local review step after actual Bazel returns and its lock bytes enter Git."""
import argparse
from pathlib import Path
import re
import subprocess
import zlib

from phase_io import CRATES, decode, encode, pinned, read, require, save, sha


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--packet', type=Path, required=True)
    parser.add_argument('--packet-sha256', required=True)
    parser.add_argument('--source-result', type=Path, required=True)
    parser.add_argument('--source-result-sha256', required=True)
    parser.add_argument('--source-map', type=Path, required=True)
    parser.add_argument('--remote-source-phase', type=Path, required=True)
    parser.add_argument('--required-tests', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{40}', args.source) and args.remote_source_phase.is_absolute(), 'explicit final source and phase')
    packet = decode(zlib.decompress(pinned(args.packet, args.packet_sha256)))
    result_raw = pinned(args.source_result, args.source_result_sha256)
    result = decode(result_raw)
    require(result['result'] == 'SOURCE_BAZEL_PASS_AWAITING_REVIEWED_GIT_FREEZE', 'actual source/Bazel pass')
    require(result['source_commit_before_bazel'] == packet['source_commit'], 'same prepared Git source')
    source_raw = pinned(args.source_map, result['source_after_sha256'])
    graph = decode(source_raw)
    def git(*argv):
        return subprocess.check_output(['git', '-C', str(args.repository), *argv])
    git('merge-base', '--is-ancestor', packet['source_commit'], args.source)
    changes = git('diff', '--name-only', packet['source_commit'], args.source, '--').decode().splitlines()
    # Include every actual graph input, such as docs included by include_str!,
    # as well as newly introduced native paths. Evidence-only commits may remain.
    native_prefixes = ('codex-rs/', 'scripts/', 'bazel/', 'patches/', 'tools/argument-comment-lint/', 'third_party/v8/')
    watched = {name for name in changes if name in graph or name.startswith(native_prefixes)
               or name in {'justfile', 'MODULE.bazel', 'MODULE.bazel.lock', '.bazelrc', '.bazelversion'}}
    require(watched <= {'MODULE.bazel.lock'}, 'no untested source switch after Bazel phase')
    final = []
    for row in packet['files']:
        data = git('show', args.source + ':' + row['path'])
        require(sha(data) == graph[row['path']], 'actual native/Bazel file is the final Git byte: ' + row['path'])
        final.append({'path': row['path'], 'sha256': sha(data), 'bytes': len(data)})
    for row in result['complete_changed_files']:
        require(row['path'] == 'MODULE.bazel.lock' and graph[row['path']] == row['sha256'], 'only reviewed Bazel lock delta')
    tests = decode(read(args.required_tests))
    require(set(tests) == {'core', 'cli'} and all(isinstance(tests[k], list) and tests[k] for k in tests),
            'explicit nonempty required case names before actual catalog')
    require(all(isinstance(name, str) and name for group in tests.values() for name in group), 'complete required names')
    for row in packet['phase_scripts']:
        require(sha(read(Path(__file__).with_name(row['path']))) == row['sha256'], 'same reviewed gate scripts')
    freeze = {'schema': 'hepta.native-v8-reviewed-test-freeze.v1', 'source_commit': args.source,
              'source_tree': git('rev-parse', args.source + '^{tree}').decode().strip(),
              'source_phase': {'directory': str(args.remote_source_phase), 'result_sha256': sha(result_raw),
                               'source_sha256': sha(source_raw)},
              'source_packet_sha256': args.packet_sha256, 'final_git_files': final,
              'phase_scripts': [{k: v for k, v in row.items() if k != 'data_base64'} for row in packet['phase_scripts']],
              'crates': CRATES, 'required_core_tests': tests['core'], 'required_cli_tests': tests['cli'],
              'actual_counts': 'freeze from nextest list before any test; never guessed',
              'native_tasks_authorized': False, 'production_ttl_or_budget_changed': False,
              'native_profile': 'verified V7 host profile plus exact final Git delta and actual Bazel lock',
              'tests_after_fix_or_fmt': 0, 'automatic_retries': 0}
    save(args.output, encode(freeze))
    print(encode({'path': str(args.output), 'bytes': args.output.stat().st_size,
                  'sha256': sha(read(args.output)), 'source_commit': args.source, 'native_commands_executed': 0}).decode())


if __name__ == '__main__':
    main()
