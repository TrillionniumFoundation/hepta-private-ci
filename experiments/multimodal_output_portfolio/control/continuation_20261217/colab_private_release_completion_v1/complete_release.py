#!/usr/bin/env python3
"""Complete one verified, terminated nine-file prefix. Never activate or run it."""
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import PurePosixPath
import pwd
import resource
import signal
import stat
import sys
import time

HOME_PATH = '/home/qian-qi'
ORIGINAL_TASK = HOME_PATH + '/HeptaRuntimeTasks/ndu-colab-private-release-install-v1'
TASK = HOME_PATH + '/HeptaRuntimeTasks/ndu-colab-private-release-completion-v1'
SOURCE = TASK + '.py'
FAILED_JOB = '1a2918f56ee-774e-af35'
ORIGINAL_SOURCE_SHA = 'd8043d8a957cb26024c8fe70eb162e2480c499f0f4f02777ffbe2e6e4c6a4d27'
ORIGINAL_INPUT_SHA = '908c88376e0bf480cb7f6412151f3782e5a3112a020a619b9da1d56c8c090529'
PYTHON = '/usr/bin/python3.14'
PYTHON_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
ROOTS = (
    HOME_PATH + '/.hepta-colab-releases/private-inputs-process-v1',
    HOME_PATH + '/.hepta-colab-releases/private-inputs-process-control-v1',
    HOME_PATH + '/.hepta-kaggle-adoption-releases/v14-colab-private-inputs-process-v1',
    HOME_PATH + '/.hepta-colab-releases/private-inputs-process-dispatch-v1',
)
LIVE = (HOME_PATH + '/.local/bin/hepta-colab-account',
        HOME_PATH + '/.config/hepta-colab/release-map.json',
        HOME_PATH + '/.local/bin/hepta-compute')
MAX_INPUT, MAX_FILE, MAX_TOTAL = 1 << 20, 4 << 20, 16 << 20
START_WALL, START_CPU = time.monotonic(), time.process_time()


class InstallError(Exception):
    pass


def need(value, code):
    if not value:
        raise InstallError(code)


def progress(stage, **fields):
    print(json.dumps({'schema': 'hepta-colab-private-completion-progress-v1',
                      'stage': stage, 'wall_seconds': time.monotonic() - START_WALL,
                      **fields}, sort_keys=True), flush=True)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'


def parsed(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'DUPLICATE_JSON_KEY')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'NONFINITE_JSON'))


def fingerprint(info):
    return {key: getattr(info, 'st_' + key) for key in
            ('dev', 'ino', 'size', 'mtime_ns', 'ctime_ns', 'mode', 'uid', 'gid', 'nlink')}


def checked_path(path):
    need(isinstance(path, str) and path.startswith('/') and '\x00' not in path,
         'ABSOLUTE_PATH_REQUIRED')
    need(all(part not in ('', '.', '..') for part in path.split('/')[1:]), 'PATH_COMPONENT')
    return PurePosixPath(path)


@contextmanager
def parent(path):
    path = checked_path(path)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open('/', flags)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022,
                 'UNTRUSTED_DIRECTORY')
        yield fd, path.name
    finally:
        os.close(fd)


def read_file(path, *, expected=None, private=False, system=False, maximum=MAX_FILE):
    with parent(path) as (directory, name):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                     dir_fd=directory)
        try:
            before = os.fstat(fd)
            owner = 0 if system else os.geteuid()
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == owner,
                 'REGULAR_OWNER_REQUIRED')
            need(not before.st_mode & (0o077 if private else 0o022)
                 and not before.st_mode & 0o7000, 'FILE_MODE')
            need(0 <= before.st_size <= maximum, 'FILE_CAP')
            chunks, count = [], 0
            while True:
                chunk = os.read(fd, min(65536, maximum + 1 - count))
                if not chunk:
                    break
                chunks.append(chunk)
                count += len(chunk)
                need(count <= maximum, 'FILE_CAP')
            body = b''.join(chunks)
            after = os.fstat(fd)
            current = os.stat(name, dir_fd=directory, follow_symlinks=False)
            need(fingerprint(before) == fingerprint(after) == fingerprint(current), 'FILE_CHANGED')
        finally:
            os.close(fd)
    observed = {'path': path, 'bytes': len(body), 'sha256': sha(body), 'stat': fingerprint(before)}
    if expected is not None:
        need(observed['sha256'] == expected['sha256'], 'PREIMAGE_SHA_CHANGED')
        if expected.get('bytes') is not None:
            need(len(body) == expected['bytes'], 'PREIMAGE_SIZE_CHANGED')
    return body, observed


