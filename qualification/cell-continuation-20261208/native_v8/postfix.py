"""After all V8 tests: actual CLI build, scoped fix, fmt, original-byte audit."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import time
import traceback
import zlib

from phase_io import (BINARY, CARGO, CRATES, JUST, OLD_ROOT, OLD_SOURCE, OLD_SOURCE_SHA, ROOT,
                      command, decode, encode, environment, full_file_row, identity, pinned, read,
                      require, save, sha, snapshot, successful)


def pin_binary(source):
    start = time.perf_counter_ns()
    with os.fdopen(os.open(BINARY, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        before = identity(stream.fileno())
        require(stat.S_ISREG(before[2]), 'actual normal CLI regular executable')
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        require(identity(stream.fileno()) == before, 'actual binary unchanged during full hash')
    return {'path': str(BINARY), 'bytes': before[3], 'sha256': digest, 'identity': before,
            'compiled_source_commit': source, 'full_hash_ns': time.perf_counter_ns() - start}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--gate', type=Path, required=True)
    parser.add_argument('--gate-result-sha256', required=True)
    args = parser.parse_args()
    began, owned, build, fix, fmt = time.perf_counter_ns(), False, None, None, None
    directory = args.gate / 'postfix'
    try:
        gate_raw = pinned(args.gate / 'RESULT.json', args.gate_result_sha256)
        gate = decode(gate_raw)
        source = gate['intent']['source_commit']
        require(gate['result'] == 'TEST_PASS_POSTFIX_PENDING' and gate['source_unchanged'] and gate['old_source_unchanged'],
                'actual full source gate passed')
        for name in ['core', 'cli', 'held']:
            result = gate[name]
            require(result['result'] == 'PASS' and result['returncode'] == 0
                    and result['every_catalog_case_passed'] and result['executed_tests'] == result['expected_tests']
                    and result['executed_tests'] > 0, 'complete actual ' + name + ' catalog gate')
        freeze = decode(read(args.gate / 'FREEZE.json'))
        require(sha(read(args.gate / 'FREEZE.json')) == gate['intent']['freeze_sha256'], 'same reviewed freeze')
        for row in freeze['phase_scripts']:
            require(sha(read(Path(__file__).with_name(row['path']))) == row['sha256'], 'exact reviewed postfix source')
        expected = decode(read(args.gate / 'SOURCE-AFTER.json'))
        require(snapshot(ROOT, expected) == expected, 'every original as-tested source byte')
        old = decode(pinned(OLD_SOURCE, OLD_SOURCE_SHA))
        require(snapshot(OLD_ROOT, old) == old, 'old v2 unchanged')
        prior = decode(read(Path(freeze['source_phase']['directory']) / 'SOURCE-PRIOR.json'))
        baseline = gate['intent']['format_baseline']['commit']
        require(not directory.exists() and not (args.gate / 'POSTFIX-RESULT.json').exists(), 'one create-only postfix attempt')
        directory.mkdir(mode=0o700)
        owned = True
        save(directory / 'INTENT.json', encode({'source_commit': source, 'gate_result_sha256': sha(gate_raw),
             'order': ['actual CLI build', 'pin actual executable', 'scoped four-crate fix', 'fmt against verified V7 projection', 'read-only audit'],
             'formatter_baseline': baseline, 'tests_after_fix_or_fmt': 0, 'automatic_retry': False,
             'rust_process_kill_or_timeout': False}))
        build = command([CARGO, 'build', '--locked', '-p', 'codex-hepta-agentd', '--bin', 'hepta-learning-research'],
                        directory, 'BUILD')
        require(successful(build) and snapshot(ROOT, expected) == expected, 'actual normal CLI build preserves tested source')
        before = pin_binary(source)
        save(directory / 'COMPILED-BINARY.json', encode(before))
        fix = command([JUST, 'fix', *[arg for crate in CRATES for arg in ['-p', crate]]], directory, 'FIX')
        after_fix = snapshot(ROOT, expected)
        save(directory / 'SOURCE-AFTER-FIX.json', encode(after_fix))
        # Preserve both real results even if scoped Clippy returns a refusal.
        fmt = command([JUST, 'fmt', '--base', baseline], directory, 'FMT')
        after = snapshot(ROOT, expected)
        save(directory / 'SOURCE-AFTER.json', encode(after))
        # Archive every full changed/new file, not merely Git's tracked diff.
        files = []
        for name in sorted(expected):
            if after[name] != prior.get(name):
                row = full_file_row(ROOT, name)
                row.update(as_tested_sha256=expected[name], after_fix_sha256=after_fix[name], prior_v7_sha256=prior.get(name))
                files.append(row)
        all_originals = encode({'schema': 'hepta.native-v8-complete-post-format-files.v1',
                                'compiled_source_commit': source, 'state': 'POST_FIX_FMT_NOT_RETESTED', 'files': files})
        packed = zlib.compress(all_originals, 9)
        save(directory / 'POST-FORMAT-FILES.json.zlib', packed)
        require(zlib.decompress(read(directory / 'POST-FORMAT-FILES.json.zlib')) == all_originals, 'full post-format originals readback')
        diff = subprocess.run(['git', '-C', str(ROOT), 'diff', '--binary', baseline, '--'], capture_output=True, env=environment())
        save(directory / 'WORKING-DIFF.patch', diff.stdout)
        save(directory / 'WORKING-DIFF.stderr', diff.stderr)
        final = pin_binary(source)
        unchanged = (before['sha256'], before['bytes']) == (final['sha256'], final['bytes'])
        old_ok = snapshot(OLD_ROOT, old) == old
        report = {'schema': 'hepta.native-post-test-phase.v1', 'compiled_source_commit': source,
                  'build': build, 'fix': fix, 'fmt': fmt, 'projection_git_baseline': baseline,
                  'source_changes': [{'path': name, 'before': expected[name], 'after_fix': after_fix[name], 'after': after[name]}
                                     for name in expected if expected[name] != after[name] or expected[name] != after_fix[name]],
                  'actual_binary_before_fix': before, 'actual_binary_after_fix': final,
                  'actual_binary_unchanged': unchanged, 'old_source_unchanged': old_ok,
                  'original_tested_source_unchanged_through_build': True,
                  'complete_post_format_files': {'files': len(files), 'file_bytes': sum(row['bytes'] for row in files),
                      'raw_bytes': len(all_originals), 'raw_sha256': sha(all_originals),
                      'compressed_bytes': len(packed), 'compressed_sha256': sha(packed)},
                  'diff_returncode': diff.returncode, 'tests_after_fix_or_fmt': 0,
                  'whole_wall_ns': time.perf_counter_ns() - began, 'automatic_retry': False,
                  'scientific_n': 0, 'adoption': 'NO_ADOPTION'}
        save(args.gate / 'POSTFIX-RESULT.json', encode(report))
        print(encode(report).decode(), flush=True)
        return 0 if all(successful(r) for r in [build, fix, fmt]) and unchanged and old_ok and diff.returncode == 0 else 1
    except BaseException as error:
        failure = {'error': repr(error), 'traceback': traceback.format_exc(), 'build': build, 'fix': fix, 'fmt': fmt,
                   'wall_ns': time.perf_counter_ns() - began, 'tests_after_fix_or_fmt': 0, 'automatic_retry': False}
        print(encode(failure).decode(), flush=True)
        if owned:
            save(directory / 'FAILURE.json', encode(failure))
        raise


if __name__ == '__main__':
    raise SystemExit(main())
