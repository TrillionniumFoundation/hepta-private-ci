"""Bounded create-only recovery of one pinned, partially installed source closure."""
from pathlib import Path, PurePosixPath
import argparse
import ast
import base64
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import traceback
import warnings

SCIENCE_ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-v1')
TARGET = SCIENCE_ROOT / 'source_package'
PARENT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-projection-ndu-only-29c21622-v1r1/source_package')
CONTROL = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-install-recovery-29c21622-v1')
PREFIX = 'dependencies/accepted_parent/'
MANIFEST = {'bytes': 188011, 'sha256': 'b60f618621feca5e2917fe5b393478d5a3de390426948ea01a06db9d19bb2553'}
PARENT_MANIFEST = {'bytes': 159756, 'sha256': 'd7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e'}
FAILURE = {'bytes': 410774, 'sha256': '79bd253a399d76a3e08ae556a7084d89b9bcf6107c6e3f2efa3ce0db168cd063'}
FAILURE_JOB = '1a2bf1f3ba3-49c7-e45e'
REPAIR_NAMES = ('source/tl_report_shape.py', 'templates/BINDING.template.json',
                'templates/NORMAL_REQUEST.template.json', 'templates/ROOT_REVIEW.template.json')
PACKET_CAP, FILE_CAP, WHOLE_CAP, MEMBER_CAP = 1 << 20, 16 << 20, 32 << 20, 4096
WORK, CLOSE, TOTAL = 300, 60, 360


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def unique(items):
        out = {}
        for key, value in items:
            if key in out: raise ValueError('Duplicate metadata key')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def relative(name):
    if type(name) is not str or not name or '\\' in name:
        raise ValueError('Canonical relative source name')
    path = PurePosixPath(name)
    if path.is_absolute() or str(path) != name or any(p in ('.', '..', '') for p in path.parts):
        raise ValueError('Canonical relative source name')
    return name


def token(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_uid, value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns]


def read(path, maximum=FILE_CAP):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('No path-component or leaf symlink')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= maximum:
            raise ValueError('Bounded regular single-link file')
        chunks = []; size = 0
        while True:
            part = os.read(fd, min(1 << 20, maximum + 1 - size))
            if not part: break
            chunks.append(part); size += len(part)
            if size > maximum: raise ValueError('Complete read byte cap')
        after = os.fstat(fd)
    finally:
        os.close(fd)
    if size != before.st_size or token(before) != token(after) or token(after) != token(path.lstat()):
        raise ValueError('Complete file or metadata changed during read')
    return b''.join(chunks), token(before)


def sync_directory(path):
    if path.resolve(strict=True) != path: raise ValueError('No directory alias')
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)


def make_directories(path, boundary, dirty):
    if path == boundary:
        if path.resolve(strict=True) != path or not stat.S_ISDIR(path.lstat().st_mode):
            raise ValueError('Exact existing directory boundary')
        return
    if boundary not in path.parents: raise ValueError('Creation outside explicit boundary')
    if path.exists() or path.is_symlink():
        if path.resolve(strict=True) != path or not stat.S_ISDIR(path.lstat().st_mode):
            raise ValueError('No aliased output directory')
        return
    make_directories(path.parent, boundary, dirty)
    path.mkdir(mode=0o700); dirty.update((path, path.parent))


def create_file(path, raw, boundary, dirty):
    if type(raw) is not bytes or len(raw) > FILE_CAP: raise ValueError('Bounded complete bytes')
    make_directories(path.parent, boundary, dirty)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o444)
    try:
        data = memoryview(raw)
        while data:
            count = os.write(fd, data)
            if count <= 0: raise OSError('Short create-only write')
            data = data[count:]
        os.fsync(fd)
    finally: os.close(fd)
    dirty.add(path.parent)
    saved, saved_stat = read(path)
    if saved != raw: raise ValueError('Created complete bytes differ')
    return {'pin': pin(saved), 'stat': saved_stat}


def flush_directories(dirty):
    for path in sorted(dirty, key=lambda p: (-len(p.parts), str(p))): sync_directory(path)
    dirty.clear()