def absent(path):
    with parent(path) as (directory, name):
        try:
            os.stat(name, dir_fd=directory, follow_symlinks=False)
        except FileNotFoundError:
            return
    raise InstallError('CREATE_ONLY_TARGET_EXISTS')


def make_dir(path):
    with parent(path) as (directory, name):
        os.mkdir(name, mode=0o700, dir_fd=directory)
        os.fsync(directory)


def create_file(path, body, maximum=MAX_FILE):
    need(len(body) <= min(maximum, MAX_FILE), 'OUTPUT_FILE_CAP')
    with parent(path) as (directory, name):
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=directory)
        try:
            view = memoryview(body)
            while view:
                n = os.write(fd, view)
                need(n > 0, 'SHORT_WRITE')
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.fsync(directory)
    reread, info = read_file(path, private=True)
    need(reread == body, 'CREATE_READBACK')
    return info


def inventory(root, expected, directories):
    found, seen = {}, set()
    allowed = set(directories)
    def walk(path):
        need(path in allowed, 'UNEXPECTED_DIRECTORY')
        with parent(path + '/sentinel') as (directory, _):
            info = os.fstat(directory)
            need(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
                 'NEW_DIRECTORY_MODE')
            seen.add(path)
            names = sorted(os.listdir(directory))
            need(len(names) <= len(expected) + len(allowed), 'NAMESPACE_COUNT')
            for name in names:
                info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                child = path + '/' + name
                if stat.S_ISDIR(info.st_mode):
                    walk(child)
                else:
                    need(child in expected, 'UNEXPECTED_FILE')
                    body, record = read_file(child, expected=expected[child], private=True)
                    found[child] = {'bytes': len(body), 'sha256': record['sha256']}
    walk(root)
    need(seen == allowed and found == expected, 'EXACT_NAMESPACE_REQUIRED')
    return found


def completion_admission(config, receipt):
    extension = config['completion']
    original = dict(config)
    del original['completion']
    original.update(schema='hepta-colab-private-release-install-v1', out_root=ORIGINAL_TASK)
    original_raw, original_info = read_file(
        ORIGINAL_TASK + '/INSTALL_INPUT.original.json',
        expected={'bytes': 406914, 'sha256': ORIGINAL_INPUT_SHA}, private=True)
    need(canonical(original) == original_raw, 'ORIGINAL_49_PAYLOADS_CHANGED')
    _, source_info = read_file(ORIGINAL_TASK + '.py',
                              expected={'bytes': 15071, 'sha256': ORIGINAL_SOURCE_SHA}, private=True)
    terminal_pin = extension['normal_failed_terminal']
    terminal_raw = terminal_pin['raw_text'].encode('utf-8')
    need(len(terminal_raw) == terminal_pin['bytes'] and sha(terminal_raw) == terminal_pin['sha256'],
         'NORMAL_TERMINAL_RAW_IDENTITY')
    terminal = parsed(terminal_raw)
    need(terminal['job_id'] == FAILED_JOB and terminal['state'] == 'failed'
         and type(terminal['exit_code']) is int and terminal['exit_code'] == 124
         and terminal['timed_out'] is False and terminal['automatic_retry'] is False
         and terminal['output_complete'] is True and terminal['output_durable'] is True
         and terminal['terminal_publication_confirmed'] is True, 'ORIGINAL_JOB_NOT_TERMINATED')
    need(extension['original_job'] == FAILED_JOB
         and extension['failed_prefix_evidence']['git_blob'] == '7186921489a80cff0d093be04726158d4e382ca7',
         'FAILED_PREFIX_PROVENANCE')
    expected = {original_info['path']: {'bytes': original_info['bytes'],
                                        'sha256': original_info['sha256']}}
    inventory(ORIGINAL_TASK, expected, (ORIGINAL_TASK,))
    receipt.update(original_failed_job=FAILED_JOB, original_job_reclassified=False,
                   original_failed_terminal=terminal,
                   original_failed_terminal_raw={'bytes': len(terminal_raw), 'sha256': sha(terminal_raw)},
                   failed_prefix_evidence=extension['failed_prefix_evidence'],
                   original_install_source=source_info, original_install_input=original_info)
    progress('original_failed_job_and_original_input_verified', original_job=FAILED_JOB)
    return extension

