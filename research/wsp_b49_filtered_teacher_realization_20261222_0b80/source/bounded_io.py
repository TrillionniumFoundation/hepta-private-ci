"""Closed pinned I/O; no target import or execution at module load."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import math
import os
import re
import stat
import zlib


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def json_bytes(value):
    def exact(x):
        need(type(x) is Fraction, 'only exact Fraction extra JSON type')
        return str(x)
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(',', ':'), allow_nan=False, default=exact)+'\n').encode()


def unique(raw, cap=16<<20):
    need(type(raw) is bytes and len(raw) <= cap, 'bounded JSON extent')
    def pairs(rows):
        result = {}
        for k, v in rows:
            need(k not in result, 'unique JSON keys')
            result[k] = v
        return result
    def integer(text):
        need(len(text.lstrip('-')) <= 4933, 'JSON integer pre-allocation digits')
        return int(text)
    def floating(text):
        value = float(text)
        need(math.isfinite(value), 'finite JSON number')
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_int=integer,
        parse_float=floating, parse_constant=lambda _: need(False, 'nonfinite JSON constant'))


class ClosedScope:
    def __init__(self, reads, *, dlopen=()):
        self.reads, self.writes = set(reads), set()
        self.dlopen = set(dlopen)
        self.opens = []
        self.directory_sync = set()

    def audit(self, event, args):
        need(not (event.startswith(('socket.', 'subprocess.')) or event in
            ('os.system', 'os.fork', 'os.forkpty', 'os.posix_spawn', 'os.exec')),
            'scientific child cannot create external process or network')
        if event == 'ctypes.dlopen':
            need(args[0] is None or args[0] in self.dlopen, 'fixed original numerical shared libraries')
        if event != 'open':
            return
        path, mode, flags = args
        need(type(path) in (str, bytes), 'no untracked descriptor reopen')
        path = os.fsdecode(path)
        need(os.path.isabs(path), 'absolute closed open')
        write = bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        need(path in (self.writes if write else self.reads) or
            (not write and path in self.directory_sync and flags & os.O_DIRECTORY), 'closed phase open whitelist')
        need(len(self.opens) < 12000, 'bounded all-open audit')
        self.opens.append(dict(path=path, write=write, flags=flags))


class Reader:
    def __init__(self, scope, budget, *, file_cap, bytes_cap, reads_cap=4096):
        self.scope, self.budget = scope, budget
        self.file_cap, self.bytes_cap, self.reads_cap = file_cap, bytes_cap, reads_cap
        self.bytes_read = self.expanded_bytes = 0
        self.log = []

    def read(self, ref):
        size, expected = ref['bytes'], ref['sha256']
        need(type(size) is int and 0 <= size <= self.file_cap and
            type(expected) is str and re.fullmatch('[0-9a-f]{64}', expected), 'complete file identity')
        path = Path(ref['path'])
        need(path.is_absolute() and '..' not in path.parts and str(path) in self.scope.reads, 'explicit admitted path')
        need(len(self.log) < self.reads_cap and self.bytes_read+size <= self.bytes_cap, 'pre-read aggregate budget')
        for ancestor in (path, *path.parents):
            need(not ancestor.is_symlink(), 'no input path symlink')
        self.bytes_read += size
        fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size, 'regular exact file extent')
            chunks, left = [], size
            while left:
                self.budget(); part = os.read(fd, min(left, 65536))
                need(bool(part), 'complete original descriptor bytes')
                chunks.append(part); left -= len(part)
            after = os.fstat(fd)
            need(all(getattr(before,k)==getattr(after,k) for k in
                ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')), 'stable complete descriptor')
        finally:
            os.close(fd)
        raw = b''.join(chunks)
        need(pin(raw) == dict(bytes=size, sha256=expected), 'complete original SHA')
        self.log.append(dict(path=str(path), bytes=size, sha256=expected))
        return raw

    def expand(self, raw, expected=None):
        remaining = min(16 << 20, (256 << 20)-self.expanded_bytes)
        need(remaining >= 0, 'no decompression after cumulative rejection')
        decoder = zlib.decompressobj(16+zlib.MAX_WBITS)
        value = decoder.decompress(raw, remaining+1)
        # Charge produced bytes even on rejection; one byte detects a truncated excess.
        self.expanded_bytes += len(value)
        need(len(value) <= remaining and decoder.eof and not decoder.unused_data and
            not decoder.unconsumed_tail, 'one complete bounded gzip member')
        need(self.expanded_bytes <= 256<<20, 'cumulative expanded input cap')
        if expected is not None:
            need(len(value) == expected, 'exact expanded word extent')
        return value


class Writer:
    def __init__(self, root, scope, budget, *, total_cap, reserve=2<<20, file_cap=8<<20):
        self.root, self.scope, self.budget = Path(root), scope, budget
        need(self.root.is_dir() and not self.root.is_symlink(), 'precreated own output directory')
        self.total_cap, self.reserve, self.used = total_cap, reserve, 0
        self.file_cap = file_cap
        self.names, self.files = set(), []

    def stream(self, name, *, terminal=False):
        need(type(name) is str and re.fullmatch('[A-Za-z0-9_.-]{1,128}', name) and
            name not in self.names and len(self.names) < 1024, 'unique fixed output basename')
        self.names.add(name)
        return OutputStream(self, name, terminal)

    def save(self, name, raw, *, terminal=False):
        item = self.stream(name, terminal=terminal)
        try:
            item.write(raw)
        finally:
            item.close()
        return item.ref

    def json(self, name, value, *, terminal=False):
        return self.save(name, json_bytes(value), terminal=terminal)

    def sync_directory(self):
        self.scope.directory_sync.add(str(self.root))
        fd=os.open(self.root, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class OutputStream:
    def __init__(self, writer, name, terminal):
        self.writer, self.name, self.terminal = writer, name, terminal
        self.path = writer.root/name
        writer.scope.writes.add(str(self.path))
        self.fd = os.open(self.path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
        self.size, self.sha, self.ref = 0, hashlib.sha256(), None

    def write(self, raw):
        need(self.fd is not None and type(raw) is bytes, 'open byte stream')
        w = self.writer
        cap = w.total_cap if self.terminal else w.total_cap-w.reserve
        need(self.size+len(raw) <= w.file_cap and w.used+len(raw) <= cap, 'pre-write whole phase/file budget')
        w.used += len(raw); self.size += len(raw)
        view = memoryview(raw)
        while view:
            w.budget(); count = os.write(self.fd, view[:65536])
            need(count > 0, 'complete byte write')
            view = view[count:]
        self.sha.update(raw)

    def close(self):
        if self.fd is None:
            return
        try:
            os.fsync(self.fd)
            info = os.fstat(self.fd)
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == self.size,
                'complete regular output extent')
        finally:
            os.close(self.fd); self.fd = None
        self.ref = dict(path=str(self.path), bytes=self.size, sha256=self.sha.hexdigest())
        self.writer.scope.reads.add(str(self.path))
        self.writer.files.append(dict(name=self.name, **self.ref))
