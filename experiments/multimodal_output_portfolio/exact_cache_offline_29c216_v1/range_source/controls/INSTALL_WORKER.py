"""Create-only source installation on the declared AI395 namespace; zero HTTP."""
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import warnings
import zipfile

ROOT = Path('/home/qq/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3')
SOURCE = ROOT / 'frozen'
OUTPUT = ROOT / 'source_install_once_v3'
ZIP_BYTES = 16962
ZIP_SHA = '77c470dd119cbe18ca4b817f8fab937587c0c6c8e6cc039c9706beb0de31f032'
MF_SHA = '82210a22b14901c88cb8677b9d99b8102585b39e0872e110d9dace457fd2c15f'
START = time.monotonic()
DEADLINE = START + 30
CLOSING = False


class Expired(BaseException):
    pass


def alarm(*_):
    global CLOSING, DEADLINE
    if CLOSING:
        os._exit(124)
    CLOSING = True
    DEADLINE = min(START + 45, time.monotonic() + 15)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    raise Expired('Source installation work deadline')


def check():
    if time.monotonic() >= DEADLINE:
        alarm()


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def safe(p):
    need(p.is_absolute() and p.resolve() == p
         and not any(q.is_symlink() for q in (p, *p.parents)), 'Canonical owned path')


def sync(p):
    check()
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    check()


def directory(p):
    check()
    safe(p)
    if p.exists():
        need(p.is_dir() and p.stat().st_uid == os.geteuid(), 'Existing owned directory')
        return
    need(ROOT == p or ROOT in p.parents, 'Only the new task namespace')
    if not p.parent.exists():
        directory(p.parent)
    p.mkdir(mode=0o700)
    sync(p.parent)


def whole(p, cap=1 << 20):
    check()
    safe(p)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, 'Bounded regular original')
        chunks = []
        size = 0
        while True:
            check()
            b = os.read(fd, min(65536, cap - size + 1))
            if not b:
                break
            size += len(b)
            need(size <= cap, 'Full original cap')
            chunks.append(b)
        token = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        need(size == before.st_size and token(before) == token(os.fstat(fd))
             == token(p.lstat()), 'Whole stable source and EOF')
        return b''.join(chunks)
    finally:
        os.close(fd)


def create(p, raw, readonly=False):
    check()
    directory(p.parent)
    safe(p)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            check()
            count = os.write(fd, raw[offset:offset + 65536])
            need(count > 0, 'Positive source write')
            offset += count
        if readonly:
            os.fchmod(fd, 0o444)
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(p.parent)
    need(whole(p) == raw, 'Complete new source readback')


def main():
    global CLOSING, DEADLINE
    os.umask(0o077)
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    result = {'schema': 'ndu.exact-range-source-install.v3', 'passed': False,
              'http_requests': 0, 'candidate_calls': 0}
    claimed = False
    try:
        need(sys.version_info[:3] == (3, 14, 4), 'Observed AI395 Python 3.14.4')
        encoded = sys.stdin.buffer.read(32769)
        need(len(encoded) <= 32768, 'Finite source packet stdin')
        body = base64.b64decode(encoded, validate=True)
        need(pin(body) == {'bytes': ZIP_BYTES, 'sha256': ZIP_SHA}, 'Exact original source ZIP')
        directory(ROOT)
        need(not OUTPUT.exists(), 'One source-only evidence namespace')
        directory(OUTPUT)
        claimed = True
        create(OUTPUT / 'STDIN.base64.original.txt', encoded)
        create(OUTPUT / 'SOURCE.original.zip', body)
        directory(SOURCE)
        directory(ROOT / 'segments')
        before = {}
        compiled = []
        created = []
        existing = []
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            names = z.namelist()
            need(len(names) == len(set(names)) == 3, 'Exactly three retained source members')
            mf = z.read('SOURCE_MANIFEST.json')
            need(pin(mf)['sha256'] == MF_SHA, 'Frozen worker manifest')
            expected = json.loads(mf)['files']
            need(set(names) == set(expected) | {'SOURCE_MANIFEST.json'}, 'Exact payload namespace')
            expected['SOURCE_MANIFEST.json'] = pin(mf)
            for name in sorted(names):
                check()
                rel = PurePosixPath(name)
                need(not rel.is_absolute() and str(rel) == name and '..' not in rel.parts
                     and '\\' not in name, 'Safe source member')
                raw = z.read(name)
                need(pin(raw) == expected[name], 'Full member CRC and SHA')
                target = SOURCE / name
                if target.exists():
                    need(whole(target) == raw and stat.S_IMODE(target.stat().st_mode) == 0o444,
                         'Only identical already sealed source')
                    existing.append(name)
                else:
                    create(target, raw, readonly=True)
                    created.append(name)
                before[name] = pin(whole(target))
                if name.endswith('.py'):
                    with warnings.catch_warnings(record=True) as warnings_seen:
                        warnings.simplefilter('always')
                        compile(ast.parse(raw, filename=name), name, 'exec', dont_inherit=True)
                    need(not warnings_seen, 'No actual interpreter AST/compile warning')
                    compiled.append(name)
        actual = set()
        for p in SOURCE.rglob('*'):
            check()
            need(not p.is_symlink(), 'No installed alias')
            if p.is_file():
                actual.add(p.relative_to(SOURCE).as_posix())
            need(len(actual) <= 3, 'Bounded source namespace')
        need(actual == set(before) and len(compiled) == 1, 'All three source files; one AST only')
        after = {name: pin(whole(SOURCE / name)) for name in before}
        need(before == after, 'Complete source unchanged')
        result.update(passed=True, source_manifest_sha256=MF_SHA, before=before, after=after,
                      created=created, existing_identical=existing, ast_compile_only=compiled,
                      python=sys.version, elapsed_seconds=time.monotonic() - START)
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    if not CLOSING:
        CLOSING = True
        DEADLINE = min(START + 45, time.monotonic() + 15)
        signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    check()
    raw = canonical(result)
    if claimed:
        create(OUTPUT / 'RESULT.json', raw)
    sys.stdout.write(json.dumps({'passed': result['passed'], 'result': pin(raw),
                                'http_requests': 0, 'candidate_calls': 0}, sort_keys=True) + '\n')
    sys.stdout.flush()
    check()
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
