"""Materialize three reviewed sources from exact shared source and lossless bytes."""
import ast
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import warnings

START = time.monotonic()
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-w-three-sources-29c21622-v1')
BASE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-gc-same-point-29c21622-v1r1/source_package')
BASE_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
XZ_SHA = 'a1844cfe32c989974375e3fc02d7cbf52dbad2ba7851b45a36500b5300dd6340'
RAW_SHA = 'd8dae016b6fd2284a20b8a44157664ff2acade045d4838b46af7a93306365d7f'
COUNTS = [(590, 265), (640, 292), (662, 296)]
CLOSING = False
EXPIRED = False
DEADLINE = START + 180


def need(condition, message):
    if not condition:
        raise ValueError(message)


def alarm(*unused):
    global CLOSING, EXPIRED, DEADLINE
    if CLOSING:
        os._exit(124)
    EXPIRED = True
    CLOSING = True
    DEADLINE = min(START + 240, time.monotonic() + 60)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    raise TimeoutError('Source materialization work deadline')


def check():
    if time.monotonic() >= DEADLINE:
        alarm()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def safe(path):
    need(path.is_absolute() and path.resolve() == path and not any(p.is_symlink() for p in (path, *path.parents)), 'Canonical task-owned source path')


def whole(path):
    check(); safe(path)
    with path.open('rb') as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 16 << 20, 'Regular bounded complete source')
        raw = f.read((16 << 20) + 1); after = os.fstat(f.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(token(before) == token(after) == token(path.lstat()) and len(raw) == before.st_size, 'Whole unchanged source EOF')
    return raw


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(path):
    check(); safe(path)
    if path.exists():
        need(path.is_dir() and path.stat().st_uid == os.geteuid(), 'Owned existing directory')
    else:
        path.mkdir(mode=0o700); sync(path.parent)


def create(path, raw, readonly=True):
    check(); safe(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444 if readonly else 0o600)
    try:
        offset = 0
        while offset < len(raw):
            check(); n = os.write(fd, raw[offset:offset + 65536]); need(n > 0, 'Source write progress'); offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent); need(whole(path) == raw, 'Complete created source bytes')


def inventory(base, manifest):
    rows = {}
    for name, wanted in manifest.items():
        path = PurePosixPath(name)
        need(not path.is_absolute() and '..' not in path.parts and str(path) == name and '\\' not in name, 'Exact safe source member name')
        got = pin(whole(base / name)); need(got == wanted, 'Whole source member identity: ' + name); rows[name] = got
    return rows


