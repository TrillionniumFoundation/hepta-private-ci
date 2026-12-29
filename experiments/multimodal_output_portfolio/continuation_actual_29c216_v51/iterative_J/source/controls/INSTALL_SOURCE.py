"""Create-only exact source copy plus bounded inline new bytes; no imports/tests."""
from pathlib import Path, PurePosixPath
import argparse
import ast
import base64
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import traceback
import warnings

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-v1')
PARENT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-projection-ndu-only-29c21622-v1r1/source_package')
PARENT_SHA = 'd7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e'
PREFIX = 'dependencies/accepted_parent/'
PACKET_CAP, FILE_CAP, WHOLE_CAP = 1 << 20, 16 << 20, 32 << 20
WORK, CLOSE, TOTAL = 300, 60, 360


def encoded(v): return (json.dumps(v, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')
def pin(b): return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def parse(b):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out: raise ValueError('Duplicate metadata key')
            out[k] = v
        return out
    return json.loads(b, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def relative(name):
    p = PurePosixPath(name)
    if (type(name) is not str or not name or '\\' in name or p.is_absolute()
            or str(p) != name or any(x in ('.', '..', '') for x in p.parts)):
        raise ValueError('Canonical source-relative name')
    return name


def token(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read(path, maximum=FILE_CAP):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path: raise ValueError('No source symlink')
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or first.st_nlink != 1 or not 0 <= first.st_size <= maximum:
            raise ValueError('Bounded regular single-link source')
        chunks = []
        while True:
            b = os.read(fd, min(1 << 20, maximum + 1 - sum(map(len, chunks))))
            if not b: break
            chunks.append(b)
            if sum(map(len, chunks)) > maximum: raise ValueError('Whole source cap')
        raw = b''.join(chunks); last = os.fstat(fd)
    finally: os.close(fd)
    if len(raw) != first.st_size or token(first) != token(last): raise ValueError('Source changed during read')
    return raw, token(first)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def directory(path):
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_dir(): raise ValueError('No aliased output directory')
        return
    directory(path.parent); path.mkdir(mode=0o700); sync(path); sync(path.parent)


def write(path, raw):
    if type(raw) is not bytes or len(raw) > FILE_CAP: raise ValueError('Complete bounded source bytes')
    directory(path.parent)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW, 0o444)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if n <= 0: raise OSError('Short source write')
            view = view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    sync(path.parent)
    again, metadata = read(path)
    if again != raw: raise ValueError('Complete installed bytes differ')
    return {'pin': pin(again), 'stat': metadata}


def inventory(root, expected):
    if root.resolve(strict=True) != root: raise ValueError('No source-root alias')
    paths = list(root.rglob('*'))
    if any(p.is_symlink() for p in paths): raise ValueError('No symlink in source closure')
    actual = {p.relative_to(root).as_posix() for p in paths if not p.is_dir()}
    if actual != set(expected): raise ValueError('All and only the frozen source files; no broad sidecar ignore')
    result = {}; total = 0
    for name, wanted in sorted(expected.items()):
        raw, metadata = read(root / relative(name)); total += len(raw)
        if total > WHOLE_CAP or pin(raw) != wanted: raise ValueError('Exact whole source closure')
        result[name] = {'pin': pin(raw), 'stat': metadata}
    return result


def main():
    started = time.monotonic(); close_at = None
    def hard(*unused): os._exit(124)
    def closing():
        nonlocal close_at
        if close_at is None: close_at = min(started + TOTAL, time.monotonic() + CLOSE)
        signal.signal(signal.SIGALRM, hard)
        signal.signal(signal.SIGXCPU, hard)
        left = close_at - time.monotonic()
        if left <= 0: hard()
        signal.setitimer(signal.ITIMER_REAL, left)
    def expired(*unused):
        closing()
        raise RuntimeError('Source installation work deadline')
    signal.signal(signal.SIGALRM, expired); signal.setitimer(signal.ITIMER_REAL, WORK)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (240, 300))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser(); parser.add_argument('--packet-sha', required=True)
    args = parser.parse_args(); error = None; copied = {}; full = None; ast_rows = []; created = False
    try:
        raw = sys.stdin.buffer.read(PACKET_CAP + 1)
        if len(raw) > PACKET_CAP or pin(raw)['sha256'] != args.packet_sha:
            raise ValueError('Complete bounded source packet')
        packet = parse(raw)
        if set(packet) != {'schema', 'parent_manifest', 'manifest_base64', 'inline_base64'}:
            raise ValueError('Exact installation packet schema')
        if packet['schema'] != 'ndu.iterative-J.source-install-packet.v1': raise ValueError('Source-only packet')
        mf_raw = base64.b64decode(packet['manifest_base64'], validate=True); mf = parse(mf_raw)
        parent_raw, _ = read(PARENT / 'SOURCE_MANIFEST.json')
        if pin(parent_raw)['sha256'] != PARENT_SHA or pin(parent_raw) != packet['parent_manifest']:
            raise ValueError('Existing actual accepted-parent source manifest')
        parent = parse(parent_raw); required = dict(parent['files'], **{'SOURCE_MANIFEST.json': pin(parent_raw)})
        before = inventory(PARENT, required)
        inherited = {PREFIX + name: item for name, item in required.items()}
        if {k: v for k, v in mf['files'].items() if k.startswith(PREFIX)} != inherited:
            raise ValueError('Complete parent is inherited byte-for-byte, including its manifest')
        inline = packet['inline_base64']
        if set(inline) != set(mf['files']) - set(inherited): raise ValueError('Exactly the remaining new files')
        if ROOT.exists() or ROOT.is_symlink(): raise FileExistsError('New installation namespace only')
        directory(ROOT); created = True; target = ROOT / 'source_package'; directory(target)
        full = dict(mf['files'], **{'SOURCE_MANIFEST.json': pin(mf_raw)})
        for name, wanted in sorted(full.items()):
            relative(name)
            if name == 'SOURCE_MANIFEST.json': body = mf_raw
            elif name.startswith(PREFIX):
                body, metadata = read(PARENT / name[len(PREFIX):])
                if metadata != before[name[len(PREFIX):]]['stat']: raise ValueError('Parent metadata changed before copy')
            else: body = base64.b64decode(inline[name], validate=True)
            if pin(body) != wanted: raise ValueError('Full intended source bytes')
            copied[name] = write(target / name, body)
            if name.endswith('.py'):
                with warnings.catch_warnings(record=True) as seen:
                    warnings.simplefilter('always')
                    tree = ast.parse(body, filename=name); compile(tree, name, 'exec')
                ast_rows.append({'path': name, 'warnings': [str(x.message) for x in seen]})
        after = inventory(PARENT, required)
        if after != before: raise ValueError('Parent complete words and metadata changed')
        installed = inventory(target, full)
        if installed != copied: raise ValueError('Installed complete closure or metadata changed')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    closing()
    result = {'schema': 'ndu.iterative-J.source-install-result.v1', 'passed': error is None,
        'error': error, 'source_manifest': None if full is None else full['SOURCE_MANIFEST.json'],
        'complete_files': copied, 'AST_only': ast_rows, 'parent_source_modified': False,
        'candidate_imports_or_calls': 0, 'automatic_retry': False,
        'deadline_preserves_only_existing_durable_prefix': True}
    if created:
        try: write(ROOT / 'INSTALL_RESULT.json', encoded(result))
        except BaseException as exc:
            result['passed'] = False
            result['preservation_error'] = repr(exc)
    print(json.dumps({'passed': result['passed'], 'error': error, 'files': len(copied),
        'AST': len(ast_rows), 'preservation_error': result.get('preservation_error'),
        'result': str(ROOT / 'INSTALL_RESULT.json') if created else None}, sort_keys=True), flush=True)
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__': main()
