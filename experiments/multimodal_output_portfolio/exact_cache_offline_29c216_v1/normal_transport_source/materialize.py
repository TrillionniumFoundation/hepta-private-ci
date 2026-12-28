"""Materialize complete saved normal bytes into the fixed assembler input directory."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zipfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3')
DEST = ROOT / 'service_originals'
OUT = ROOT / 'normal_materialize_v1'
START = time.monotonic()
DEADLINE = START + 90
CLOSING = False


def need(value, message):
    if not value:
        raise ValueError(message)


def hard(*_):
    os._exit(124)


def close():
    global CLOSING, DEADLINE
    if not CLOSING:
        CLOSING = True
        DEADLINE = min(START + 110, time.monotonic() + 20)
    signal.signal(signal.SIGALRM, hard)
    signal.signal(signal.SIGXCPU, hard)
    signal.setitimer(signal.ITIMER_REAL, max(0.000001, DEADLINE - time.monotonic()))
    check()


def expire(*_):
    close()
    raise TimeoutError('Original metadata materialization deadline')


def check():
    if time.monotonic() >= DEADLINE:
        hard() if CLOSING else expire()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def safe(path):
    need(path.is_absolute() and path.resolve() == path and not any(p.is_symlink() for p in (path, *path.parents)), 'Canonical owned output hierarchy')


def sync(path):
    check()
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw):
    check()
    safe(path)
    need(path.parent.is_dir() and path.parent.stat().st_uid == os.geteuid(), 'Existing owned parent')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        cursor = 0
        while cursor < len(raw):
            check()
            count = os.write(fd, raw[cursor:cursor + 65536])
            need(count > 0, 'Metadata write progress')
            cursor += count
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_uid == os.geteuid() and first.st_size == len(raw), 'Complete owned single-link original')
        body = bytearray()
        while len(body) <= len(raw):
            check()
            data = os.read(fd, min(65536, len(raw) + 1 - len(body)))
            if not data:
                break
            body.extend(data)
        token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(bytes(body) == raw and token(first) == token(os.fstat(fd)) == token(path.lstat()), 'Full durable original readback')
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    signal.setitimer(signal.ITIMER_REAL, max(0.000001, DEADLINE - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 40))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    result = {'schema': 'ndu.range-normal-materialization-result.v1', 'passed': False, 'written': {}, 'model_calls': 0, 'HTTP_calls': 0, 'source_originals_reconstructed': False}
    claimed = False
    try:
        raw_packet = sys.stdin.buffer.read((1 << 20) + 1)
        need(len(raw_packet) < 1 << 20, 'Complete bounded packet')
        packet = json.loads(raw_packet)
        need(packet['schema'] == 'ndu.range-normal-materialize-packet.v1', 'Fixed packet schema')
        body = base64.b64decode(packet['base64'], validate=True)
        need(pin(body) == packet['archive'] and len(body) < 1 << 20, 'Complete original transport ZIP')
        for parent in (ROOT, DEST):
            safe(parent)
            need(parent.is_dir() and parent.stat().st_uid == os.geteuid(), 'Existing owned layout')
            sync(parent)
        need(not OUT.exists(), 'One create-only materialization')
        OUT.mkdir(mode=0o700)
        sync(ROOT)
        claimed = True
        write(OUT / 'PACKET.original.json', raw_packet)
        write(OUT / 'NORMALS.original.zip', body)
        names = {'segment_%04d/%s.original.json' % (i, key) for i in range(75) for key in ('REQUEST', 'START', 'STATUS', 'LOGS')}
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            members = archive.infolist()
            need(len(members) == 301 and {x.filename for x in members} == names | {'MANIFEST.json'}, 'Exactly 300 originals and manifest')
            need(not archive.comment and all(0 < x.file_size <= 65536 and not x.flag_bits & 1 and stat.S_ISREG(x.external_attr >> 16) for x in members), 'Bounded regular unencrypted ZIP members')
            need(sum(x.file_size for x in members) <= 8 << 20, 'Finite expanded metadata bytes')
            raw_manifest = archive.read('MANIFEST.json')
            need(pin(raw_manifest) == packet['manifest'], 'Whole manifest SHA')
            manifest = json.loads(raw_manifest)
            need(manifest['schema'] == 'ndu.range-normal-original-transport.v1' and set(manifest['files']) == names and len(manifest['jobs']) == len(set(manifest['jobs'])) == 75, '75 distinct original jobs')
            need(manifest['normal_requests'] == {'bytes': 70558, 'sha256': '2d6cdd5cdacf541db0f5c028787fd358876f059dbeb35d9bce289f99e1231f60'}, 'Frozen request collection identity')
            for name in sorted(names):
                raw = archive.read(name)
                need(pin(raw) == manifest['files'][name], 'Full original member SHA/CRC/EOF')
                write(DEST / name, raw)
                result['written'][name] = pin(raw)
            write(OUT / 'MANIFEST.json', raw_manifest)
        need(len(result['written']) == 300, 'All300 original files retained')
        result.update(passed=True, archive=pin(body), manifest=pin(raw_manifest))
    except BaseException as exc:
        close()
        result['passed'] = False
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    close()
    result['passed'] = result['passed'] is True and result.get('error') is None and len(result['written']) == 300
    result['elapsed_seconds'] = time.monotonic() - START
    if claimed:
        write(OUT / 'RESULT.original.json', canonical(result))
    print(json.dumps({'passed': result['passed'], 'written': len(result['written']), 'result': pin(canonical(result)), 'error': result.get('error')}, sort_keys=True), flush=True)
    check()
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
