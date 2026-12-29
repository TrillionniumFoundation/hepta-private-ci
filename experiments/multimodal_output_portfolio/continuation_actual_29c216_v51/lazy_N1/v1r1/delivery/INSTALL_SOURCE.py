"""Create-only source installation. No candidate import, fixture, or model call."""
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
import traceback
import zipfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-lazy-selected-branch-29c21622-v1r1')
SOURCE = ROOT / 'source_package'
MF = {'bytes': 11957, 'sha256': 'b01a273df15d8df66c3f491c61f43c87fb55d94c7ff4563be0d828cb4780bebd'}
ZIP = {'bytes': 198364, 'sha256': 'ca354bf17f5b423f14e3025e48315ba98a8a9c9395fed12841cee2d464fab0c9'}
sys.dont_write_bytecode = True


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, raw, mode):
    need(path.resolve() == path and not path.exists(), 'Create-only canonical destination')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            need(n > 0, 'Complete source write')
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    syncdir(path.parent)
    observed = path.read_bytes()
    need(observed == raw, 'Complete original source readback')
    return pin(raw)


def main():
    began = time.monotonic(); closing_deadline = None
    created = False; error = None; ok = False; completed = []

    def hard(*unused):
        os._exit(124)

    def close():
        nonlocal closing_deadline
        if closing_deadline is None:
            closing_deadline = min(began + 150, time.monotonic() + 30)
        signal.signal(signal.SIGALRM, hard); signal.signal(signal.SIGXCPU, hard)
        remaining = closing_deadline - time.monotonic()
        if remaining <= 0:
            hard()
        signal.setitimer(signal.ITIMER_REAL, remaining)

    def expired(*unused):
        close()
        raise RuntimeError('Source installation work deadline; original closing deadline remains armed')

    def work():
        if time.monotonic() >= began + 120:
            expired()

    def guard():
        if time.monotonic() >= closing_deadline:
            hard()

    signal.signal(signal.SIGALRM, expired); signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, 120)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    try:
        data = sys.stdin.buffer.read((1 << 20) + 1)
        need(len(data) <= 1 << 20, 'Finite complete formal stdin')
        packet = json.loads(data)
        need(set(packet) == {'schema', 'archive', 'manifest', 'base64'}
             and packet['schema'] == 'ndu.lazy-selected-branch.typed-state.source-packet.v1r1'
             and packet['archive'] == ZIP and packet['manifest'] == MF,
             'Exact reviewed source packet, never a candidate input')
        raw = base64.b64decode(packet['base64'], validate=True)
        need(pin(raw) == ZIP, 'Whole source ZIP pin')
        bodies = {}; expected = None
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos = z.infolist()
            need(len(infos) == 74 and len({i.filename for i in infos}) == 74 and not z.comment,
                 'All 74 original unique source members')
            total = 0
            for item in infos:
                work(); name = item.filename; p = PurePosixPath(name)
                need(str(p) == name and not p.is_absolute() and '..' not in p.parts
                     and '\\' not in name and not item.is_dir() and not item.flag_bits & 1
                     and stat.S_ISREG(item.external_attr >> 16), 'Safe regular source-only member')
                body = z.read(item); total += len(body)
                need(len(body) == item.file_size and len(body) <= 2 << 20 and total <= 8 << 20,
                     'Complete member CRC/EOF and finite byte bounds')
                bodies[name] = body
            need(pin(bodies['SOURCE_MANIFEST.json']) == MF, 'Whole original manifest')
            expected = json.loads(bodies['SOURCE_MANIFEST.json'])['files']
            need(set(expected) == set(bodies) - {'SOURCE_MANIFEST.json'} and len(expected) == 73,
                 'All and only declared original payloads')
            for name, wanted in expected.items():
                need(pin(bodies[name]) == wanted, 'Every original source identity')
        need(ROOT.parent.resolve(strict=True) == ROOT.parent and not ROOT.exists(),
             'Exact existing desktop task parent and new namespace')
        ROOT.mkdir(mode=0o700); created = True; syncdir(ROOT.parent)
        SOURCE.mkdir(mode=0o700); syncdir(ROOT)
        ast_count = 0
        for name in sorted(bodies):
            work(); dest = SOURCE / name
            for directory in reversed(dest.parent.parents):
                if directory != SOURCE and SOURCE not in directory.parents:
                    continue
                if not directory.exists():
                    directory.mkdir(mode=0o700); syncdir(directory.parent)
            if not dest.parent.exists():
                dest.parent.mkdir(mode=0o700); syncdir(dest.parent.parent)
            body = bodies[name]; row = put(dest, body, 0o444)
            if name.endswith('.py'):
                tree = ast.parse(body, filename=str(dest))
                compile(tree, str(dest), 'exec', dont_inherit=True)
                ast_count += 1
            completed.append({'name': name, **row})
        need(ast_count == 33, 'All actual-host Python AST/compile-only checks; no imports')
        for row in completed:
            work(); path = SOURCE / row['name']
            need(path.is_file() and not path.is_symlink() and pin(path.read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')},
                 'Full original source after readback')
        need({p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file()} == set(bodies),
             'Complete new source namespace, no unmanifested additions')
        ok = True
    except BaseException as exc:
        ok = False
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        close(); guard()
        report = {'schema': 'ndu.lazy-selected-branch.typed-state.source-installation.v1r1',
                  'passed': ok and error is None, 'error': error, 'source_root': str(SOURCE),
                  'source_manifest': MF, 'source_archive': ZIP, 'completed': completed,
                  'candidate_calls': 0, 'H_calls_from_installer': 0, 'automatic_retry': False,
                  'elapsed_seconds': time.monotonic() - began}
        if created:
            put(ROOT / 'SOURCE_INSTALLATION_RESULT.json', encoded(report), 0o600)
        guard()
        print(encoded({'passed': report['passed'], 'source_root': str(SOURCE),
                       'result': pin(encoded(report)), 'candidate_calls': 0}).decode(), end='', flush=True)
        guard(); os._exit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
