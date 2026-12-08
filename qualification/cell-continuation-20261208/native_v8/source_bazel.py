"""Remote V8 source/Bazel preparation only; tests require a later reviewed freeze."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import time
import traceback
import zlib

from phase_io import (BASE, BINARY, JUST, OLD_ROOT, OLD_SOURCE, OLD_SOURCE_SHA, ROOT, V7,
                      V7_BINARY_SHA, V7_POSTFIX_SHA, V7_SOURCE_SHA, command, decode, encode,
                      environment, full_file_row, identity, pinned, read, require, save, sha,
                      snapshot, source_path, successful, sync_directory)


def old_profile():
    raw = pinned(OLD_SOURCE, OLD_SOURCE_SHA)
    expected = decode(raw)
    require(len(expected) == 10812 and snapshot(OLD_ROOT, expected) == expected,
            'unchanged old v2 source epoch')
    return expected


def v7_profile():
    raw = pinned(V7 / 'SOURCE-AFTER.json', V7_SOURCE_SHA)
    require(len(raw) == 1459813, 'full original V7 source manifest length')
    before = decode(raw)
    require(len(before) == 10865, 'full original V7 source graph')
    postfix_raw = pinned(V7 / 'POSTFIX-RESULT.json', V7_POSTFIX_SHA)
    postfix = decode(postfix_raw)
    require(postfix['compiled_source_commit'] == BASE
            and all(postfix[k]['returncode'] == 0 for k in ['build', 'fix', 'fmt'])
            and postfix['tests_after_fix_or_fmt'] == 0 and postfix['actual_binary_unchanged'],
            'original V7 completed build/fix/fmt')
    expected, seen = dict(before), set()
    for change in postfix['source_changes']:
        name = change['path']
        require(name not in seen and expected[name] == change['before'], 'exact post-format preimage')
        seen.add(name)
        expected[name] = change['after']
    require(len(seen) == 13, 'complete thirteen post-format changes')
    require(decode(read(V7 / 'postfix/SOURCE-AFTER.json')) == expected,
            'derived source graph equals actual full post-format original')
    require(snapshot(ROOT, expected) == expected, 'every actual V7 post-format file byte')
    return expected, raw, postfix_raw


def preserve_v7_binary(directory):
    """Save the actual entire old executable before any source/target mutation."""
    start = time.perf_counter_ns()
    output = directory / 'V7-hepta-learning-research.bin'
    save(directory / 'BINARY-PRESERVATION-INTENT.json', encode({
        'source': str(BINARY), 'destination': str(output), 'expected_bytes': 909178824,
        'expected_sha256': V7_BINARY_SHA, 'create_only': True, 'native_source_mutated': False}))
    with os.fdopen(os.open(BINARY, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        before = identity(stream.fileno())
        require(stat.S_ISREG(before[2]) and before[3] == 909178824, 'actual complete V7 binary size')
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
        count, digest = 0, hashlib.sha256()
        with os.fdopen(fd, 'wb') as dest:
            while block := stream.read(4 * 1024 * 1024):
                require(dest.write(block) == len(block), 'complete old executable copy')
                count += len(block)
                digest.update(block)
            dest.flush()
            os.fsync(dest.fileno())
            require(identity(dest.fileno())[3] == count, 'saved old executable size')
        require(identity(stream.fileno()) == before and count == 909178824
                and digest.hexdigest() == V7_BINARY_SHA, 'exact actual V7 binary and unchanged original FD')
    with output.open('rb') as saved:
        require(hashlib.file_digest(saved, 'sha256').hexdigest() == V7_BINARY_SHA,
                'independent full saved executable readback')
    sync_directory(directory)
    result = {'source': str(BINARY), 'path': str(output), 'bytes': count, 'sha256': digest.hexdigest(),
              'original_retained_fd_identity': before, 'complete_copy_and_readback_ns': time.perf_counter_ns() - start,
              'scientific_n': 0, 'source_and_target_mutations_before_verified_copy': 0}
    save(directory / 'BINARY-PRESERVED.json', encode(result))
    return result


def formatter_baseline(expected, directory):
    # Use a separate index. Never reset the working tree, existing index, refs,
    # or the real historical commits. This is explicitly a native-profile tree.
    require((ROOT / '.git').is_dir(), 'existing owned V7 formatter repository')
    env = environment()
    env['GIT_INDEX_FILE'] = str(directory / 'V7-FORMAT-INDEX')
    env.update(GIT_AUTHOR_NAME='Hepta Research', GIT_AUTHOR_EMAIL='hepta-research@users.noreply.github.com',
               GIT_COMMITTER_NAME='Hepta Research', GIT_COMMITTER_EMAIL='hepta-research@users.noreply.github.com')
    def git(args, raw=None):
        result = subprocess.run(['git', '-C', str(ROOT), *args], input=raw, capture_output=True, env=env)
        require(result.returncode == 0, 'formatter-only Git operation: ' + result.stderr.decode(errors='replace'))
        return result.stdout
    old_head = git(['rev-parse', 'HEAD']).decode().strip()
    require(old_head == '85aaf9e1be2c8eba4849f070720c1a3a67cc8fee', 'original V7 local formatter baseline')
    paths = b'\0'.join(name.encode() for name in sorted(expected)) + b'\0'
    save(directory / 'V7-FORMAT-PATHS.zlist', paths)
    git(['read-tree', '--empty'])
    git(['-c', 'core.autocrlf=false', 'add', '-f', '--pathspec-from-file=' + str(directory / 'V7-FORMAT-PATHS.zlist'), '--pathspec-file-nul'])
    tree = git(['write-tree']).decode().strip()
    commit = git(['-c', 'commit.gpgsign=false', 'commit-tree', tree, '-p', old_head],
                 b'Research formatter projection of independently verified V7 post-format native profile\n').decode().strip()
    require(snapshot(ROOT, expected) == expected and git(['rev-parse', 'HEAD']).decode().strip() == old_head,
            'formatter projection changed no working bytes or branch')
    result = {'commit': commit, 'tree': tree, 'original_local_head_unchanged': old_head,
              'scope': '10865 verified V7 post-format files; formatter base, not original Git source history'}
    save(directory / 'FORMAT-BASELINE.json', encode(result))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--packet', type=Path, required=True)
    parser.add_argument('--packet-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    began, owned, bazel = time.perf_counter_ns(), False, None
    expected = None
    try:
        require(args.output.is_absolute() and not os.path.lexists(args.output), 'new source/Bazel phase directory')
        packed = pinned(args.packet, args.packet_sha256)
        packet_raw = zlib.decompress(packed)
        packet = decode(packet_raw)
        require(packet['schema'] == 'hepta.native-v8-source-packet.v1' and packet['base_source'] == BASE
                and packet['v7_postfix_sha256'] == V7_POSTFIX_SHA, 'explicit V8 packet base')
        for row in packet['phase_scripts']:
            require(sha(read(Path(__file__).with_name(row['path']))) == row['sha256'], 'exact frozen phase script')
        expected, original_graph, postfix = v7_profile()
        old = old_profile()
        prepared, seen = [], set()
        for row in packet['files']:
            name, raw = row['path'], base64.b64decode(row['data_base64'], validate=True)
            require(name not in seen and sha(raw) == row['sha256'] and len(raw) == row['bytes'], 'unique exact Git source bytes')
            seen.add(name)
            path = source_path(ROOT, name)
            if name in expected:
                require(expected[name] == row['previous_sha256'], 'actual source preimage differs: ' + name)
            elif os.path.lexists(path):
                require(row['kind'] == 'required-build-input' and sha(read(path)) == row['previous_sha256'],
                        'unknown preexisting source cannot be overwritten: ' + name)
            else:
                require(row['previous_sha256'] is None or row['kind'] == 'required-build-input',
                        'missing prior native source: ' + name)
            prepared.append((row, raw, os.path.lexists(path)))
        args.output.mkdir(mode=0o700)
        owned = True
        save(args.output / 'PACKET.json', packet_raw)
        save(args.output / 'V7-SOURCE-ORIGINAL.json', original_graph)
        save(args.output / 'V7-POSTFIX-ORIGINAL.json', postfix)
        save(args.output / 'SOURCE-PRIOR.json', encode(expected))
        save(args.output / 'INTENT.json', encode({'schema': 'hepta.native-v8-source-bazel-intent.v1',
             'source_commit': packet['source_commit'], 'source_tree': packet['source_tree'],
             'packet_sha256': args.packet_sha256, 'order': ['preserve entire old CLI', 'formatter projection', 'exact source delta', 'Bazel lock update'],
             'automatic_retry': False, 'tests_executed_by_phase': 0, 'native_tasks': 0}))
        binary = preserve_v7_binary(args.output)
        baseline = formatter_baseline(expected, args.output)
        applied = []
        for row, raw, exists in prepared:
            path = source_path(ROOT, row['path'])
            if exists and sha(read(path)) == row['sha256']:
                applied.append({'path': row['path'], 'action': 'verified unchanged'})
            else:
                if exists:
                    require(sha(read(path)) == row['previous_sha256'], 'source changed after preflight')
                path.parent.mkdir(parents=True, exist_ok=True)
                # A unique sibling temp prevents an interrupted write from
                # presenting truncated new source. Every partial phase stays failed.
                temp = path.with_name(path.name + '.hepta-v8-source-new')
                save(temp, raw)
                os.chmod(temp, row['mode'])
                if exists:
                    os.replace(temp, path)
                else:
                    os.link(temp, path)
                    temp.unlink()
                sync_directory(path.parent)
                applied.append({'path': row['path'], 'action': 'replaced exact preimage' if exists else 'created absent'})
            expected[row['path']] = row['sha256']
        require(snapshot(ROOT, expected) == expected, 'full synced source graph')
        save(args.output / 'SOURCE-BEFORE-BAZEL.json', encode(expected))
        save(args.output / 'SYNC.json', encode(applied))
        bazel = command([JUST, 'bazel-lock-update'], args.output, 'BAZEL', cwd=ROOT)
        after = snapshot(ROOT, expected)
        save(args.output / 'SOURCE-AFTER-BAZEL.json', encode(after))
        changed = [name for name in expected if expected[name] != after[name]]
        files = [full_file_row(ROOT, name) for name in changed]
        save(args.output / 'BAZEL-CHANGED-FILES.json', encode(files))
        require(snapshot(OLD_ROOT, old) == old, 'old v2 source remained unchanged')
        allowed = set(changed) <= {'MODULE.bazel.lock'}
        result = {'schema': 'hepta.native-v8-source-bazel-result.v1', 'source_commit_before_bazel': packet['source_commit'],
                  'source_tree_before_bazel': packet['source_tree'], 'source_files': len(after), 'bazel': bazel,
                  'complete_changed_files': files, 'only_expected_lock_changed': allowed,
                  'old_source_unchanged': True, 'preserved_v7_binary': binary, 'format_baseline': baseline,
                  'source_after_sha256': sha(read(args.output / 'SOURCE-AFTER-BAZEL.json')),
                  'result': 'SOURCE_BAZEL_PASS_AWAITING_REVIEWED_GIT_FREEZE' if successful(bazel) and allowed else 'FAILED',
                  'wall_ns': time.perf_counter_ns() - began, 'tests_executed': 0, 'native_tasks': 0,
                  'automatic_retry': False, 'source_is_not_yet_authorized_for_test': True}
        save(args.output / 'RESULT.json', encode(result))
        print(encode({k: v for k, v in result.items() if k != 'complete_changed_files'}).decode(), flush=True)
        return 0 if successful(bazel) and allowed else 1
    except BaseException as error:
        failure = {'schema': 'hepta.native-v8-source-bazel-failure.v1', 'error': repr(error),
                   'traceback': traceback.format_exc(), 'bazel': bazel, 'owned_output': owned,
                   'wall_ns': time.perf_counter_ns() - began, 'native_tasks': 0, 'automatic_retry': False}
        print(encode(failure).decode(), flush=True)
        if owned:
            if expected is not None:
                try:
                    actual = snapshot(ROOT, expected)
                    save(args.output / 'SOURCE-AFTER-FAILURE.json', encode(actual))
                    failure['source_readback_sha256'] = sha(encode(actual))
                except Exception as archive_error:
                    failure['source_readback_error'] = repr(archive_error)
            save(args.output / 'FAILURE.json', encode(failure))
        raise


if __name__ == '__main__':
    raise SystemExit(main())
