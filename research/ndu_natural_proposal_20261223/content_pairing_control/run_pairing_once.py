"""One source-pinned child with complete originals; no automatic retry."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile

CAP, FILE_CAP = 33554432, 512
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
SOURCE_FILES = {
    'pairing_inputs.py', 'pairing_scores.py', 'run_content_pairing.py',
    'qualify_pairing.py', 'entrypoint.py', 'PROTOCOL.json',
    'IMPLEMENTATION_PLAN_ZH.md', 'README_ZH.md',
    'inherited/audit_bank.py', 'inherited/audit_bundle.py', 'inherited/audit_codec.py',
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode()


def parse(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, 'Duplicate original JSON field')
            out[key] = value
        return out
    def reject(_):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def stamp(info):
    return {key: getattr(info, key) for key in FIELDS}


def read(path, cap=CAP):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, 'Canonical original path')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
         and 0 <= info.st_size <= cap, 'Bounded regular single-link original')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(info), 'Opened original identity')
        raw = stream.read(cap + 1)
        need(len(raw) == info.st_size and stamp(os.fstat(stream.fileno())) == stamp(info),
             'Complete original read')
    need(stamp(path.lstat()) == stamp(info), 'Original path unchanged')
    return raw, dict(identity(raw), stat=stamp(info))


def write(path, raw):
    path = Path(path)
    need(type(raw) is bytes, 'Whole original bytes only')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(path.parent.resolve() == path.parent, 'No output parent symlink')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        need(stream.write(raw) == len(raw), 'Complete output write')
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path, max(len(raw), 1))[0] == raw, 'Full output readback')
    return identity(raw)


def fresh(path, protected):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and not path.exists() and not path.is_symlink(),
         'Fresh canonical output before mkdir')
    for other in protected:
        other = Path(other).resolve()
        scope = other if other.is_dir() else other.parent
        need(not path.is_relative_to(scope) and not scope.is_relative_to(path),
             'Output cannot overlap immutable original scope')
    return path


def source_read(root, expected):
    words, observed = {}, {}
    words['SOURCE_MANIFEST.json'], observed['SOURCE_MANIFEST.json'] = read(root / 'SOURCE_MANIFEST.json', 65536)
    need(identity(words['SOURCE_MANIFEST.json']) == expected, 'Fixed complete source manifest')
    manifest = parse(words['SOURCE_MANIFEST.json'])
    need(set(manifest) == {'schema', 'files'} and manifest['schema'] == 'natural-content-pairing-source-v1'
         and set(manifest['files']) == SOURCE_FILES, 'Exact closed scientific source list')
    for name in sorted(SOURCE_FILES):
        words[name], observed[name] = read(root / name, 262144)
        need(identity(words[name]) == manifest['files'][name], 'Every scientific source byte')
    return words, observed


def stage_read(root, expected):
    words, observed = source_read(root, expected)
    names, directories = set(), set()
    def walk_error(error):
        raise error
    for parent, children, files in os.walk(root, followlinks=False, onerror=walk_error):
        parent = Path(parent)
        directories.add(parent.relative_to(root).as_posix())
        need(directories <= {'.', 'inherited'} and len(children) <= 1
             and stat.S_ISDIR(parent.lstat().st_mode)
             and all(stat.S_ISDIR((parent / child).lstat().st_mode) for child in children),
             'Complete stage namespace has no unlisted directory')
        names.update((parent / name).relative_to(root).as_posix() for name in files)
        need(len(names) <= len(words), 'Bounded exact staged file list')
    need(names == set(words) and directories == {'.', 'inherited'}, 'Only declared staged source files')
    return words, observed


def inventory(roots):
    records, paths, directories, total = {}, {}, 0, 0
    def walk_error(error):
        raise error
    for prefix, root in roots.items():
        if not root.exists():
            continue
        need(root.is_dir() and not root.is_symlink(), 'Original output root directory')
        for parent, children, names in os.walk(root, followlinks=False, onerror=walk_error):
            parent = Path(parent)
            need(stat.S_ISDIR(parent.lstat().st_mode), 'No directory symlink')
            directories += 1
            need(directories <= 1024, 'Complete bounded directory inventory')
            for child in children:
                need(stat.S_ISDIR((parent / child).lstat().st_mode), 'No special child directory')
            for name in names:
                path = parent / name
                raw, observed = read(path)
                key = prefix + '/' + path.relative_to(root).as_posix()
                need(key not in records, 'Unique complete original namespace')
                records[key], paths[key] = observed, path
                total += len(raw)
                need(total <= CAP and len(records) <= FILE_CAP, 'Complete raw originals cap; never truncate')
    return records, paths, total


def child_gate(mode, root, sources):
    rows, _, _ = inventory({'child': root})
    actual = {key[6:]: {k: row[k] for k in ('bytes', 'sha256')} for key, row in rows.items()}
    def obj(name):
        raw, _ = read(root / name)
        return parse(raw)
    if mode == 'qualify':
        terminal, listing = obj('QUALIFICATION.json'), obj('FILE_MANIFEST.json')
        need(terminal['passed'] is True and terminal['all_source_bytes_and_stats_unchanged'] is True
             and terminal['actual_diagnostic_CLI_integration_qualified'] is False
             and terminal['actual_bank_tree_model_or_target_opened'] is False
             and terminal['unexpected_failure_files'] == [], 'Complete synthetic child terminal')
        protocol = obj('source/PROTOCOL.json')
        need([row['id'] for row in terminal['cases']] == protocol['synthetic_cases']
             and all(row['passed'] is True for row in terminal['cases'])
             and terminal['expected_rejections'] == protocol['synthetic_expected_rejections'],
             'All prospective synthetic cases and expected rejection originals')
        need(listing['schema'] == 'synthetic-original-files-v1', 'Synthetic manifest schema')
        wanted = set(actual) - {'FILE_MANIFEST.json', 'QUALIFICATION.json'}
        need(set(listing['files']) == wanted
             and all(listing['files'][name] == actual[name] for name in wanted),
             'Every synthetic original accounted for')
        desc = terminal['file_manifest']
        need(desc == dict(name='FILE_MANIFEST.json', **actual['FILE_MANIFEST.json']),
             'Synthetic original manifest binding')
    else:
        terminal, content, listing = obj('TERMINAL.json'), obj('PAIRING_CONTENT.private.json'), obj('OUTPUT_MANIFEST.json')
        need('FINALIZATION_FAILURE.json' not in actual and terminal['passed'] is True
             and terminal['finalization_complete'] is True and content['passed'] is False
             and content['finalization_pending'] is True and content['arithmetic_completed'] is True
             and content['failures'] == [], 'Complete actual finalization, no failure override')
        need(content['completed_checkpoints'] == 5 and content['matrix_count'] == 25
             and content['matrix_cells'] == 1600 and content['payload_occurrences'] == 3040
             and content['complete_original_leaf_sources'] == 2920,
             'All predeclared actual diagnostic counts')
        wanted = set(actual) - {'OUTPUT_MANIFEST.json', 'TERMINAL.json'}
        need(listing['schema'] == 'saved-content-pairing-complete-output-v1'
             and set(listing['files']) == wanted and listing['absent_attempts'] == [],
             'Every intended actual original and no extras')
        for name in wanted:
            row = listing['files'][name]
            need({k: row[k] for k in ('bytes', 'sha256')} == actual[name]
                 and row['attempt']['complete'] is True and row['attempt']['durability_confirmed'] is True
                 and row['attempt']['intended'] == actual[name], 'Complete durable actual write')
        for key, name in (('content', 'PAIRING_CONTENT.private.json'), ('manifest', 'OUTPUT_MANIFEST.json')):
            need(terminal[key] == dict(name=name, **actual[name]), 'Actual terminal binds original bytes')
        need(obj('SCORE_CACHE.private.json')['complete_accounting'] is True, 'Complete original occurrence cache')
    for prefix in ('source', 'source_after'):
        for name, raw in sources.items():
            need(actual[prefix + '/' + name] == identity(raw), 'Child retained all exact source words')
    return {'passed': True, 'mode': mode, 'complete_child_files': len(actual)}


def process_group_alive(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


def execute(args):
    os.umask(0o077)
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode, 'Invoke the reviewed outer control with -I -B')
    started = time.monotonic()
    original, original_id = read(args.prospective, 65536)
    need(identity(original)['sha256'] == args.prospective_sha256, 'External prospective identity')
    p = parse(original)
    keys = {'schema', 'mode', 'source_root', 'source_manifest', 'controller_source', 'request',
            'output_directory', 'control_directory', 'archive_path', 'wall_seconds',
            'cleanup_seconds', 'raw_bytes_cap', 'raw_files_cap', 'automatic_retry'}
    need(set(p) == keys and p['schema'] == 'saved-content-pairing-once-control-v1'
         and p['mode'] in ('qualify', 'diagnostic') and p['wall_seconds'] == 600
         and type(p['wall_seconds']) is int and p['cleanup_seconds'] == 10
         and type(p['cleanup_seconds']) is int and p['raw_bytes_cap'] == CAP
         and p['raw_files_cap'] == FILE_CAP and p['automatic_retry'] is False, 'Exact bounded once contract')
    own_raw, own_id = read(Path(__file__).resolve(), 262144)
    need(identity(own_raw) == p['controller_source'], 'Exact reviewed control source')
    source_root = Path(p['source_root'])
    words, source_before = source_read(source_root, p['source_manifest'])
    protected = [source_root, Path(args.prospective).parent, Path(__file__).resolve().parent]
    request_raw, request_before = None, None
    if p['mode'] == 'diagnostic':
        need(type(p['request']) is dict and set(p['request']) == {'path', 'bytes', 'sha256'},
             'Exact original request descriptor')
        request_raw, request_before = read(p['request']['path'], 65536)
        need(identity(request_raw) == {k: p['request'][k] for k in ('bytes', 'sha256')}, 'Actual request bytes')
        request = parse(request_raw)
        need(set(request) == {'schema', 'archive', 'bank_root', 'audit_terminal', 'audit_control'}
             and request['schema'] == 'saved-training-content-pairing-request-v1', 'Actual fixed request schema')
        protected.extend([p['request']['path'], request['archive'], request['bank_root'],
                          request['audit_terminal'], request['audit_control']])
    else:
        need(p['request'] is None, 'Synthetic run has no actual request')
    output = fresh(p['output_directory'], protected)
    control = fresh(p['control_directory'], protected)
    archive = fresh(p['archive_path'], protected)
    receipt_path = fresh(str(archive) + '.receipt.private.json', protected)
    destinations = (output, control, archive, receipt_path)
    need(all(not a.is_relative_to(b) and not b.is_relative_to(a)
             for i, a in enumerate(destinations) for b in destinations[i+1:]),
         'Distinct non-overlapping output, control, archive and receipt paths')
    control.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(control / 'PROSPECTIVE.original.json', original)
    write(control / 'CONTROLLER.original.py', own_raw)
    write(control / 'SOURCE_IDENTITIES_BEFORE.json', canonical(source_before))
    for name, raw in words.items():
        write(control / 'source_before' / name, raw)
    if request_raw is not None:
        write(control / 'REQUEST.original.json', request_raw)
    staged_root = control / 'source_before'
    stage_words, stage_before = stage_read(staged_root, p['source_manifest'])
    need(stage_words == words, 'Exact isolated staged bytes before launch')
    write(control / 'STAGED_SOURCE_IDENTITIES_BEFORE.json', canonical(stage_before))
    argv = [sys.executable, '-I', '-B', str(staged_root / 'entrypoint.py'),
            '--mode', p['mode'], '--source-manifest-sha256', p['source_manifest']['sha256'],
            '--output', str(output)]
    if request_raw is not None:
        argv += ['--request', p['request']['path'], '--request-sha256', p['request']['sha256']]
    write(control / 'LAUNCH_INTENT.json', canonical({'argv': argv, 'automatic_retry': False,
          'maximum_child_launches': 1, 'wall_seconds': 600, 'cleanup_seconds_total_max': 10}))
    child, exit_code, timed_out, cleanup_wait_attempted = None, None, False, False
    errors, gate, after = [], None, {}
    def failure(stage):
        raw = traceback.format_exc().encode()
        errors.append({'stage': stage, 'trace_file': 'FAILURE_%02d.original.txt' % (len(errors) + 1)})
        errors[-1]['trace_retained'] = False
        try:
            sys.stderr.buffer.write(raw)
        except BaseException:
            pass
        try:
            write(control / errors[-1]['trace_file'], raw)
            errors[-1]['trace_retained'] = True
        except BaseException:
            try:
                traceback.print_exc(file=sys.stderr)
            except BaseException:
                pass
    try:
        with open(control / 'child.stdout.original.txt', 'xb', buffering=0) as stdout, \
             open(control / 'child.stderr.original.txt', 'xb', buffering=0) as stderr:
            child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                     start_new_session=True, cwd=str(staged_root))
            write(control / 'CHILD_CREATED.json', canonical({'pid': child.pid, 'argv': argv,
                  'monotonic_after_launch': time.monotonic(), 'launch_count': 1}))
            try:
                exit_code = child.wait(timeout=max(0.0, started + 600 - time.monotonic()))
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                cleanup_wait_attempted = True
                exit_code = child.wait(timeout=10)
        need(exit_code == 0 and not timed_out and not process_group_alive(child.pid),
             'One child truly exited0 without timeout or remaining process group')
        gate = child_gate(p['mode'], output, words)
    except BaseException:
        failure('child-or-completion')
        if child is not None and process_group_alive(child.pid):
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if child.poll() is None and not cleanup_wait_attempted:
                cleanup_wait_attempted = True
                try:
                    exit_code = child.wait(timeout=10)
                except BaseException:
                    failure('single-cleanup-wait')
    finally:
        if child is not None and exit_code is None:
            exit_code = child.poll()
        for name in sorted(words):
            try:
                raw, after[name] = read(source_root / name, 262144)
                write(control / 'source_after' / name, raw)
                need(raw == words[name] and after[name] == source_before[name], 'Unchanged original source')
            except BaseException:
                failure('source-postcheck:' + name)
        write(control / 'SOURCE_IDENTITIES_AFTER.json', canonical(after))
        try:
            stage_words, stage_after = stage_read(staged_root, p['source_manifest'])
            write(control / 'STAGED_SOURCE_IDENTITIES_AFTER.json', canonical(stage_after))
            need(stage_words == words and stage_after == stage_before, 'Exact isolated source stage unchanged')
        except BaseException:
            failure('complete-source-stage-postcheck')
        try:
            raw, observed = read(args.prospective, 65536)
            write(control / 'PROSPECTIVE_AFTER.original.json', raw)
            need(raw == original and observed == original_id, 'Unchanged external prospective')
            raw, observed = read(Path(__file__).resolve(), 262144)
            write(control / 'CONTROLLER_AFTER.original.py', raw)
            need(raw == own_raw and observed == own_id, 'Unchanged outer control source')
            if request_raw is not None:
                raw, observed = read(p['request']['path'], 65536)
                write(control / 'REQUEST_AFTER.original.json', raw)
                need(raw == request_raw and observed == request_before, 'Unchanged actual request')
        except BaseException:
            failure('control-or-request-postcheck')
    alive = child is not None and process_group_alive(child.pid)
    result = {'schema': 'content-pairing-original-control-result-v1', 'final_archive_pending': True,
              'passed': False, 'candidate_gate': gate, 'errors': errors, 'child_exit_code': exit_code,
              'child_launches': int(child is not None), 'timed_out': timed_out,
              'cleanup_wait_attempted': cleanup_wait_attempted, 'process_group_alive': alive,
              'automatic_retry': False, 'original_science_or_prior_run_reexecuted': False,
              'wall_seconds_before_archive': time.monotonic() - started}
    write(control / 'CONTROL_RESULT.json', canonical(result))
    need(not alive, 'No packaging while owned child group remains alive; preserve complete prefix')
    roots = {'control': control, 'child': output}
    listing, _, total = inventory(roots)
    write(control / 'RAW_MANIFEST.json', canonical({'schema': 'complete-pairing-control-originals-v1',
          'files': listing, 'original_bytes': total, 'manifest_excludes_itself': True}))
    complete, paths, raw_bytes = inventory(roots)
    need({k: v for k, v in complete.items() if k != 'control/RAW_MANIFEST.json'} == listing,
         'Full namespace unchanged while creating manifest')
    archive.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(archive, 'xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as out:
            for name in sorted(complete):
                raw, observed = read(paths[name])
                need(observed == complete[name], 'Original bytes/stat unchanged during full packing')
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100600 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                out.writestr(info, raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(inventory(roots)[0] == complete, 'Every complete raw original remains unchanged after packing')
    packed, packed_id = read(archive)
    with zipfile.ZipFile(archive) as check:
        names = check.namelist()
        need(len(names) == len(set(names)) == len(complete) and set(names) == set(complete),
             'Exact complete archive namespace')
        for name in names:
            need(identity(check.read(name)) == {k: complete[name][k] for k in ('bytes', 'sha256')},
                 'Every archive member full CRC and SHA')
    packed_after, packed_after_id = read(archive)
    need(packed_after == packed and packed_after_id == packed_id, 'Whole archive unchanged after independent CRC/SHA pass')
    passed = not errors and gate is not None and exit_code == 0 and not timed_out
    receipt = {'schema': 'content-pairing-complete-control-archive-v1', 'passed': passed,
               'archive': identity(packed), 'members': len(complete), 'raw_bytes': raw_bytes,
               'all_member_CRC_SHA_and_original_namespace_verified': True,
               'child_exit_code': exit_code, 'child_launches': int(child is not None),
               'source_manifest': p['source_manifest'], 'prospective': identity(original),
               'controller_source': identity(own_raw), 'mode': p['mode'],
               'automatic_retry': False, 'actual_outer_exit0_required': True,
               'total_control_wall_seconds_before_final_receipt': time.monotonic() - started,
               'timing_scope': '600s launch+child wait; at most one10s cleanup wait; bounded capture/packing additional'}
    write(receipt_path, canonical(receipt))
    print(canonical(receipt).decode(), end='')
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prospective', type=Path, required=True)
    parser.add_argument('--prospective-sha256', required=True)
    args = parser.parse_args()
    return execute(args)


if __name__ == '__main__':
    raise SystemExit(main())
