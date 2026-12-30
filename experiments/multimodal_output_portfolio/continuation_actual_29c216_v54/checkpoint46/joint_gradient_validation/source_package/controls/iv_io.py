"""Bounded original byte I/O, only standard library; no project imports."""
import hashlib
import json
import os
from pathlib import Path
import stat


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def parse(raw):
    def pairs(items):
        result = {}
        for name, value in items:
            need(name not in result, 'Unique JSON keys'); result[name] = value
        return result
    def fail(_):
        raise ValueError('Finite JSON only')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=fail)


def token(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def real(path):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts and all(
         stat.S_ISDIR(os.lstat(p).st_mode) for p in path.parents), 'Real absolute parent directories')
    return path


def read(path, cap, check, expected=None):
    check(); path = real(path); before = os.lstat(path)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         0 <= before.st_size <= cap, 'Bounded regular original, no link')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        need(token(os.fstat(fd)) == token(before), 'Exact opened original')
        pieces, total = [], 0
        while True:
            check(); part = os.read(fd, min(65536, cap - total + 1))
            if not part:
                break
            total += len(part); need(total <= cap, 'Whole original cap'); pieces.append(part)
        need(total == before.st_size and token(os.fstat(fd)) == token(before) ==
             token(os.lstat(path)), 'Whole EOF and stable path/fd')
    finally:
        os.close(fd)
    raw = b''.join(pieces)
    if expected is not None:
        need(pin(raw) == expected, 'Exact complete original bytes/SHA')
    check(); return raw


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(path, check):
    check(); path = real(path); path.mkdir(mode=0o700); sync(path.parent); check()


def put(path, raw, check, cap=64 << 20):
    check(); path = real(path)
    need(type(raw) is bytes and len(raw) <= cap, 'Finite complete artifact')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(fd, 0o600); view = memoryview(raw)
        while view:
            check(); count = os.write(fd, view); need(count > 0, 'Write progress'); view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent); need(read(path, cap, check) == raw, 'Full durable artifact readback')
    return pin(raw)


class Store:
    """At most 192 MiB nonrefundable output reservations, including failed writes."""
    def __init__(self, root, check):
        self.root, self.check = Path(root), check
        self.reserved, self.names, self.files = 0, set(), {}

    def reserve(self, name, amount):
        self.check(); p = Path(name)
        need(not p.is_absolute() and '..' not in p.parts and str(p) == name and len(p.parts) == 1
             and len(name.encode('ascii')) <= 96 and name not in self.names,
             'Unique complete simple artifact name')
        need(type(amount) is int and 0 <= amount <= 64 << 20 and self.reserved + amount <= 192 << 20
             and len(self.names) < 64, 'Finite pre-write total output reservation')
        self.names.add(name); self.reserved += amount
        return self.root / name

    def keep(self, name, raw, cap=64 << 20):
        need(type(raw) is bytes and len(raw) <= cap, 'Whole original at declared cap')
        path = self.reserve(name, len(raw)); descriptor = put(path, raw, self.check, cap)
        self.files[name] = descriptor; return descriptor

    def stream(self, name, cap):
        return Stream(self, name, cap)


class Stream:
    def __init__(self, store, name, cap):
        self.store, self.name, self.cap, self.used = store, name, cap, 0
        self.path = store.reserve(name, cap)
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.fchmod(self.fd, 0o600); self.closed = False

    def bytes(self, raw):
        self.store.check(); need(not self.closed and type(raw) is bytes and self.used + len(raw) <= self.cap,
                                 'Complete bounded stream append')
        self.used += len(raw)
        view = memoryview(raw)
        while view:
            self.store.check(); count = os.write(self.fd, view); need(count > 0, 'Stream write progress'); view = view[count:]

    def write(self, text):
        need(type(text) is str, 'Text stdout/stderr only')
        self.bytes(text.encode('utf-8')); return len(text)

    def flush(self):
        if not self.closed:
            self.store.check(); os.fsync(self.fd)

    def finish(self):
        if self.closed: return
        try:
            self.flush()
        finally:
            os.close(self.fd); self.closed = True
        sync(self.path.parent)
        raw = read(self.path, self.cap, self.store.check)
        self.store.files[self.name] = pin(raw)
