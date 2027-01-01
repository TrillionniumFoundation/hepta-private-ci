"""Bounded custody helpers; importing this module performs no I/O."""
import hashlib
import json
import os
from pathlib import Path
import stat


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    def bad(_value):
        raise ValueError('NONFINITE_JSON')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read_bound(path, pin, maximum=1024**2):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         'PINNED_PATH_NOT_CANONICAL')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_uid == os.geteuid() and not before.st_mode & 0o022,
             'PINNED_FILE_OWNER_MODE')
        need(0 <= before.st_size <= maximum, 'PINNED_FILE_SIZE_CAP')
        raw = bytearray()
        while len(raw) < before.st_size:
            part = os.read(fd, min(65536, before.st_size-len(raw)))
            need(bool(part), 'PINNED_FILE_SHORT_READ')
            raw.extend(part)
        need(not os.read(fd, 1), 'PINNED_FILE_GREW')
        need(stamp(os.fstat(fd)) == stamp(before) == stamp(path.lstat()),
             'PINNED_FILE_CHANGED_DURING_READ')
        raw = bytes(raw)
        need(sha(raw) == pin['sha256'] and
             ('bytes' not in pin or len(raw) == pin['bytes']), 'PINNED_FILE_BYTES')
        return raw
    finally:
        os.close(fd)


def read_installed_metadata(path, pin):
    """Exactly five observed installed METADATA files, never model/source inputs."""
    site = '/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/lib/python3.14/site-packages/'
    suffixes = ('numpy-2.4.1.dist-info/METADATA', 'safetensors-0.8.0.dist-info/METADATA',
                'tokenizers-0.23.1.dist-info/METADATA',
                'torch-2.13.0+rocm7.14.0.dist-info/METADATA',
                'transformers-5.20.2.dist-info/METADATA')
    path = Path(path)
    need(str(path) == pin['path'] and str(path) in {site+s for s in suffixes} and
         path.resolve(strict=True) == path, 'FIXED_INSTALLED_METADATA_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stamp(before) == pin['observed_identity'] and stat.S_ISREG(before.st_mode) and
             before.st_uid == before.st_gid == os.geteuid() == 1000 and before.st_nlink == 1 and
             stat.S_IMODE(before.st_mode) == 0o664, 'EXACT_OBSERVED_INSTALLED_METADATA_IDENTITY')
        need(before.st_size == pin['bytes'] <= 65536, 'INSTALLED_METADATA_SIZE')
        raw = bytearray()
        while len(raw) < before.st_size:
            part = os.read(fd, min(65536, before.st_size-len(raw)))
            need(bool(part), 'INSTALLED_METADATA_SHORT_READ')
            raw.extend(part)
        need(not os.read(fd, 1), 'INSTALLED_METADATA_GREW')
        need(stamp(os.fstat(fd)) == stamp(before) == stamp(path.lstat()),
             'INSTALLED_METADATA_CHANGED_DURING_READ')
        raw = bytes(raw)
        need(sha(raw) == pin['sha256'], 'INSTALLED_METADATA_FROZEN_SHA')
        return raw
    finally:
        os.close(fd)


class Writer:
    """Precharge our scientific files; GPU cache is a separate, stated cap."""
    def __init__(self, root, maximum=4*1024**2, reserve=65536):
        self.root, self.maximum, self.reserve = Path(root), maximum, reserve
        info = self.root.lstat()
        need(self.root.resolve(strict=True) == self.root and stat.S_ISDIR(info.st_mode)
             and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
             'PRIVATE_OUTPUT_ROOT')
        self.used = 0
        for path in self.root.iterdir():
            info = path.lstat()
            if path.name == 'gpu-tmp':
                need(stat.S_ISDIR(info.st_mode), 'GPU_CACHE_ROOT_TYPE')
                continue
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                 'OUTPUT_UNEXPECTED_ENTRY')
            self.used += info.st_size
        need(self.used <= maximum-reserve, 'OUTPUT_EXISTING_CAP')

    def blob(self, name, raw, emergency=False):
        need(Path(name).name == name and name not in ('', '.', '..'), 'OUTPUT_BASENAME')
        need(isinstance(raw, bytes), 'OUTPUT_RAW_BYTES')
        cap = self.maximum if emergency else self.maximum-self.reserve
        need(self.used + len(raw) <= cap, 'SCIENTIFIC_OUTPUT_PRECHARGE_CAP')
        self.used += len(raw)
        fd = os.open(self.root/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                     os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view)
                need(n > 0, 'OUTPUT_SHORT_WRITE')
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return {'path': name, 'bytes': len(raw), 'sha256': sha(raw)}

    def json(self, name, value, emergency=False):
        return self.blob(name, encoded(value), emergency)


def scratch_snapshot(root, maximum):
    """Bounded terminal acceptance, NOT a pre-reserved aggregate disk quota."""
    root = Path(root)
    need(root.resolve(strict=True) == root, 'CACHE_ROOT_NOT_CANONICAL')
    stack, directories, files, total = [(root, 0)], 0, 0, 0
    discovered = 1
    while stack:
        path, depth = stack.pop()
        directories += 1
        need(directories <= 128 and depth <= 8, 'CACHE_DIRECTORY_CAP')
        with os.scandir(path) as entries:
            for item in entries:
                info = item.stat(follow_symlinks=False)
                need(not item.is_symlink(), 'CACHE_SYMLINK_NOT_ALLOWED')
                if stat.S_ISDIR(info.st_mode):
                    need(discovered + 1 <= 128 and depth + 1 <= 8,
                         'CACHE_ENQUEUE_DIRECTORY_OR_DEPTH_CAP')
                    discovered += 1
                    stack.append((Path(item.path), depth+1))
                else:
                    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                         'CACHE_SPECIAL_FILE_NOT_ALLOWED')
                    files += 1
                    total += info.st_size
                    need(files <= 512 and total <= maximum, 'CACHE_TERMINAL_ACCEPTANCE_CAP')
    return {'directories': directories, 'files': files, 'bytes': total,
            'aggregate_cap_semantics': 'TERMINAL_ACCEPTANCE_NOT_PRE_RESERVED_QUOTA'}
