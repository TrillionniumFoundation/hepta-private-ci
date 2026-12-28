"""Standalone create-only source materializer. AST only, no candidate imports."""
import argparse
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
import zipfile

REMOTE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-strict-literal-29c21622-v1')
SOURCE = REMOTE / 'source_package'
OUT = REMOTE / 'source_installation_once_v1'
START = time.monotonic()
DEADLINE = START + 90


def timeout(*unused):
    os._exit(124)


signal.signal(signal.SIGALRM, timeout)
signal.signal(signal.SIGXCPU, timeout)
signal.setitimer(signal.ITIMER_REAL, 90)
resource.setrlimit(resource.RLIMIT_CPU, (30, 40))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def need(ok, message):
    if not ok: raise ValueError(message)
    if time.monotonic() >= DEADLINE: timeout()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def sync(p):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def directory(p):
    need(p.is_absolute() and p.resolve() == p and not p.is_symlink(), 'Exact source directory')
    if not p.exists():
        need(p.parent.is_dir(), 'Existing parent'); p.mkdir(mode=0o700); sync(p.parent)
    s = p.stat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid(), 'Owned source directory')


def put(p, raw):
    pending = []; parent = p.parent
    while not parent.exists(): pending.append(parent); parent = parent.parent
    for d in reversed(pending): directory(d)
    need(p.parent.resolve() == p.parent and len(raw) <= 16 << 20, 'Exact bounded source destination')
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
    try:
        offset = 0
        while offset < len(raw):
            need(True, 'Deadline'); n = os.write(fd, raw[offset:offset + (1 << 20)])
            need(n > 0, 'Write progress'); offset += n
        os.fsync(fd)
    finally: os.close(fd)
    sync(p.parent)
    s = p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid()
         and s.st_size == len(raw) and p.read_bytes() == raw, 'Whole source readback')


def main():
    error = None; passed = False; installed = []; ast_count = 0
    try:
        p = argparse.ArgumentParser()
        p.add_argument('--source-sha', required=True); p.add_argument('--zip-sha', required=True)
        p.add_argument('--zip-bytes', required=True, type=int)
        a = p.parse_args()
        directory(REMOTE)
        need(not OUT.exists() and not SOURCE.exists(), 'Entirely new installation, no overwrite or retry')
        directory(OUT)
        incoming = sys.stdin.buffer.read((12 << 20) + 1)
        need(len(incoming) <= 12 << 20, 'Bounded original upload')
        put(OUT / 'STDIN.original.b64', incoming)
        raw = base64.b64decode(incoming, validate=True)
        put(OUT / 'SOURCE.original.zip', raw)
        need(pin(raw) == {'bytes': a.zip_bytes, 'sha256': a.zip_sha}, 'Exact whole source ZIP')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos = z.infolist(); names = [x.filename for x in infos]
            need(len(names) == len(set(names)) and not z.comment and len(names) <= 97, 'Closed source ZIP namespace')
            total = 0
            for info in infos:
                q = PurePosixPath(info.filename)
                need(not q.is_absolute() and '..' not in q.parts and str(q) == info.filename
                     and '\\' not in info.filename and not info.is_dir() and not info.flag_bits & 1
                     and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                     and info.file_size <= 16 << 20, 'Safe complete regular source member')
                total += info.file_size; need(total <= 8 << 20, 'Full source expanded bound')
            mf = z.read('SOURCE_MANIFEST.json')
            need(pin(mf)['sha256'] == a.source_sha, 'Pinned manifest original bytes')
            rows = json.loads(mf)['files']
            need(type(rows) is list and len(rows) <= 96 and len(rows) + 1 == len(names), 'Complete declared source closure')
            expected = {r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in rows}
            need(len(expected) == len(rows) and set(names) == set(expected) | {'SOURCE_MANIFEST.json'}, 'Exact source member set')
            directory(SOURCE)
            for name in sorted(expected):
                body = z.read(name)
                need(pin(body) == expected[name], 'Whole source member CRC/EOF/SHA')
                put(SOURCE / name, body); installed.append({'path': name, **pin(body)})
                if name.endswith('.py'):
                    ast.parse(body, filename=name); compile(body, name, 'exec', dont_inherit=True)
                    ast_count += 1
            put(SOURCE / 'SOURCE_MANIFEST.json', mf)
        passed = True
    except BaseException as exc:
        passed = False; error = {'type': type(exc).__name__, 'message': str(exc)[:4096]}
    result = {'schema': 'ndu.samepoint58.strict-literal.source-install.v1',
        'passed': passed and error is None, 'error': error, 'installed': installed,
        'AST_only': ast_count, 'candidate_imports_or_calls': 0, 'math_calls': 0,
        'source': str(SOURCE), 'elapsed_seconds': time.monotonic() - START}
    raw = (json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    publication_error = None
    try:
        if OUT.is_dir(): put(OUT / 'RESULT.json', raw)
        else: passed = False
    except BaseException as exc:
        passed = False; publication_error = repr(exc)
    need(True, 'Final deadline')
    print(json.dumps({'passed': passed and error is None, 'result': str(OUT / 'RESULT.json'),
                      **pin(raw), 'math_calls': 0, 'publication_error': publication_error},
                     sort_keys=True, separators=(',', ':')), flush=True)
    need(True, 'Final deadline'); os._exit(0 if passed and error is None else 1)


if __name__ == '__main__':
    main()
