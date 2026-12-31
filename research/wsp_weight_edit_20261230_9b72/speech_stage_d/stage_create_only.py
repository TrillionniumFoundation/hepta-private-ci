"""Bounded transport fallback for this task only; never execute science."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/9b72-speech-stage-d-20261230-v1')


def checked_path(value):
    path = Path(value)
    if path.resolve() != path or ROOT not in path.parents or not path.parent.is_dir():
        raise ValueError('fixed own task path only')
    return path


def identity(path, row):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size != row['bytes']:
            raise ValueError('exact regular single-link own file required')
        pieces = []
        while part := os.read(fd, 65536):
            pieces.append(part)
        raw = b''.join(pieces)
    finally:
        os.close(fd)
    if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('staged content identity mismatch')
    return raw


def main():
    raw = sys.stdin.buffer.read(1048577)
    if len(raw) > 1048576:
        raise ValueError('bounded stdin')
    plan = json.loads(raw)
    if len(plan['files']) != 20 or sum(r['bytes'] for r in plan['files']) != 1374605:
        raise ValueError('fixed twenty-file source/test staging plan')
    records = []
    for row in plan['files']:
        path = checked_path(row['remote_path'])
        if path.exists():
            identity(path, row)
            action = 'verified_existing_without_writing'
        else:
            if row.get('copy_from'):
                content = identity(checked_path(row['copy_from']), row)
            else:
                content = base64.b64decode(row['data_base64'], validate=True)
            if len(content) != row['bytes'] or hashlib.sha256(content).hexdigest() != row['sha256']:
                raise ValueError('transport SHA or byte mismatch')
            temp = path.with_name('.' + path.name + '.stage-new')
            fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            try:
                remaining = memoryview(content)
                while remaining:
                    written = os.write(fd, remaining)
                    if not written:
                        raise OSError('short write')
                    remaining = remaining[written:]
                os.fsync(fd)
            finally:
                os.close(fd)
            try:
                os.link(temp, path, follow_symlinks=False)
            finally:
                temp.unlink()
            identity(path, row)
            action = 'create_only_verified'
        records.append({'file': str(path.relative_to(ROOT)), 'bytes': row['bytes'], 'sha256': row['sha256'], 'action': action})
    print(json.dumps({'schema': 'hepta.stage-d.create-only-staging-receipt.v1', 'complete': True,
        'files': records, 'scientific_execution': False, 'original_checkpoint_writes': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
