"""Create-only installation of three frozen V6 consumers; no imports of them."""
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
TASKS = Path('/home/qian-qi/HeptaRuntimeTasks')
ROOT = TASKS / 'ndu-shared-w-three-sources-29c21622-v6-install-r1'
BASE = TASKS / 'ndu-encoder-gc-same-point-29c21622-v1r1/source_package'
BASE_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
REPLAY = TASKS / 'ndu-desktop-projection-29c21622-v6/source'
REPLAY_SHA = '3e7cd4b459033deaa4e36bbb0fe4515db5c2812b175ae1559b289a74458a0553'
BASE_SIDECARS = {
    'provenance/same_point_v1/.hepta-lock-500ce305e9983e6ef31ff1d8': {
        'bytes': 0, 'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
    'provenance/same_point_v1/.hepta-upload-43a6521d6cd9b84c3c1d49bce0c4aa3e72a297df2d3ccb14e066514158f7f36d.json': {
        'bytes': 383, 'sha256': '72b780e2813cc97383d7fd53d543095babe1cca68cbf17f48621eb56b10302d0'},
}
XZ_BYTES = 615464
XZ_SHA = '742b71254585f6e5255901ff7c791ec5155a2a56b3f340245b944f418e310cb7'
RAW_BYTES = 5499349
RAW_SHA = '549d49c86e50ed63cf869db75412f33839cd94768328fbd1fbab881ebf7b387e'
STDIN_BYTES = 820620
PACKAGES = (
    ('ndu-shared-projection-endpoint-29c21622-v1r4', 'e553973c4e9a709951cdf78c0a3d0ebf759ec36da7ba30331f16201164d68c89', 146948, 661, 293),
    ('ndu-shared-projection-jpriority-29c21622-v1r2', 'c5553365f1729a9258c71330e3a0d35027c75d36849156cb47e02e81aa89d076', 156210, 711, 320),
    ('ndu-shared-projection-ndu-only-29c21622-v1r1', 'd7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e', 159756, 733, 324),
)
CLOSING = False
EXPIRED = False
DEADLINE = START + 180


def need(condition, message):
    if not condition:
        raise ValueError(message)


def closing():
    global CLOSING, DEADLINE
    if not CLOSING:
        CLOSING = True
        DEADLINE = min(START + 240, time.monotonic() + 60)
        signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))


def alarm(*unused):
    global EXPIRED
    if CLOSING:
        os._exit(124)
    EXPIRED = True
    closing()
    raise TimeoutError('Source materialization work deadline; closing already armed')


def check():
    if time.monotonic() >= DEADLINE:
        alarm()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def relative(name):
    p = PurePosixPath(name)
    need(type(name) is str and not p.is_absolute() and p.parts and '..' not in p.parts
         and str(p) == name and '\\' not in name, 'Exact safe member name')
    return p


def safe(path):
    need(path.is_absolute() and path.resolve() == path
         and not any(p.is_symlink() for p in (path, *path.parents)), 'Canonical source path without symlinks')


def token(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def whole(path, expected=None, original_token=None):
    check(); safe(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and before.st_size <= 16 << 20,
             'Owned regular single-link bounded source')
        if original_token is not None:
            need(token(before) == tuple(original_token), 'Source metadata unchanged since initial inventory')
        chunks = []; size = 0
        while True:
            check(); block = os.read(fd, 65536)
            if not block:
                break
            chunks.append(block); size += len(block)
            need(size <= before.st_size, 'Source size remained bounded')
        after = os.fstat(fd)
    finally:
        os.close(fd)
    need(token(before) == token(after) == token(path.lstat()) and size == before.st_size,
         'Complete source EOF and before/after path metadata')
    body = b''.join(chunks)
    if expected is not None:
        need(pin(body) == expected, 'Complete source bytes/SHA: ' + str(path))
    return body, token(after)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(path):
    check(); safe(path)
    if path.exists():
        info = path.lstat()
        need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid(), 'Owned directory')
    else:
        path.mkdir(mode=0o700); sync(path.parent)