def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(b, hard)
    resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
    return list(resource.getrlimit(kind))


def limits():
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(420)
    return {'CPU': lower(resource.RLIMIT_CPU, 40, 41),
            'AS': lower(resource.RLIMIT_AS, 256 << 20, 256 << 20),
            'FSIZE': lower(resource.RLIMIT_FSIZE, MAX_FILE, MAX_FILE),
            'NOFILE': lower(resource.RLIMIT_NOFILE, 64, 64),
            'CORE': lower(resource.RLIMIT_CORE, 0, 0)}


def closure_check(config, bodies, old_bodies):
    post = parsed(bodies[LIVE[1]])
    old = parsed(old_bodies[LIVE[1]])
    need(post['schema'] == old['schema'] == 2, 'MAP_SCHEMA')
    old_releases = old['job_registry']['releases']
    releases = post['job_registry']['releases']
    need(all(releases.get(key) == value for key, value in old_releases.items()), 'OLD_RELEASE_CHANGED')
    need(set(releases) == set(old_releases) | {'private-inputs-process-v1'}, 'RELEASE_SET')
    need(post['job_registry']['current'] == 'private-inputs-process-v1', 'CURRENT_RELEASE')
    job = releases['private-inputs-process-v1']
    for spec, root in ((job, ROOTS[0]), (post['control'], ROOTS[1])):
        need(spec['directory'] == root, 'CLOSURE_DIRECTORY')
        expected = {root + '/' + k: v for k, v in spec['files'].items()}
        actual = {p: sha(b) for p, b in bodies.items() if p.startswith(root + '/')}
        need(actual == expected, 'CLOSURE_FILE_MAP')
    runtime = parsed(bodies[ROOTS[2] + '/runtime-files.json'])
    expected = {ROOTS[2] + '/' + k: v for k, v in runtime['files'].items()}
    actual = {p: sha(b) for p, b in bodies.items() if p.startswith(ROOTS[2] + '/')
              and p.rsplit('/', 1)[1] not in ('bootstrap_fixed.py', 'runtime-files.json')}
    need(actual == expected and len(expected) == 16, 'ROUTER_CLOSURE')
    need({p: sha(b) for p, b in bodies.items() if p.startswith(ROOTS[3] + '/')} ==
         {ROOTS[3] + '/release_dispatcher.py': config['dispatcher_sha256']}, 'DISPATCHER_CLOSURE')


