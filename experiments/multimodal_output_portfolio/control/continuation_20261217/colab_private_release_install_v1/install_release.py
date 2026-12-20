#!/usr/bin/env python3
"""Create an immutable, reviewed release. Never activate an entry or run it."""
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
TASK = HOME_PATH + '/HeptaRuntimeTasks/ndu-colab-private-release-install-v1'
SOURCE = TASK + '.py'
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


def inventory(root):
    found = {}
    def walk(path):
        with parent(path + '/sentinel') as (directory, _):
            for name in sorted(os.listdir(directory)):
                info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                child = path + '/' + name
                if stat.S_ISDIR(info.st_mode):
                    need(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
                         'NEW_DIRECTORY_MODE')
                    walk(child)
                else:
                    body, record = read_file(child, private=True)
                    found[child] = {'bytes': len(body), 'sha256': record['sha256']}
    walk(root)
    return found


def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(b, hard)
    resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
    return list(resource.getrlimit(kind))


def limits():
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(50)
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
    need(config['schema'] == 'hepta-colab-private-release-install-v1'
         and tuple(config['release_roots']) == ROOTS and config['out_root'] == TASK,
         'FIXED_INSTALL_IDENTITY')
    need(config['frozen_package_git_blob'] == '74a4871feadf3584ee14bcf3b920feefa710d03b',
         'FROZEN_PACKAGE')
    rows = config['copies']
    need(len(rows) == 49 and len({x['destination'] for x in rows}) == 49, 'COPY_COUNT')
    release_rows = [r for r in rows if any(r['destination'].startswith(root + '/') for root in ROOTS)]
    need(len(release_rows) == 46 and {r['destination'] for r in rows if r not in release_rows} == set(LIVE),
         'RELEASE_SWITCH_SPLIT')
    need(tuple(config['activation_order']) == LIVE, 'ACTIVATION_ORDER')
    old_bodies, old_info, cache, bodies = {}, {}, {}, {}
    for row in config['preimages']:
        body, info = read_file(row['path'], expected=row, private=row['private'])
        if row['path'] in (LIVE[0], LIVE[2]):
            need(info['stat']['mode'] & stat.S_IXUSR, 'ORIGINAL_ENTRY_NOT_EXECUTABLE')
        old_bodies[row['path']], old_info[row['path']] = body, info
    need(set(LIVE) <= old_bodies.keys(), 'MISSING_LIVE_PREIMAGE')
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
    closure_check(config, bodies, old_bodies)
    receipt['all_preimages_verified_before_create'] = True
    receipt['preimages'] = list(old_info.values())
    receipt['reused_sources'] = [v[1] for _, v in sorted(cache.items())]
    receipt['fixed_payload_bytes'] = sum(map(len, bodies.values()))
    for path in (*ROOTS, TASK):
        absent(path)
    make_dir(TASK)
    receipt['out_created'] = True
    create_file(TASK + '/INSTALL_INPUT.original.json', canonical(config), maximum=MAX_INPUT)
    for root in ROOTS:
        make_dir(root)
    make_dir(ROOTS[2] + '/trusted')
    for row in release_rows:
        info = create_file(row['destination'], bodies[row['destination']])
        receipt['created_release_files'].append(info)
    make_dir(TASK + '/activation_candidates')
    for index, path in enumerate(LIVE, 1):
        staged = TASK + '/activation_candidates/' + str(index) + '-' + PurePosixPath(path).name
        info = create_file(staged, bodies[path])
        receipt['activation_candidates'].append({'live_path': path, 'staged': info})
    for root in ROOTS:
        expected = {path: {'bytes': len(body), 'sha256': sha(body)} for path, body in bodies.items()
                    if path.startswith(root + '/')}
        need(inventory(root) == expected, 'NEW_RELEASE_NAMESPACE')
    for path, before in old_info.items():
        _, after = read_file(path, expected=before, private=path == LIVE[1])
        need(after == before, 'OLD_ENTRY_OR_MANIFEST_CHANGED_DURING_INSTALL')
    for path, (_, before) in cache.items():
        _, after = read_file(path, expected=before)
        need(after == before, 'REUSED_SOURCE_CHANGED_DURING_INSTALL')
    receipt.update(complete=True, release_file_count=46, activation_candidate_count=3,
                   live_entries_written=0, old_sources_unchanged=True, release_namespace_complete=True)
    manifest = {'schema': 'hepta-colab-private-install-files-v1',
                'release_files': receipt['created_release_files'],
                'activation_candidates': receipt['activation_candidates'],
                'files_not_activated': True}
    record = create_file(TASK + '/INSTALL_MANIFEST.json', canonical(manifest), maximum=256 << 10)
    receipt['manifest'] = record


def main():
    os.umask(0o077)
    receipt = {'schema': 'hepta-colab-private-release-install-receipt-v1', 'complete': False,
               'out_created': False, 'created_release_files': [], 'activation_candidates': [],
               'cloud_allocations': 0, 'entry_imports': 0, 'subprocesses': 0,
               'live_entries_written': 0, 'dependencies_installed': 0, 'partial_prefix_retained': True}
    code = 1
    try:
        receipt['rlimits'] = limits()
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
                create_file(TASK + '/INSTALL_RECEIPT.json', canonical(receipt), maximum=256 << 10)
            except Exception:
                code = 1
                receipt['receipt_publication_failed'] = True
        print(json.dumps({'complete': receipt['complete'] and code == 0, 'exit_code': code,
                          'receipt': TASK + '/INSTALL_RECEIPT.json' if receipt['out_created'] else None,
                          'live_entries_written': 0, 'error': receipt.get('error')}, sort_keys=True), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