def create(path, raw):
    check(); safe(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
    try:
        offset = 0
        while offset < len(raw):
            check(); n = os.write(fd, raw[offset:offset + 65536])
            need(n > 0, 'Source write progress'); offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent)
    need(whole(path)[0] == raw, 'Complete created source readback')


def inventory(root, expected, sidecars=None):
    sidecars = {} if sidecars is None else sidecars
    need(not (set(expected) & set(sidecars)), 'Transport sidecars cannot replace source members')
    complete = dict(expected); complete.update(sidecars)
    rows = {}
    for name, wanted in sorted(complete.items()):
        relative(name)
        body, meta = whole(root / name, wanted)
        rows[name] = {'content': pin(body), 'metadata': meta}
    observed = set()
    stack = [root]
    while stack:
        check(); parent = stack.pop()
        with os.scandir(parent) as entries:
            for entry in entries:
                check(); s = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):
                    stack.append(Path(entry.path))
                else:
                    need(stat.S_ISREG(s.st_mode), 'No symlink or special source entry')
                    observed.add(Path(entry.path).relative_to(root).as_posix())
    need(observed == set(complete), 'All frozen source files plus only the exact declared transport sidecars')
    return rows


def source(root, sha, count, sidecars=None):
    raw, meta = whole(root / 'SOURCE_MANIFEST.json')
    need(pin(raw)['sha256'] == sha, 'Fixed pre-existing whole source manifest')
    members = dict(json.loads(raw)['files']); members['SOURCE_MANIFEST.json'] = pin(raw)
    need(len(members) == count, 'Fixed whole source count')
    before = inventory(root, members, sidecars)
    need(before['SOURCE_MANIFEST.json']['metadata'] == meta, 'Manifest inventory identity')
    return members, before


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    claimed = False
    result = {'schema': 'ndu.three-shared-W.source-install.actual.v6r1', 'passed': False,
              'packages': [], 'scientific_calls': 0, 'candidate_calls': 0,
              'metadata_token_excludes_read_atime_only': True}
    try:
        encoded = sys.stdin.buffer.read((1 << 20) + 1)
        need(len(encoded) == STDIN_BYTES, 'Exact bounded formal stdin')
        compressed = base64.b64decode(encoded, validate=True)
        need(pin(compressed) == {'bytes': XZ_BYTES, 'sha256': XZ_SHA}, 'Complete compressed source pool')
        decoder = lzma.LZMADecompressor(memlimit=128 << 20)
        raw = decoder.decompress(compressed, max_length=(8 << 20) + 1)
        need(decoder.eof and not decoder.unused_data
             and pin(raw) == {'bytes': RAW_BYTES, 'sha256': RAW_SHA}, 'Bounded exact source pool EOF')
        data = json.loads(raw)
        need(data['schema'] == 'ndu.three-shared-W.source-only-materialization.v6'
             and data['samepoint_source'] == str(BASE) and data['samepoint_manifest_sha256'] == BASE_SHA
             and data['replay_source'] == str(REPLAY) and data['replay_manifest_sha256'] == REPLAY_SHA,
             'Two unchanged existing source roots')
        safe(ROOT); need(not ROOT.exists(), 'Independent create-only installation evidence')
        mkdir(ROOT); claimed = True; create(ROOT / 'SOURCE_POOL.original.json.xz', compressed)
        base_members, base_before = source(BASE, BASE_SHA, 505, BASE_SIDECARS)
        replay_members, replay_before = source(REPLAY, REPLAY_SHA, 59)
        create(ROOT / 'SAMEPOINT_BEFORE.json', canonical(base_before))
        create(ROOT / 'REPLAY_BEFORE.json', canonical(replay_before))
        for number, (name, wanted) in enumerate(BASE_SIDECARS.items()):
            body, _ = whole(BASE / name, wanted, base_before[name]['metadata'])
            create(ROOT / ('BASE_SIDECAR_%d.before.original' % number), body)
        result['exact_transport_sidecars'] = {'source': str(BASE), 'files': BASE_SIDECARS,
            'sidecars_copied_to_scientific_targets': 0, 'generic_hepta_name_exemption': False}
        pool = {k: base64.b64decode(v, validate=True) for k, v in data['pool_base64'].items()}
        need(len(pool) == 219 and sum(map(len, pool.values())) == 4111693
             and all(pin(v)['sha256'] == k for k, v in pool.items()), 'Complete finite unique source pool')
        need(len(data['packages']) == len(PACKAGES), 'Three predeclared packages')
        for number, (package, fixed) in enumerate(zip(data['packages'], PACKAGES)):
            name, mfsha, mfbytes, count, astcount = fixed
            dest = TASKS / name; target_root = dest / 'source_package'
            need(package['destination'] == str(dest) and package['manifest_sha256'] == mfsha
                 and package['manifest_bytes'] == mfbytes and not target_root.exists(),
                 'Exact new frozen source destination and manifest')
            mkdir(dest); mkdir(target_root)
            mfraw = pool[mfsha]; need(pin(mfraw) == {'bytes': mfbytes, 'sha256': mfsha}, 'Manifest bytes')
            wanted = dict(json.loads(mfraw)['files']); wanted['SOURCE_MANIFEST.json'] = pin(mfraw)
            need(len(wanted) == count, 'Complete target member count')
            compiled = []; copied = {'samepoint': 0, 'replay': 0, 'pool': 0}
            for member, identity in sorted(wanted.items()):
                relative(member)
                if member.startswith('dependencies/same_point/'):
                    rel = member[len('dependencies/same_point/'):]
                    need(base_members[rel] == identity, 'Original samepoint member exactly inherited')
                    body, _ = whole(BASE / rel, identity, base_before[rel]['metadata']); copied['samepoint'] += 1
                elif member.startswith('dependencies/replay_v6/'):
                    rel = member[len('dependencies/replay_v6/'):]
                    need(replay_members[rel] == identity, 'Original V6 member exactly inherited')
                    body, _ = whole(REPLAY / rel, identity, replay_before[rel]['metadata']); copied['replay'] += 1
                else:
                    body = pool[identity['sha256']]; copied['pool'] += 1
                need(pin(body) == identity, 'Full bytes before materialization')
                target = target_root / member
                for parent in reversed(target.parent.relative_to(target_root).parents):
                    if str(parent) != '.': mkdir(target_root / parent)
                mkdir(target.parent); create(target, body)
                if member.endswith('.py'):
                    with warnings.catch_warnings(record=True) as seen:
                        warnings.simplefilter('always'); tree = ast.parse(body, filename=member)
                        compile(tree, member, 'exec', dont_inherit=True)
                    need(not seen, 'Target interpreter AST/compile warnings'); compiled.append(member)
            final = inventory(target_root, wanted)
            need(len(compiled) == astcount and copied['samepoint'] == 505 and copied['replay'] == 59,
                 'Complete fixed compile and copy counts')
            create(ROOT / ('PACKAGE_%d_INVENTORY.json' % number), canonical(final))
            result['packages'].append({'source_root': str(target_root), 'source_manifest': pin(mfraw),
                'files': count, 'ast_without_execution': len(compiled), 'copies': copied,
                'all_bytes_and_metadata_read_back': True})
        base_after = inventory(BASE, base_members, BASE_SIDECARS); replay_after = inventory(REPLAY, replay_members)
        create(ROOT / 'SAMEPOINT_AFTER.json', canonical(base_after))
        create(ROOT / 'REPLAY_AFTER.json', canonical(replay_after))
        for number, (name, wanted) in enumerate(BASE_SIDECARS.items()):
            body, _ = whole(BASE / name, wanted, base_after[name]['metadata'])
            create(ROOT / ('BASE_SIDECAR_%d.after.original' % number), body)
        need(base_after == base_before and replay_after == replay_before,
             'Both original sources preserved in full content and metadata')
        result.update(passed=True, originals_before_after_equal=True, python=sys.version,
                      elapsed_seconds=time.monotonic() - START)
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    closing()
    result['passed'] = result['passed'] and not EXPIRED and not result.get('error')
    check(); body = canonical(result)
    if claimed: create(ROOT / 'RESULT.json', body)
    check(); print(json.dumps({'passed': result['passed'], 'result': {'path': str(ROOT / 'RESULT.json'), **pin(body)},
                              'scientific_calls': 0, 'candidate_calls': 0}, sort_keys=True), flush=True)
    check(); os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