def install(config, receipt):
    need(config['schema'] == 'hepta-colab-private-release-completion-v1'
         and tuple(config['release_roots']) == ROOTS and config['out_root'] == TASK,
         'FIXED_INSTALL_IDENTITY')
    need(config['frozen_package_git_blob'] == '74a4871feadf3584ee14bcf3b920feefa710d03b',
         'FROZEN_PACKAGE')
    extension = completion_admission(config, receipt)
    rows = config['copies']
    need(len(rows) == 49 and len({x['destination'] for x in rows}) == 49, 'COPY_COUNT')
    release_rows = [r for r in rows if any(r['destination'].startswith(root + '/') for root in ROOTS)]
    need(len(release_rows) == 46 and {r['destination'] for r in rows if r not in release_rows} == set(LIVE),
         'RELEASE_SWITCH_SPLIT')
    need(tuple(config['activation_order']) == LIVE, 'ACTIVATION_ORDER')
    old_bodies, old_info, cache, bodies = {}, {}, {}, {}
    progress('checking_four_old_preimages')
    for row in config['preimages']:
        body, info = read_file(row['path'], expected=row, private=row['private'])
        if row['path'] in (LIVE[0], LIVE[2]):
            need(info['stat']['mode'] & stat.S_IXUSR, 'ORIGINAL_ENTRY_NOT_EXECUTABLE')
        old_bodies[row['path']], old_info[row['path']] = body, info
    need(set(LIVE) <= old_bodies.keys(), 'MISSING_LIVE_PREIMAGE')
    progress('loading_49_frozen_payloads')
    for row in rows:
        checked_path(row['destination'])
        if row['source_kind'] == 'prepared_local_postimage':
            blob = config['blobs'][row['sha256']]
            body = base64.b64decode(blob['data_base64'], validate=True)
            need(len(body) == blob['bytes'] and len(body) <= MAX_FILE and sha(body) == row['sha256'],
                 'EMBEDDED_BYTE_IDENTITY')
        else:
            need(row['source_kind'] == 'unchanged_deployed_file_with_required_hash', 'COPY_SOURCE_KIND')
            key = row['source']
            if key not in cache:
                cache[key] = read_file(key, expected=row)
            body, info = cache[key]
            need(info['sha256'] == row['sha256'], 'REUSED_IDENTITY_CONFLICT')
        bodies[row['destination']] = body
        need(sum(len(value) for value in bodies.values()) <= MAX_TOTAL, 'TOTAL_DESTINATION_CAP')
    need(len(old_info) == 4 and len(cache) == 31, 'ORIGINAL_READSET_COUNT')
    closure_check(config, bodies, old_bodies)
    progress('old_sources_and_release_closure_verified', reused_files=31, preimages=4)
    receipt['all_preimages_verified_before_create'] = True
    receipt['preimages'] = list(old_info.values())
    receipt['reused_sources'] = [v[1] for _, v in sorted(cache.items())]
    receipt['fixed_payload_bytes'] = sum(map(len, bodies.values()))
    prefix_rows = extension['preserved_release_files']
    need(len(prefix_rows) == 9 and len({r['path'] for r in prefix_rows}) == 9
         and [r['path'] for r in prefix_rows] == [r['destination'] for r in release_rows[:9]]
         and sum(r['bytes'] for r in prefix_rows) == 176568, 'FIXED_NINE_FILE_PREFIX')
    prefix = {r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in prefix_rows}
    for path, expected in prefix.items():
        need(expected == {'bytes': len(bodies[path]), 'sha256': sha(bodies[path])},
             'PREFIX_PRODUCT_IDENTITY')
    progress('checking_exact_four_release_prefix_namespaces', files=9)
    for root in ROOTS:
        expected = {p: v for p, v in prefix.items() if p.startswith(root + '/')}
        directories = (root, root + '/trusted') if root == ROOTS[2] else (root,)
        inventory(root, expected, directories)
    for row in prefix_rows:
        _, info = read_file(row['path'], expected=row, private=True)
        receipt['preserved_release_files'].append(info)
    need(len(release_rows[9:]) == 37, 'REMAINING_FILE_COUNT')
    absent(TASK)
    progress('creating_new_completion_task_only')
    make_dir(TASK)
    receipt['out_created'] = True
    create_file(TASK + '/COMPLETION_INPUT.original.json', canonical(config), maximum=MAX_INPUT)
    receipt['prefix_verified_before_any_create'] = True
    for index, row in enumerate(release_rows[9:], 1):
        progress('creating_missing_release_file', index=index, total=37, path=row['destination'])
        info = create_file(row['destination'], bodies[row['destination']])
        receipt['created_release_files'].append(info)
        progress('missing_release_file_readback_complete', index=index, total=37)
    progress('staging_three_activation_candidates_no_live_write')
    make_dir(TASK + '/activation_candidates')
    for index, path in enumerate(LIVE, 1):
        staged = TASK + '/activation_candidates/' + str(index) + '-' + PurePosixPath(path).name
        info = create_file(staged, bodies[path])
        receipt['activation_candidates'].append({'live_path': path, 'staged': info})
    progress('verifying_complete_four_release_namespaces')
    for root in ROOTS:
        expected = {path: {'bytes': len(body), 'sha256': sha(body)} for path, body in bodies.items()
                    if path.startswith(root + '/')}
        directories = (root, root + '/trusted') if root == ROOTS[2] else (root,)
        inventory(root, expected, directories)
    progress('verifying_original_nine_and_old_readset_unchanged')
    for before in receipt['preserved_release_files']:
        _, after = read_file(before['path'], expected=before, private=True)
        need(after == before, 'PRESERVED_PREFIX_CHANGED_DURING_COMPLETION')
    for key in ('original_install_source', 'original_install_input'):
        before = receipt[key]
        _, after = read_file(before['path'], expected=before, private=True)
        need(after == before, 'ORIGINAL_INSTALL_RECORD_CHANGED')
    inventory(ORIGINAL_TASK, {receipt['original_install_input']['path']:
              {'bytes': 406914, 'sha256': ORIGINAL_INPUT_SHA}}, (ORIGINAL_TASK,))
    for path, before in old_info.items():
        _, after = read_file(path, expected=before, private=path == LIVE[1])
        need(after == before, 'OLD_ENTRY_OR_MANIFEST_CHANGED_DURING_INSTALL')
    for path, (_, before) in cache.items():
        _, after = read_file(path, expected=before)
        need(after == before, 'REUSED_SOURCE_CHANGED_DURING_INSTALL')
    _, after_source = read_file(SOURCE, expected=receipt['source'], private=True)
    need(after_source == receipt['source'], 'COMPLETION_SOURCE_CHANGED')
    receipt.update(complete=True, release_file_count=46, activation_candidate_count=3,
                   preserved_release_file_count=9, created_release_file_count=37,
                   preserved_prefix_unchanged=True, live_entries_written=0,
                   old_sources_unchanged=True, release_namespace_complete=True)
    manifest = {'schema': 'hepta-colab-private-completion-files-v1',
                'release_files': receipt['preserved_release_files'] + receipt['created_release_files'],
                'preserved_release_files': receipt['preserved_release_files'],
                'created_release_files': receipt['created_release_files'],
                'activation_candidates': receipt['activation_candidates'],
                'original_failed_job': FAILED_JOB, 'files_not_activated': True}
    progress('publishing_completion_manifest')
    record = create_file(TASK + '/COMPLETION_MANIFEST.json', canonical(manifest), maximum=256 << 10)
    receipt['manifest'] = record


