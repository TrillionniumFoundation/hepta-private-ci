"""Bounded metadata I/O; no allocator, square root, network, or cloud API."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import time

TASK = 'ndu-nonconcave-global-finite-29c21622-v1'
PART = 3 << 20
META = 256 << 10
FLAGS = ('source_and_math_reviewed', 'finite_resources_and_full_prefix_reviewed',
         'mechanical_fresh_reader_authorized', 'execution_route_reviewed')


def need(ok, code):
    if ok is not True:
        raise ValueError(code)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None)) and a == b


def parse(raw, *, finite_float=False):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'DUPLICATE_JSON_KEY')
            out[k] = v
        return out
    def floating(s):
        need(finite_float, 'JSON_FLOAT')
        value = float(s)
        need(math.isfinite(value), 'JSON_NONFINITE')
        return value
    def reject(_):
        raise ValueError('JSON_NONFINITE')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                      parse_float=floating, parse_constant=reject)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('utf-8')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_mode, s.st_uid, s.st_nlink]


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path, cap):
    path = Path(path)
    need(path.is_absolute() and path == path.resolve(), 'CANONICAL_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and 0 <= before.st_size <= cap,
             'BOUNDED_OWNED_ORIGINAL')
        chunks, left = [], cap + 1
        while left:
            block = os.read(fd, min(65536, left))
            if not block:
                break
            chunks.append(block)
            left -= len(block)
        raw = b''.join(chunks)
        need(len(raw) == before.st_size and len(raw) <= cap
             and token(before) == token(os.fstat(fd)) == token(path.lstat()), 'WHOLE_STABLE_EOF')
        return raw, token(before)
    finally:
        os.close(fd)


def relative(name):
    need(type(name) is str and 0 < len(name.encode()) <= 512
         and len(name.split('/')) <= 8 and '\\' not in name and '\0' not in name
         and all(p not in ('', '.', '..') for p in name.split('/')), 'RELATIVE_NAME')
    return name


def separate(a, b):
    a, b = Path(a), Path(b)
    need(a != b and a not in b.parents and b not in a.parents, 'DISJOINT_PATHS')


class Clock:
    """One absolute origin; registered signals cannot renew the close deadline."""
    def __init__(self, work=180, close=30, absolute=210, *, started=None, cpu=(180, 195)):
        self.started = time.monotonic_ns() if started is None else started
        self.work_end = self.started + work * 10**9
        self.absolute_end = self.started + absolute * 10**9
        self.close_seconds = close
        self.state = (False, self.absolute_end)
        self.alarm = None
        self.kill = lambda: None
        self.signals = {signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ, signal.SIGTERM}
        for sig in self.signals:
            signal.signal(sig, self.work_alarm)
        self.arm(self.work_end)
        signal.pthread_sigmask(signal.SIG_UNBLOCK, self.signals)
        for kind, bounds in ((resource.RLIMIT_CPU, cpu),
                             (resource.RLIMIT_AS, (1 << 30, 1 << 30)),
                             (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
                             (resource.RLIMIT_NOFILE, (64, 64)),
                             (resource.RLIMIT_CORE, (0, 0))):
            _, hard = resource.getrlimit(kind)
            need(hard == resource.RLIM_INFINITY or hard >= bounds[1], 'INHERITED_LIMIT')
            resource.setrlimit(kind, bounds)
        cpus = os.sched_getaffinity(0)
        need(bool(cpus), 'CPU_AVAILABLE')
        os.sched_setaffinity(0, {min(cpus)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)

    def arm(self, end):
        left = end - time.monotonic_ns()
        if left <= 0:
            self.hard(None, None)
        signal.setitimer(signal.ITIMER_REAL, left / 10**9)

    def close(self):
        old = signal.pthread_sigmask(signal.SIG_BLOCK, self.signals)
        try:
            self.state = (True, min(self.state[1], self.absolute_end,
                                   time.monotonic_ns() + self.close_seconds * 10**9))
            for sig in self.signals:
                signal.signal(sig, self.hard)
            self.arm(self.state[1])
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)

    def hard(self, _sig, _frame):
        try:
            self.kill()
        finally:
            os._exit(124)

    def work_alarm(self, sig, _frame):
        self.close()
        self.alarm = {'signal': int(sig), 'observed_ns': time.monotonic_ns()}
        self.kill()
        raise TimeoutError('WORK_LIMIT')


class Writer:
    """Bytes/names are reserved before I/O, including failed and partial writes."""
    def __init__(self, root, work_cap, close_cap, *, names=128):
        self.root, self.work_cap, self.close_cap, self.name_cap = Path(root), work_cap, close_cap, names
        self.state = (0, 0, frozenset(), {})
        self.fds = {}
        self.dirs = {self.root}

    def directory(self, path):
        if path in self.dirs:
            return
        self.directory(path.parent)
        path.mkdir(mode=0o700)
        sync_dir(path.parent)
        self.dirs.add(path)

    def append(self, name, raw, *, closing=False, file_cap=PART):
        relative(name)
        need(type(raw) is bytes, 'BYTE_WRITE')
        work, close, names, sizes = self.state
        nw, nc = work + (0 if closing else len(raw)), close + (len(raw) if closing else 0)
        nn, ns = names | {name}, dict(sizes)
        ns[name] = ns.get(name, 0) + len(raw)
        need(nw <= self.work_cap and nc <= self.close_cap and len(nn) <= self.name_cap
             and ns[name] <= file_cap <= PART, 'NONREFUNDABLE_WRITE_CAP')
        self.state = (nw, nc, frozenset(nn), ns)
        if name not in self.fds:
            need(name not in names, 'NO_REOPEN_AFTER_CLOSE_OR_FAILED_OPEN')
            path = self.root / name
            self.directory(path.parent)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            os.fchmod(fd, 0o600)
            self.fds[name] = fd
            sync_dir(path.parent)
        view = memoryview(raw)
        while view:
            n = os.write(self.fds[name], view)
            need(n > 0, 'SHORT_WRITE')
            view = view[n:]

    def close_file(self, name):
        if name in self.fds:
            fd = self.fds.pop(name)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    def put(self, name, raw, *, closing=False, cap=META):
        need(name not in self.state[2], 'CREATE_ONLY_NAME')
        self.append(name, raw, closing=closing, file_cap=cap)
        self.close_file(name)

    def json(self, name, value, *, closing=False, cap=META):
        self.put(name, encode(value), closing=closing, cap=cap)

    def finish(self):
        for name in tuple(self.fds):
            self.close_file(name)
        sync_dir(self.root)


def inventory(root):
    rows = {}
    for path in sorted(Path(root).rglob('*')):
        need(not path.is_symlink(), 'NO_SYMLINK_MEMBER')
        if path.is_dir():
            continue
        name = relative(path.relative_to(root).as_posix())
        body, t = read(path, PART)
        rows[name] = {'pin': pin(body), 'token': t}
    return rows


def source_snapshot(root, manifest_sha):
    raw, t = read(Path(root) / 'SOURCE_MANIFEST.json', META)
    need(pin(raw)['sha256'] == manifest_sha, 'SOURCE_MANIFEST_PIN')
    mf = parse(raw)
    need(type(mf) is dict and mf.get('schema') == 'ng.finite.source.v1'
         and mf.get('actual') is None and type(mf.get('files')) is dict, 'SOURCE_MANIFEST_SCHEMA')
    rows = inventory(root)
    need(set(rows) == set(mf['files']) | {'SOURCE_MANIFEST.json'}, 'SOURCE_NAMESPACE')
    for name, expected in mf['files'].items():
        need(same(rows[name]['pin'], expected), 'SOURCE_MEMBER_PIN')
    return {'manifest': pin(raw), 'files': rows, 'manifest_token': t}
