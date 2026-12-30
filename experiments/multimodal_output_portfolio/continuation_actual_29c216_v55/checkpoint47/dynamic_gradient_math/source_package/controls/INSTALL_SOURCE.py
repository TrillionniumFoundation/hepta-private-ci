"""Create-only installation of one small fixed source. No project/math import."""
import os
import signal
import time

STARTED = time.monotonic()


def hard_exit(*_):
    os._exit(124)


signal.signal(signal.SIGALRM, hard_exit)
signal.signal(signal.SIGXCPU, hard_exit)
signal.setitimer(signal.ITIMER_REAL, 60.0)

import base64
import hashlib
import io
import json
from pathlib import Path
import resource
import stat
import sys
import zipfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-share-gradient-arithmetic-29c21622-v1')
SOURCE = ROOT / 'source_package'
PROFILE = 'ndu.dynamic-share.saved-arithmetic.desktop.v1'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def check():
    if time.monotonic() - STARTED >= 60.0:
        os._exit(124)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'Unique input/source JSON keys'); result[k] = v
        return result
    def bad(_):
        raise ValueError('No nonfinite JSON')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, raw):
    check(); need(len(raw) <= 256 << 10, 'Individual source/receipt cap')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            check(); n = os.write(fd, view); need(n > 0, 'Installer write progress'); view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == len(raw),
             'New regular source file')
        parts, total = [], 0
        while True:
            check(); part = os.read(fd, 65536)
            if not part:
                break
            total += len(part); need(total <= len(raw), 'Exact installed byte cap'); parts.append(part)
        after = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(total == len(raw) and b''.join(parts) == raw and fields(before) == fields(after)
             == fields(os.lstat(path)), 'Complete source fsync/readback/EOF and stable identity')
    finally:
        os.close(fd)


def install():
    available = os.sched_getaffinity(0); need(bool(available), 'An available CPU')
    os.sched_setaffinity(0, {min(available)})
    n = os.nice(0)
    if n < 15:
        os.nice(15 - n)
    for label, limit in {'CPU': (45, 50), 'AS': (256 << 20, 256 << 20),
                         'FSIZE': (4 << 20, 4 << 20), 'NOFILE': (64, 64), 'CORE': (0, 0)}.items():
        kind = getattr(resource, 'RLIMIT_' + label); old = resource.getrlimit(kind)
        need(all(a == resource.RLIM_INFINITY or a >= b for a, b in zip(old, limit)), 'Inherited installer resource')
        resource.setrlimit(kind, limit)
    raw_input = sys.stdin.buffer.read((1 << 20) + 1)
    need(0 < len(raw_input) <= 1 << 20, 'Formal H stdin one MiB cap')
    inp = parse(raw_input)
    need(type(inp) is dict and set(inp) == {'schema', 'profile', 'destination', 'archive', 'manifest', 'zip_base64'}
         and inp['schema'] == 'ndu.dynamic-share.saved-arithmetic.desktop.v1.install' and inp['profile'] == PROFILE
         and inp['destination'] == str(SOURCE) and type(inp['zip_base64']) is str,
         'Fixed source-only installation request')
    raw = base64.b64decode(inp['zip_base64'], validate=True)
    need(len(raw) <= 512 << 10 and pin(raw) == inp['archive'], 'Whole transport ZIP identity and finite input')
    files, total = {}, 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist(); need(1 < len(infos) <= 128 and not z.comment, 'Finite complete source ZIP')
        for row in infos:
            check(); name = row.filename; p = Path(name)
            need(name.isascii() and len(name) <= 240 and not p.is_absolute() and str(p) == name
                 and all(x not in ('', '.', '..') for x in p.parts) and name not in files
                 and not row.is_dir() and stat.S_ISREG(row.external_attr >> 16)
                 and row.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and row.flag_bits == 0 and not row.extra and not row.comment
                 and 0 <= row.file_size <= 256 << 10, 'Canonical bounded original source member')
            total += row.file_size; need(total <= 2 << 20, 'Full source expansion cap')
            body = z.read(row); need(len(body) == row.file_size, 'Every complete source member CRC/EOF')
            files[name] = body
    need('SOURCE_MANIFEST.json' in files and pin(files['SOURCE_MANIFEST.json']) == inp['manifest'], 'Exact manifest bytes')
    mf = parse(files['SOURCE_MANIFEST.json'])
    need(mf.get('schema') == 'ndu.dynamic-share.gradient.source-manifest.v1' and mf.get('profile') == 'ndu.dynamic-share.real-conditional-gradient.v1'
         and mf.get('mathematical_forward_parent') == '217adea49c0e4a16f896bcb8791b58695735ba8385982d85d0069579dedd10b1'
         and mf.get('actual') is None and set(files) == set(mf['files']) | {'SOURCE_MANIFEST.json'}
         and all(pin(files[n]) == d for n, d in mf['files'].items()), 'Complete frozen source payload closure')
    for p in ROOT.parents:
        need(stat.S_ISDIR(os.lstat(p).st_mode), 'Real pre-existing root parents')
    ROOT.mkdir(mode=0o700); sync(ROOT.parent)
    SOURCE.mkdir(mode=0o700); sync(ROOT)
    (ROOT / 'inputs').mkdir(mode=0o700); sync(ROOT)
    directories = {SOURCE}
    for name, raw in sorted(files.items()):
        target = SOURCE / name
        for p in reversed(target.parents):
            if SOURCE in p.parents and p not in directories:
                p.mkdir(mode=0o700); sync(p.parent); directories.add(p)
        put(target, raw)
    # First all files read back, then modes, then deepest directory durability.
    for name in sorted(files):
        check(); p = SOURCE / name
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            os.fchmod(fd, 0o444); os.fsync(fd)
        finally:
            os.close(fd)
    for p in sorted(directories, key=lambda x: len(x.parts), reverse=True):
        os.chmod(p, 0o555); sync(p)
    sync(ROOT)
    receipt = {'schema': 'ndu.dynamic-share.saved-arithmetic.desktop.v1.install-receipt', 'passed': True,
        'profile': PROFILE, 'host_kind': 'desktop', 'source_root': str(SOURCE),
        'source_manifest': inp['manifest'], 'source_zip': inp['archive'],
        'files': {n: pin(b) for n, b in sorted(files.items())}, 'source_bytes': total,
        'math_or_candidate_functions_called': 0, 'producer_actual': None,
        'saved_reader_actual': None, 'root_admission': None}
    out = encoded(receipt); put(ROOT / 'INSTALL_RECEIPT.json', out)
    check(); view = memoryview(out)
    while view:
        check(); count = os.write(1, view); need(count > 0, 'Installer stdout progress'); view = view[count:]
    os._exit(0)


if __name__ == '__main__':
    install()
