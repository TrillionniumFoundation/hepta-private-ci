"""Bounded saved-byte I/O for one create-only exact public-asset assembly."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3')
SOURCE = ROOT / 'assembly_source'
INPUT = ROOT / 'segments'
OUTPUT = ROOT / 'assembly_once_v1'
CACHE = ROOT / 'complete_cache_v1'
KEY = 'ndu-exact-wheel-cache-assembly-29c21622-v1-first'
BYTES_READ = 0


def need(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode()


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'Duplicate input key')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_uid, s.st_gid, s.st_mode, s.st_nlink)


def safe(value, exists=False):
    p = Path(value)
    need(p.is_absolute() and str(p) == str(value) and '..' not in p.parts
         and not any(q.is_symlink() for q in (p, *p.parents)), 'Canonical non-symlink path')
    if exists:
        need(p.exists(), 'Declared original exists')
    return p


class WorkExpired(BaseException):
    pass


class Budget:
    def __init__(self):
        self.started = time.monotonic()
        self.deadline = self.started + 300
        self.closing = False
        signal.signal(signal.SIGALRM, self.expire)
        signal.signal(signal.SIGXCPU, self.expire)
        signal.setitimer(signal.ITIMER_REAL, 300)
        resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

    def hard(self, *unused):
        os._exit(124)

    def close(self):
        if not self.closing:
            self.closing = True
            self.deadline = min(self.started + 360, time.monotonic() + 60)
        signal.signal(signal.SIGALRM, self.hard)
        signal.signal(signal.SIGXCPU, self.hard)
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            self.hard()
        signal.setitimer(signal.ITIMER_REAL, remaining)

    def expire(self, *unused):
        self.close()
        raise WorkExpired('Assembly original work deadline')

    def work(self):
        if self.closing or time.monotonic() >= self.deadline:
            self.expire()

    def check(self):
        if time.monotonic() >= self.deadline:
            self.hard() if self.closing else self.expire()


def syncdir(p, check):
    check()
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    check()


def mkdir(p, check):
    check()
    p = safe(p)
    need(ROOT == p or ROOT in p.parents, 'Only this assembly namespace')
    need(p.parent.is_dir() and not p.exists(), 'Create-only assembly directory')
    p.mkdir(mode=0o700)
    syncdir(p.parent, check)


def scan(p, cap, check, expected=None, collect=False, sink=None):
    global BYTES_READ
    check()
    p = safe(p, True)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and 0 <= before.st_size <= cap,
             'Bounded owned single-link regular file')
        if expected is not None:
            need(before.st_size == expected['bytes'], 'Exact original length before read')
        digest, size, parts = hashlib.sha256(), 0, []
        while True:
            check()
            b = os.read(fd, min(1 << 20, cap - size + 1))
            if not b:
                break
            size += len(b)
            BYTES_READ += len(b)
            need(size <= before.st_size <= cap, 'Complete bounded original')
            digest.update(b)
            if collect:
                parts.append(b)
            if sink is not None:
                view = memoryview(b)
                while view:
                    check()
                    count = sink.write(view)
                    need(type(count) is int and count > 0, 'Complete assembly write')
                    view = view[count:]
        need(size == before.st_size and token(before) == token(os.fstat(fd))
             == token(p.lstat()), 'Whole source stable descriptor/path and EOF')
        observed = {'bytes': size, 'sha256': digest.hexdigest()}
        if expected is not None:
            need(observed == {k: expected[k] for k in ('bytes', 'sha256')}, 'Exact complete SHA')
        return observed, b''.join(parts) if collect else None, token(before)
    finally:
        os.close(fd)


def read(p, cap, check, expected=None):
    return scan(p, cap, check, expected, collect=True)[1]


def write(p, raw, check, readonly=False):
    check()
    p = safe(p)
    need(len(raw) <= 16 << 20 and p.parent.is_dir(), 'Bounded new metadata')
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            check()
            n = os.write(fd, view)
            need(n > 0, 'Positive metadata write')
            view = view[n:]
        if readonly:
            os.fchmod(fd, 0o444)
        os.fsync(fd)
    finally:
        os.close(fd)
    syncdir(p.parent, check)
    need(read(p, max(1, len(raw)), check) == raw, 'Complete metadata fsync/readback')
    return {'path': str(p), **pin(raw)}