def main():
    global CLOSING, DEADLINE
    os.umask(0o077)
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    claimed = False
    result = {'schema': 'ndu.three-shared-W.source-install.actual.v1', 'passed': False, 'packages': [], 'scientific_calls': 0, 'candidate_calls': 0}
    try:
        encoded = sys.stdin.buffer.read((1 << 20) + 1)
        need(len(encoded) == 772364, 'Complete fixed lossless stdin')
        compressed = base64.b64decode(encoded, validate=True)
        need(pin(compressed) == {'bytes': 579272, 'sha256': XZ_SHA}, 'Exact compressed source pool')
        decoder = lzma.LZMADecompressor(memlimit=128 << 20)
        raw = decoder.decompress(compressed, max_length=8 << 20)
        need(decoder.eof and not decoder.unused_data and pin(raw) == {'bytes': 4333246, 'sha256': RAW_SHA}, 'Exact bounded complete source pool')
        data = json.loads(raw)
        need(data['schema'] == 'ndu.three-shared-W.source-only-materialization.v1' and data['samepoint_source'] == str(BASE) and data['samepoint_manifest_sha256'] == BASE_SHA, 'Fixed unchanged existing science source')
        safe(ROOT); need(not ROOT.exists(), 'Independent create-only installation evidence'); mkdir(ROOT); claimed = True
        create(ROOT / 'SOURCE_POOL.original.json.xz', compressed)
        base_mf_raw = whole(BASE / 'SOURCE_MANIFEST.json')
        need(pin(base_mf_raw)['sha256'] == BASE_SHA, 'Actual base source identity')
        base_mf = json.loads(base_mf_raw)['files']; base_mf['SOURCE_MANIFEST.json'] = pin(base_mf_raw)
        base_before = inventory(BASE, base_mf)
        pool = {key: base64.b64decode(value, validate=True) for key, value in data['pool_base64'].items()}
        need(len(pool) == 177 and all(pin(value)['sha256'] == key for key, value in pool.items()), 'All and only exact shared pool payloads')
        need(len(data['packages']) == 3, 'Exactly three predeclared source packages')
        for number, package in enumerate(data['packages']):
            dest = Path(package['destination']); source = dest / 'source_package'; safe(dest)
            need(dest.parent == ROOT.parent and dest.name.startswith('ndu-shared-projection-') and not source.exists(), 'Only a new declared source root')
            mkdir(dest); mkdir(source)
            mfraw = pool[package['manifest_sha256']]
            need(pin(mfraw) == {'bytes': package['manifest_bytes'], 'sha256': package['manifest_sha256']}, 'Complete new source manifest')
            wanted = json.loads(mfraw)['files']; wanted['SOURCE_MANIFEST.json'] = pin(mfraw)
            compiled = []
            for name, identity in sorted(wanted.items()):
                rel = PurePosixPath(name)
                need(not rel.is_absolute() and '..' not in rel.parts and str(rel) == name and '\\' not in name, 'Safe exact destination member')
                if name.startswith('dependencies/same_point/'):
                    old_name = name[len('dependencies/same_point/'):]
                    need(base_before[old_name] == identity, 'No reconstruction or modification of inherited science')
                    body = whole(BASE / old_name)
                else:
                    body = pool[identity['sha256']]
                need(pin(body) == identity, 'Complete source bytes before materialization')
                target = source / name
                for parent in reversed(target.parent.relative_to(source).parents):
                    if str(parent) != '.': mkdir(source / parent)
                mkdir(target.parent); create(target, body)
                if name.endswith('.py'):
                    with warnings.catch_warnings(record=True) as warnings_seen:
                        warnings.simplefilter('always'); tree = ast.parse(body, filename=name); compile(tree, name, 'exec', dont_inherit=True)
                    need(not warnings_seen, 'Target interpreter compile-only warnings'); compiled.append(name)
            after = inventory(source, wanted)
            actual = {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
            need(actual == set(wanted) and not any(p.is_symlink() for p in source.rglob('*')), 'Exact complete installed namespace')
            need((len(after), len(compiled)) == COUNTS[number], 'Fixed complete file and compile-only counts')
            create(ROOT / ('PACKAGE_%d_INVENTORY.json' % number), canonical(after))
            result['packages'].append({'source_root': str(source), 'source_manifest': pin(mfraw), 'files': len(after), 'ast_without_execution': len(compiled), 'samepoint_files_copied_without_modification': 505, 'whole_before_after_equal': True})
        need(inventory(BASE, base_mf) == base_before, 'Original live point source remains unchanged')
        result.update(passed=True, base_source_before_after_equal=True, python=sys.version, elapsed_seconds=time.monotonic() - START)
    except BaseException as exc:
        result['passed'] = False
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    if not CLOSING:
        CLOSING = True; DEADLINE = min(START + 240, time.monotonic() + 60)
        signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    result['passed'] = result['passed'] and not EXPIRED and not result.get('error')
    check(); body = canonical(result)
    if claimed:
        create(ROOT / 'RESULT.json', body)
    print(json.dumps({'passed': result['passed'], 'result': {'path': str(ROOT / 'RESULT.json'), **pin(body)}, 'scientific_calls': 0, 'candidate_calls': 0}, sort_keys=True), flush=True)
    check(); os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
