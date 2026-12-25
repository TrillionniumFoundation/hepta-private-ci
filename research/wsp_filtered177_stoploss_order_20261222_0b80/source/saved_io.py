"""Pinned create-only I/O and declared aggregate accounting for this fixed event."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def js(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode()


def unique(raw, forbid_floats=True):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def bad_float(_):
        raise ValueError('floating JSON fields not part of exact saved PMF contract')
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_float=bad_float if forbid_floats else float, parse_constant=bad_float)


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def stat_identity(st):
    return tuple(getattr(st, k) for k in ('st_dev', 'st_ino', 'st_mode', 'st_uid',
        'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


class Reader:
    def __init__(self, byte_cap, file_cap, budget):
        self.byte_cap, self.file_cap, self.budget = byte_cap, file_cap, budget
        self.bytes = 0
        self.log = []

    def read(self, ref):
        self.budget()
        need(type(ref) is dict and type(ref['bytes']) is int and
             0 <= ref['bytes'] <= self.file_cap, 'pinned file extent')
        need(self.bytes + ref['bytes'] <= self.byte_cap, 'aggregate input precharge')
        self.bytes += ref['bytes']
        row = dict(path=ref['path'], bytes=ref['bytes'], sha256=ref['sha256'],
                   complete=False, returned_bytes=0)
        self.log.append(row)
        fd = os.open(ref['path'], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                 before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o022 and
                 before.st_size == ref['bytes'], 'stable owned regular input')
            raw = stream.read(ref['bytes'])
            row['returned_bytes'] = len(raw)
            after = os.fstat(stream.fileno())
        need(stat_identity(before) == stat_identity(after) and len(raw) == ref['bytes']
             and digest(raw) == ref['sha256'], 'complete exact pinned input')
        row['complete'] = True
        self.budget()
        return raw


class Writer:
    def __init__(self, root, cap=32 << 20, file_cap=8 << 20, terminal_reserve=1 << 20):
        self.root = Path(root)
        self.cap, self.file_cap, self.reserve = cap, file_cap, terminal_reserve
        self.bytes = 0
        self.raw_certificate_bytes = 0
        self.records = []
        self.root.mkdir(mode=0o700, exist_ok=False)
        fsync_directory(self.root.parent)

    def write(self, name, raw, terminal=False):
        need(Path(name).name == name and len(name) <= 96 and
             len(raw) <= self.file_cap, 'single output extent')
        need(self.bytes + len(raw) <= self.cap - (0 if terminal else self.reserve),
             'aggregate output precharge')
        need(all(r['name'] != name for r in self.records), 'no repeated output path')
        self.bytes += len(raw)
        row = dict(name=name, bytes=len(raw), sha256=digest(raw), complete=False)
        self.records.append(row)
        fd = os.open(self.root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as out:
            need(out.write(raw) == len(raw), 'complete output write')
            out.flush()
            os.fsync(out.fileno())
        row['complete'] = True
        fsync_directory(self.root)
        return {k: row[k] for k in ('name', 'bytes', 'sha256')}

    def json(self, name, value, terminal=False):
        return self.write(name, js(value), terminal)

    def certificate(self, name, value):
        raw = js(value)
        need(len(raw) <= 8 << 20 and self.raw_certificate_bytes + len(raw) <= 128 << 20,
             'raw certificate serialization cap')
        self.raw_certificate_bytes += len(raw)
        return self.write(name, gzip.compress(raw, compresslevel=6, mtime=0))
