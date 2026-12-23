"""Create-only new release and input stage. No provider, auth, package or model import."""
import hashlib
import json
import os
from pathlib import Path
import pwd
import resource
import signal
import stat
import sys
import time

HOME = Path('/home/qian-qi')
RELEASE = HOME / '.hepta-kaggle-adoption-releases/pocket72-kaggle-private-gpu-v1'
STAGE = HOME / 'wsp0b80-pocket72-kaggle-private-t4-sixff-v1'
RECEIPTS = HOME / 'wsp0b80-pocket72-kaggle-release-install-v1'
OLD = HOME / '.hepta-kaggle-adoption-releases/private-t4-process-v1'


def need(ok, code):
    if not ok: raise ValueError(code)


def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def jb(value): return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def ancestors(path):
    for parent in (path, *path.parents):
        value = parent.lstat()
        need(stat.S_ISDIR(value.st_mode) and value.st_uid in (0, os.geteuid())
             and not value.st_mode & 0o022, 'UNSAFE_DIRECTORY_ANCESTOR')


def read(path, cap, wanted=None):
    ancestors(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o022
             and before.st_size <= cap, 'UNSAFE_BOUNDED_FILE')
        parts = []; count = 0
        while True:
            part = os.read(fd, min(65536, cap + 1 - count))
            if not part: break
            count += len(part); need(count <= cap, 'READ_CAP'); parts.append(part)
        raw = b''.join(parts); after = os.fstat(fd)
        keys = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink',
                'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k) for k in keys),
             'FILE_CHANGED_DURING_READ')
        if wanted is not None: need(pin(raw) == wanted, 'COMPLETE_BYTE_PIN')
        return raw
    finally: os.close(fd)


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def new_file(path, raw):
    ancestors(path.parent)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view); need(count > 0, 'WRITE_PROGRESS'); view = view[count:]
        os.fsync(fd)
    finally: os.close(fd)
    fsync_dir(path.parent); need(read(path, len(raw)) == raw, 'INSTALL_FULL_READBACK')


def main():
    started = time.monotonic(); os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6)); resource.setrlimit(resource.RLIMIT_AS, (128 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20,) * 2); resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0)); signal.alarm(8)
    need(os.geteuid() == 1000 and Path(pwd.getpwuid(os.geteuid()).pw_dir) == HOME, 'FIXED_OPERATOR')
    need(len(sys.argv) == 2 and len(sys.argv[1]) == 64, 'EXPECTED_INSTALL_PLAN_SHA')
    bundle = Path(__file__).resolve().parent / 'install_bundle'
    raw = read(bundle / 'INSTALL_PLAN_FROZEN.json', 65536)
    need(pin(raw)['sha256'] == sys.argv[1], 'PLAN_PIN')
    plan = json.loads(raw)
    need(plan['schema'] == 'hepta-kaggle-sixff-create-only-install-v1'
         and plan['status'] == 'FROZEN_APPROVED_INSTALL_ONCE'
         and plan['new_directories'] == list(map(str, (RELEASE, STAGE, STAGE / 'inputs')))
         and plan['receipt_directory'] == str(RECEIPTS), 'FIXED_INSTALL_SCOPE')
    old_pins = plan['old_read_only_files']; need(len(old_pins) == 13, 'OLD_MAP_AND_TWELVE_SOURCES')
    for row in old_pins:
        path = Path(row['path']); need(path.parent == OLD, 'OLD_RELEASE_ONLY')
        read(path, 256 << 10, {k: row[k] for k in ('bytes', 'sha256')})
    rows = plan['entries']; need(len(rows) == 18, 'EXACT_EIGHTEEN_NEW_FILES')
    prepared = []; seen = set(); total = 0
    for row in rows:
        dest = Path(row['path'])
        need(dest.parent in (RELEASE, STAGE, STAGE / 'inputs') and dest not in seen
             and 0 < row['bytes'] <= 512 << 10, 'FIXED_NEW_DESTINATION')
        body = read(bundle / 'objects' / row['sha256'], 512 << 10, {k: row[k] for k in ('bytes', 'sha256')})
        need(not dest.exists() and not dest.is_symlink(), 'EXISTING_DESTINATION_NOT_RETRIED')
        prepared.append((dest, body)); seen.add(dest); total += len(body)
    need(total <= 2 << 20, 'INSTALL_TOTAL_CAP')
    spec_raw = next(body for dest, body in prepared if dest == RELEASE / 'RELEASE_SPEC.json')
    need(json.loads(spec_raw)['science_status'] == 'FROZEN_APPROVED_ONCE', 'NO_DRAFT_RELEASE_INSTALL')
    for directory in (RELEASE, STAGE, RECEIPTS):
        need(not directory.exists() and not directory.is_symlink(), 'PARTIAL_INSTALL_NOT_RESUMED')
        ancestors(directory.parent)
    RECEIPTS.mkdir(mode=0o700); fsync_dir(RECEIPTS.parent)
    completed = []; failure = None
    new_file(RECEIPTS / 'START.json', jb({'plan': pin(raw), 'new_files': 18, 'provider_calls': 0}))
    try:
        for directory in (RELEASE, STAGE, STAGE / 'inputs'):
            directory.mkdir(mode=0o700); fsync_dir(directory.parent)
        for dest, body in prepared:
            new_file(dest, body); completed.append({'path': str(dest), **pin(body)})
        for row in old_pins:
            read(Path(row['path']), 256 << 10, {k: row[k] for k in ('bytes', 'sha256')})
    except BaseException as exc:
        failure = {'class': type(exc).__name__, 'code': str(exc)[:256]}
    result = {'schema': 'hepta-kaggle-sixff-create-only-install-result-v1', 'plan': pin(raw),
        'passed': failure is None and len(completed) == 18, 'failure': failure, 'completed': completed,
        'old_maps_wrappers_written': False, 'provider_auth_GPU_model_calls': 0,
        'CPU_before_receipt': time.process_time(), 'wall_before_receipt': time.monotonic() - started,
        'partial_install_automatically_resumed_or_removed': False}
    new_file(RECEIPTS / 'RESULT.json', jb(result))
    print(jb({'result': pin(read(RECEIPTS / 'RESULT.json', 65536)), 'passed': result['passed'],
              'CPU_after_fsync': time.process_time(), 'wall_after_fsync': time.monotonic() - started}).decode(), end='', flush=True)
    need(time.process_time() < 5 and time.monotonic() - started < 8, 'POSTFLUSH_BUDGET')
    return 0 if result['passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
