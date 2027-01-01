"""Fixed new release; verifies old read-only closure without editing its map."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import pwd
import stat
import sys

HOME = Path('/home/qian-qi')
OLD = HOME / '.hepta-kaggle-adoption-releases/private-t4-process-v1'
NEW = HOME / '.hepta-kaggle-adoption-releases/pocket72-kaggle-private-gpu-v1'
ENV = HOME / '.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv'
OLD_MAP_SHA = '73ca5ecb3f5b640e0cc29762f4bfb901a3c0dd514e8c3be138f4550c670fd558'
NEW_MAP_SHA = __NEW_MAP_SHA__
EXPECTED_OLD_NAMES = __OLD_NAMES__
EXPECTED_NEW_NAMES = __NEW_NAMES__


def need(ok, code):
    if not ok: raise ValueError(code)


def checked(path, cap=4 << 20):
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        before = os.fstat(fd)
        need(before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o022, 'ANCESTOR_UNSAFE')
        for part in path.parts[1:-1]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd); fd = following; before = os.fstat(fd)
            need(before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o022, 'ANCESTOR_UNSAFE')
        child = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        try:
            before = os.fstat(child)
            need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
                 and before.st_nlink == 1 and not before.st_mode & 0o022
                 and 0 <= before.st_size <= cap, 'RELEASE_FILE_UNSAFE')
            chunks = []; count = 0
            while True:
                block = os.read(child, min(65536, cap + 1 - count))
                if not block: break
                chunks.append(block); count += len(block); need(count <= cap, 'RELEASE_READ_CAP')
            after = os.fstat(child); body = b''.join(chunks)
            fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink',
                      'st_size', 'st_mtime_ns', 'st_ctime_ns')
            need(all(getattr(before, k) == getattr(after, k) for k in fields)
                 and len(body) == before.st_size, 'RELEASE_FILE_CHANGED')
            return body
        finally: os.close(child)
    finally: os.close(fd)


def unique(rows):
    value = {}
    for key, item in rows:
        need(key not in value, 'DUPLICATE_JSON_KEY'); value[key] = item
    return value


def verify(root, wanted, names):
    raw = checked(root / 'runtime-files.json', 65536)
    need(hashlib.sha256(raw).hexdigest() == wanted, 'FIXED_RUNTIME_MAP')
    value = json.loads(raw, object_pairs_hook=unique)
    need(value['schema'] == 'hepta-kaggle-adoption-runtime-files-v1'
         and set(value['files']) == set(names), 'RUNTIME_MAP_AXIS')
    for name, digest in value['files'].items():
        need(Path(name).name == name and hashlib.sha256(checked(root / name)).hexdigest() == digest,
             'RUNTIME_SOURCE_PIN')


def main():
    os.umask(0o077)
    need(sys.flags.isolated and sys.dont_write_bytecode and Path(sys.prefix) == ENV,
         'FIXED_ISOLATED_INTERPRETER')
    need(Path(__file__).absolute() == NEW / 'bootstrap_fixed.py'
         and Path(pwd.getpwuid(os.geteuid()).pw_dir) == HOME, 'FIXED_HOST_AND_RELEASE')
    need(len(sys.argv) >= 2 and sys.argv[1] == 'compute', 'FIXED_ENTRY_MODE')
    verify(OLD, OLD_MAP_SHA, EXPECTED_OLD_NAMES)
    verify(NEW, NEW_MAP_SHA, EXPECTED_NEW_NAMES)
    # -I has omitted the script directory and PYTHONPATH. These two verified,
    # fixed roots are the only application-code import additions.
    sys.path[:0] = [str(NEW), str(OLD)]
    return importlib.import_module('host_entry').main(sys.argv[2:])


if __name__ == '__main__':
    try: raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'ok': False, 'error': {'code': 'KAGGLE_FIXED_BOOTSTRAP_REJECTED',
                          'class': type(exc).__name__, 'reason': str(exc)[:512]}})); raise SystemExit(2)