def inventory(root, expected, *, complete, ast_rows=None):
    if root.resolve(strict=True) != root or not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError('Exact existing source directory')
    allowed_directories = set()
    for name in expected:
        relative(name)
        allowed_directories.update(str(p) for p in PurePosixPath(name).parents if str(p) != '.')
    actual = set(); pending = [root]; seen_count = 0
    while pending:
        directory = pending.pop()
        with os.scandir(directory) as stream:
            entries = sorted(stream, key=lambda x: x.name)
        for entry in entries:
            seen_count += 1
            if seen_count > MEMBER_CAP: raise ValueError('Bounded source namespace')
            path = Path(entry.path); name = path.relative_to(root).as_posix()
            mode = entry.stat(follow_symlinks=False).st_mode
            if stat.S_ISDIR(mode):
                if name not in allowed_directories: raise ValueError('Unexpected source directory')
                pending.append(path)
            elif stat.S_ISREG(mode):
                if name not in expected: raise ValueError('Unexpected source file')
                actual.add(name)
            else: raise ValueError('No symlink, device, socket or special source member')
    if complete and actual != set(expected): raise ValueError('All and only complete frozen source files')
    result = {}; size = 0
    for name in sorted(actual):
        raw, metadata = read(root / name); size += len(raw)
        if size > WHOLE_CAP or pin(raw) != expected[name]: raise ValueError('Exact full source byte closure')
        result[name] = {'pin': pin(raw), 'stat': metadata}
        if ast_rows is not None and name.endswith('.py'):
            with warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter('always')
                tree = ast.parse(raw, filename=name); compile(tree, name, 'exec')
            ast_rows.append({'path': name, 'warnings': [str(w.message) for w in seen]})
    return result


def durable_existing(path, expected_record, dirty):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if token(before) != expected_record['stat']: raise ValueError('Unrecorded existing file changed')
        os.fsync(fd)
        if token(os.fstat(fd)) != token(before): raise ValueError('Existing file changed during fsync')
    finally: os.close(fd)
    if token(path.lstat()) != expected_record['stat']: raise ValueError('Existing pathname changed')
    dirty.add(path.parent)