def main():
    os.umask(0o077)
    receipt = {'schema': 'hepta-colab-private-release-completion-receipt-v1', 'complete': False,
               'task_root': TASK, 'original_failed_job': FAILED_JOB, 'original_job_reclassified': False,
               'out_created': False, 'preserved_release_files': [],
               'created_release_files': [], 'activation_candidates': [],
               'cloud_allocations': 0, 'entry_imports': 0, 'subprocesses': 0,
               'live_entries_written': 0, 'dependencies_installed': 0, 'partial_prefix_retained': True}
    code, task_namespace_verified = 1, False
    try:
        receipt['rlimits'] = limits()
        progress('completion_started', original_job=FAILED_JOB, self_alarm_seconds=420)
        need(len(sys.argv) == 3, 'ARGV')
        need(os.geteuid() != 0 and pwd.getpwuid(os.geteuid()).pw_dir == HOME_PATH, 'EFFECTIVE_HOME')
        need(sys.executable == PYTHON and os.path.abspath(__file__) == SOURCE, 'FIXED_EXECUTABLE_OR_SOURCE')
        _, receipt['interpreter'] = read_file(PYTHON, expected={'sha256': PYTHON_SHA},
                                                system=True, maximum=32 << 20)
        _, receipt['source'] = read_file(SOURCE, expected={'sha256': sys.argv[1]}, private=True)
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        need(len(raw) <= MAX_INPUT and sha(raw) == sys.argv[2], 'INPUT_BYTE_IDENTITY')
        receipt['input'] = {'bytes': len(raw), 'sha256': sha(raw)}
        config = parsed(raw)
        need(canonical(config) == raw, 'INPUT_CANONICAL_BYTES')
        install(config, receipt)
        code = 0
    except Exception as exc:
        receipt['error'] = {'type': type(exc).__name__,
                            'code': str(exc) if isinstance(exc, InstallError) else 'INSTALL_OR_IO_FAILURE'}
    finally:
        receipt['elapsed_wall_before_publication'] = time.monotonic() - START_WALL
        receipt['cpu_before_publication'] = time.process_time() - START_CPU
        if receipt['out_created']:
            try:
                progress('publishing_separate_completion_receipt', complete=receipt['complete'], exit_code=code)
                published = create_file(TASK + '/COMPLETION_RECEIPT.json', canonical(receipt), maximum=256 << 10)
                if code == 0:
                    records = [receipt['manifest'], published] + [r['staged'] for r in receipt['activation_candidates']]
                    expected = {r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in records}
                    expected[TASK + '/COMPLETION_INPUT.original.json'] = receipt['input']
                    progress('verifying_final_six_file_completion_namespace')
                    inventory(TASK, expected, (TASK, TASK + '/activation_candidates'))
                    task_namespace_verified = True
            except Exception:
                code = 1
                receipt['receipt_publication_failed'] = True
        print(json.dumps({'complete': receipt['complete'] and code == 0, 'exit_code': code,
                          'receipt': TASK + '/COMPLETION_RECEIPT.json' if receipt['out_created'] else None,
                          'live_entries_written': 0, 'completion_task_namespace_verified': task_namespace_verified,
                          'error': receipt.get('error')}, sort_keys=True), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