def main():
    started = time.monotonic(); close_at = None
    def hard(*unused): os._exit(124)
    def closing():
        nonlocal close_at
        if close_at is None: close_at = min(started + TOTAL, time.monotonic() + CLOSE)
        signal.signal(signal.SIGALRM, hard); signal.signal(signal.SIGXCPU, hard)
        left = close_at - time.monotonic()
        if left <= 0: hard()
        signal.setitimer(signal.ITIMER_REAL, left)
    def expired(*unused):
        closing()
        raise RuntimeError('Source recovery work deadline')
    signal.signal(signal.SIGALRM, expired); signal.signal(signal.SIGXCPU, hard)
    signal.setitimer(signal.ITIMER_REAL, WORK)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (240, 300)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser(); parser.add_argument('--packet-sha', required=True)
    args = parser.parse_args()
    error = None; created = False; dirty = set(); written = {}; existing_before = {}; full_after = {}
    parent_before = {}; parent_after = {}; ast_rows = []; unrecorded = []; missing = []
    failure_stat = None; failure_after = None; namespace_before = None
    try:
        raw_packet = sys.stdin.buffer.read(PACKET_CAP + 1)
        if len(raw_packet) > PACKET_CAP or pin(raw_packet)['sha256'] != args.packet_sha:
            raise ValueError('Complete pinned recovery packet')
        packet = parse(raw_packet)
        if (set(packet) != {'schema', 'source_manifest', 'parent_manifest', 'failed_install_result',
                           'manifest_base64', 'repair_base64'}
                or packet['schema'] != 'ndu.iterative-J.install-recovery-packet.v1'
                or packet['source_manifest'] != MANIFEST or packet['parent_manifest'] != PARENT_MANIFEST
                or packet['failed_install_result'] != FAILURE):
            raise ValueError('Exact recovery source and historical failure contract')
        mf_raw = base64.b64decode(packet['manifest_base64'], validate=True)
        if pin(mf_raw) != MANIFEST: raise ValueError('Original complete frozen manifest')
        mf = parse(mf_raw)
        if set(mf) != {'schema', 'files'} or mf['schema'] != 'ndu.iterative-shared-W.source-manifest.v1':
            raise ValueError('Original source manifest schema')
        full = dict(mf['files'], **{'SOURCE_MANIFEST.json': MANIFEST})
        if len(full) != 783 or tuple(sorted(full)[779:]) != REPAIR_NAMES:
            raise ValueError('Fixed 783-member closure and four-file suffix')
        if set(packet['repair_base64']) != set(REPAIR_NAMES): raise ValueError('Exactly four possible repairs')
        repair = {name: base64.b64decode(packet['repair_base64'][name], validate=True) for name in REPAIR_NAMES}
        if any(pin(body) != full[name] for name, body in repair.items()): raise ValueError('Exact repair bytes')
        if CONTROL.exists() or CONTROL.is_symlink(): raise FileExistsError('New control namespace only')
        make_directories(CONTROL, CONTROL.parent, dirty); created = True
        create_file(CONTROL / 'RECOVERY_PACKET.original.json', raw_packet, CONTROL, dirty)
        flush_directories(dirty)
        if SCIENCE_ROOT.resolve(strict=True) != SCIENCE_ROOT:
            raise ValueError('Original science root identity')
        namespace_before = sorted(p.name for p in SCIENCE_ROOT.iterdir())
        if namespace_before != ['INSTALL_RESULT.json', 'source_package']:
            raise ValueError('Original failed installation namespace only; no scientific output')
        failure_raw, failure_stat = read(SCIENCE_ROOT / 'INSTALL_RESULT.json')
        if pin(failure_raw) != FAILURE: raise ValueError('Original failure complete words')
        failure = parse(failure_raw)
        if (failure['passed'] is not False or failure['source_manifest'] != MANIFEST
                or failure['candidate_imports_or_calls'] != 0
                or failure['error']['type'] != 'RuntimeError'
                or failure['error']['message'] != 'Source installation work deadline'):
            raise ValueError('Pinned pre-science failure contract')
        recorded = failure['complete_files']
        if set(recorded) != set(sorted(full)[:779]) or len(failure['AST_only']) != 341:
            raise ValueError('Exact saved 779-file and 341-AST prefix')
        create_file(CONTROL / 'INSTALL_RESULT.failed.original.json', failure_raw, CONTROL, dirty)
        flush_directories(dirty)
        parent_raw, _ = read(PARENT / 'SOURCE_MANIFEST.json')
        if pin(parent_raw) != PARENT_MANIFEST: raise ValueError('Original accepted-parent manifest')
        parent = parse(parent_raw)
        required = dict(parent['files'], **{'SOURCE_MANIFEST.json': PARENT_MANIFEST})
        if len(required) != 733 or {k: v for k, v in full.items() if k.startswith(PREFIX)} != {
                PREFIX + k: v for k, v in required.items()}:
            raise ValueError('All 733 inherited parent members remain exact')
        parent_before = inventory(PARENT, required, complete=True)
        existing_before = inventory(TARGET, full, complete=False)
        if not set(recorded) <= set(existing_before): raise ValueError('A previously completed file is missing')
        for name, record in recorded.items():
            if existing_before[name] != record: raise ValueError('Completed original file bytes or metadata changed')
        missing = sorted(set(full) - set(existing_before))
        unrecorded = sorted(set(existing_before) - set(recorded))
        if not set(missing + unrecorded) <= set(REPAIR_NAMES) or len(missing) + len(unrecorded) != 4:
            raise ValueError('Only the four previously unacknowledged files may need recovery')
        # Existing exact bytes are never rewritten; only their uncertain durability is closed.
        for name in unrecorded: durable_existing(TARGET / name, existing_before[name], dirty)
        for name in missing: written[name] = create_file(TARGET / name, repair[name], TARGET, dirty)
        flush_directories(dirty)
        full_after = inventory(TARGET, full, complete=True, ast_rows=ast_rows)
        if len(ast_rows) != 342: raise ValueError('Complete 342-source AST closure')
        for name, record in existing_before.items():
            if full_after[name] != record: raise ValueError('Existing target file was modified')
        for name, record in written.items():
            if full_after[name] != record: raise ValueError('Created target file changed')
        parent_after = inventory(PARENT, required, complete=True)
        if parent_after != parent_before: raise ValueError('Complete parent words or metadata changed')
        failure_again, failure_after = read(SCIENCE_ROOT / 'INSTALL_RESULT.json')
        if failure_again != failure_raw or failure_after != failure_stat:
            raise ValueError('Original failure bytes or metadata changed')
        if sorted(p.name for p in SCIENCE_ROOT.iterdir()) != namespace_before:
            raise ValueError('Unexpected mutation of original science root')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    closing()
    result = {'schema': 'ndu.iterative-J.install-recovery-result.v1', 'passed': error is None,
        'error': error, 'source_manifest': MANIFEST, 'original_failed_install_result': FAILURE,
        'original_failed_job_id': FAILURE_JOB, 'target': str(TARGET), 'control_root': str(CONTROL),
        'missing_before': missing, 'unacknowledged_existing_preserved': unrecorded,
        'existing_before': existing_before, 'created_only': written, 'complete_files': full_after,
        'AST_only': ast_rows, 'parent_before': parent_before, 'parent_after': parent_after,
        'failed_result_stat_before': failure_stat, 'failed_result_stat_after': failure_after,
        'science_source_or_rules_changed': False, 'candidate_imports_or_calls': 0,
        'automatic_retry': False, 'original_failed_result_overwritten': False,
        'deadline_preserves_only_existing_durable_prefix': True}
    if created:
        try:
            create_file(CONTROL / 'INSTALL_RECOVERY_RESULT.json', encoded(result), CONTROL, dirty)
            flush_directories(dirty)
        except BaseException as exc:
            result['passed'] = False; result['preservation_error'] = repr(exc)
    print(json.dumps({'passed': result['passed'], 'error': error, 'files': len(full_after),
        'AST': len(ast_rows), 'new_files': len(written), 'existing_preserved': len(existing_before),
        'preservation_error': result.get('preservation_error'),
        'result': str(CONTROL / 'INSTALL_RECOVERY_RESULT.json') if created else None}, sort_keys=True), flush=True)
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__': main()
