"""Create-only source relocation with file fsync and bounded directory sealing.

Copies only the exact already-installed b60f source closure. Numerical modules,
models, virtual environments and prior outputs are never imported or moved.
"""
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

ROOT = Path('/data/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-data-v1')
ORIGIN = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-v1/source_package')
ORIGIN_MANIFEST = {'bytes': 188011, 'sha256': 'b60f618621feca5e2917fe5b393478d5a3de390426948ea01a06db9d19bb2553'}
PARENT_SHA = 'd7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e'
TARGET_MANIFEST = {'bytes': 188011, 'sha256': '20e1432b7cacb63d38556d765a499e060029b5055ff590e0df0f79a86cf69775'}
CHANGED = ('source/iw_contract.py', 'templates/BINDING.template.json', 'templates/NORMAL_REQUEST.template.json')
PACKET_CAP, FILE_CAP, WHOLE_CAP = 1 << 20, 16 << 20, 32 << 20
WORK, CLOSE, TOTAL = 300, 60, 360
MAX_TREE_ENTRIES = 5000
EXPECTED_FILES, EXPECTED_AST = 783, 342
sys.dont_write_bytecode = True


def encoded(v): return (json.dumps(v, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')
def pin(b): return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
def need(v, label):
    if not v: raise ValueError(label)


def parse(b):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'No duplicate metadata key'); out[k] = v
        return out
    return json.loads(b, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def relative(name):
    need(type(name) is str and name, 'Source relative string')
    p = PurePosixPath(name)
    need(not p.is_absolute() and str(p) == name and '\\' not in name
         and all(x not in ('.', '..', '') for x in p.parts), 'Canonical source-relative member')
    return name


def token(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read(path, guard, maximum=FILE_CAP):
    guard(); path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, 'Exact source path, no symlink')
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and 0 <= first.st_size <= maximum, 'Bounded regular single-link source')
        chunks = []; size = 0
        while True:
            guard(); b = os.read(fd, min(1 << 20, maximum + 1 - size))
            if not b: break
            chunks.append(b); size += len(b)
            need(size <= maximum, 'Complete file cap with an EOF read')
        raw = b''.join(chunks); last = os.fstat(fd)
        need(size == first.st_size and token(first) == token(last), 'Full fd identity and EOF')
    finally: os.close(fd)
    need(token(path.lstat()) == token(first), 'Path still names the exact read inode')
    guard(); return raw, token(first)


def inventory(root, expected, guard):
    guard(); need(root.resolve(strict=True) == root and root.is_dir(), 'Canonical complete source root')
    seen = set(); stack = [root]; total_entries = 0
    while stack:
        guard(); directory = stack.pop()
        with os.scandir(directory) as iterator:
            rows = list(iterator)
        total_entries += len(rows)
        need(total_entries <= MAX_TREE_ENTRIES, 'Bounded complete source tree')
        for item in rows:
            guard(); s = item.stat(follow_symlinks=False); path = Path(item.path)
            if stat.S_ISDIR(s.st_mode): stack.append(path)
            else:
                need(stat.S_ISREG(s.st_mode), 'Only regular source files and real directories')
                seen.add(relative(path.relative_to(root).as_posix()))
    need(seen == set(expected), 'All and only the declared source closure, no ignored sidecars')
    result = {}; total = 0
    for name, wanted in sorted(expected.items()):
        raw, metadata = read(root / relative(name), guard); total += len(raw)
        need(total <= WHOLE_CAP and pin(raw) == wanted, 'Full complete source bytes and identity')
        result[name] = {'pin': wanted, 'stat': metadata}
    return result


def directory(path, dirty, guard):
    guard(); path = Path(path)
    need(path == ROOT or ROOT in path.parents, 'Only the new namespace may gain directories')
    if path.exists() or path.is_symlink():
        need(path.resolve(strict=True) == path and path.is_dir() and not path.is_symlink(),
             'Existing parent is a real directory')
        return
    if path.parent != ROOT.parent: directory(path.parent, dirty, guard)
    else:
        need(path.parent.resolve(strict=True) == path.parent and path.parent.is_dir(),
             'Root observed existing /data task parent; never invent an ancestor')
    path.mkdir(mode=0o700); dirty.update((path, path.parent))
    need(len(dirty) <= MAX_TREE_ENTRIES, 'Finite directory closure')


def write(path, raw, dirty, guard):
    guard(); need(type(raw) is bytes and len(raw) <= FILE_CAP, 'Whole bounded output')
    directory(path.parent, dirty, guard)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW, 0o444)
    try:
        view = memoryview(raw)
        while view:
            guard(); n = os.write(fd, view)
            need(n > 0, 'Complete source write'); view = view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    dirty.add(path.parent)
    again, metadata = read(path, guard)
    need(again == raw, 'Complete original installed file readback')
    return {'pin': pin(again), 'stat': metadata}


def sync_directories(dirty, guard, synchronized):
    # Directory entries close deepest-first. A directory is visited once per
    # actual mutation batch, never once for each unchanged sibling source file.
    for path in sorted(tuple(dirty), key=lambda p: (-len(p.parts), str(p))):
        guard()
        need(path == ROOT.parent or path == ROOT or ROOT in path.parents,
             'Only the new namespace and its exact observed parent are synced')
        need(path.resolve(strict=True) == path, 'No substituted directory during sealing')
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            before = os.fstat(fd); os.fsync(fd); after = os.fstat(fd)
            need((before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_gid) ==
                 (after.st_dev, after.st_ino, after.st_mode, after.st_uid, after.st_gid),
                 'Same directory identity before and after fsync')
        finally: os.close(fd)
        observed = path.lstat()
        need((observed.st_dev, observed.st_ino, observed.st_mode, observed.st_uid, observed.st_gid) ==
             (before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_gid),
             'The synced directory still has the same path identity')
        synchronized.append({'path': str(path), 'dev': before.st_dev, 'inode': before.st_ino,
                             'mode': before.st_mode, 'uid': before.st_uid, 'gid': before.st_gid})
        dirty.remove(path)


def main():
    start = time.monotonic(); end = None; expired = False
    def hard(*unused): os._exit(124)
    def close():
        nonlocal end
        if end is None: end = min(start + TOTAL, time.monotonic() + CLOSE)
        signal.signal(signal.SIGALRM, hard); signal.signal(signal.SIGXCPU, hard)
        left = end - time.monotonic()
        if left <= 0: hard()
        signal.setitimer(signal.ITIMER_REAL, left)
    def timeout(*unused):
        nonlocal expired
        expired = True; close()
        raise RuntimeError('Source relocation work expired; original closing already armed')
    def work():
        if expired or end is not None or time.monotonic() >= start + WORK: timeout()
    def closing_guard():
        if end is None or time.monotonic() >= end: hard()
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, WORK)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (240, 300))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser(); parser.add_argument('--packet-sha', required=True)
    args = parser.parse_args()
    created = False; dirty = set(); synced = []; copied = {}; ast_rows = []; before = after = installed = None
    error = None; preservation_errors = []; full = None
    try:
        raw = sys.stdin.buffer.read(PACKET_CAP + 1)
        need(len(raw) <= PACKET_CAP and pin(raw)['sha256'] == args.packet_sha, 'Whole formal source packet')
        packet = parse(raw)
        need(set(packet) == {'schema', 'origin_manifest', 'manifest_base64', 'inline_base64'}
             and packet['schema'] == 'ndu.iterative-J.data-source-install-packet.v1'
             and packet['origin_manifest'] == ORIGIN_MANIFEST, 'Declared source-only relocation packet')
        mf_raw = base64.b64decode(packet['manifest_base64'], validate=True)
        need(pin(mf_raw) == TARGET_MANIFEST, 'Frozen new source manifest')
        mf = parse(mf_raw); old_raw, _ = read(ORIGIN / 'SOURCE_MANIFEST.json', work)
        need(pin(old_raw) == ORIGIN_MANIFEST, 'Exact real installed b60f source')
        old = parse(old_raw); required = dict(old['files'], **{'SOURCE_MANIFEST.json': ORIGIN_MANIFEST})
        need(len(required) == EXPECTED_FILES and set(mf['files']) == set(old['files']),
             'Complete same783 source members; no hidden added or removed dependency')
        changed = {k for k in mf['files'] if mf['files'][k] != old['files'][k]}
        need(changed == set(CHANGED) and set(packet['inline_base64']) == changed,
             'Exactly contract location and two location templates change')
        need(old['files']['dependencies/accepted_parent/SOURCE_MANIFEST.json']['sha256'] == PARENT_SHA,
             'Original accepted d7 numerical parent stays exact')
        before = inventory(ORIGIN, required, work)
        need(ROOT.parent.resolve(strict=True) == ROOT.parent and ROOT.parent.is_dir()
             and not ROOT.exists() and not ROOT.is_symlink(), 'Existing actual /data parent and new namespace')
        directory(ROOT, dirty, work); created = True
        target = ROOT / 'source_package'; directory(target, dirty, work)
        full = dict(mf['files'], **{'SOURCE_MANIFEST.json': TARGET_MANIFEST})
        for name, wanted in sorted(full.items()):
            work(); relative(name)
            if name == 'SOURCE_MANIFEST.json': body = mf_raw
            elif name in changed: body = base64.b64decode(packet['inline_base64'][name], validate=True)
            else:
                body, metadata = read(ORIGIN / name, work)
                need(metadata == before[name]['stat'], 'Full original copy source stable before this write')
            need(pin(body) == wanted, 'Exact intended source bytes')
            copied[name] = write(target / name, body, dirty, work)
            if name.endswith('.py'):
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter('always'); tree = ast.parse(body, filename=name)
                    compile(tree, name, 'exec', dont_inherit=True)
                ast_rows.append({'path': name, 'warnings': [str(x.message) for x in caught]})
        need(len(ast_rows) == EXPECTED_AST, 'All342 actual-host AST checks without imports')
        after = inventory(ORIGIN, required, work)
        need(after == before, 'Every old source byte and descriptor unchanged')
        sync_directories(dirty, work, synced)
        installed = inventory(target, full, work)
        need(installed == copied and not dirty, 'Full target bytes/stat/EOF after directory sealing')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        close(); closing_guard()
        if created and dirty:
            try: sync_directories(dirty, closing_guard, synced)
            except BaseException as exc: preservation_errors.append({'phase': 'failed_prefix_directories', 'error': repr(exc)})
        result = {'schema': 'ndu.iterative-J.data-source-install-result.v1',
            'passed': error is None and not expired and not preservation_errors and installed is not None,
            'error': error, 'preservation_errors': preservation_errors, 'source_root': str(ROOT / 'source_package'),
            'source_manifest': TARGET_MANIFEST, 'origin_source': str(ORIGIN), 'origin_manifest': ORIGIN_MANIFEST,
            'full_files': copied, 'AST_only': ast_rows, 'source_before_after_identical': before is not None and before == after,
            'directories_synchronized_before_final_result': synced, 'directories_still_pending': [str(x) for x in sorted(dirty)],
            'directory_policy': 'once per changed-directory batch; final result adds one new root entry',
            'old_source_mutated': False, 'models_or_venv_copied': False, 'candidate_calls': 0,
            'automatic_retry': False, 'deadline_preserves_only_already_durable_prefix': True,
            'elapsed_seconds_before_report': time.monotonic() - start}
        if created:
            try:
                write(ROOT / 'INSTALL_RESULT.json', encoded(result), dirty, closing_guard)
                sync_directories(dirty, closing_guard, synced)
            except BaseException as exc:
                result['passed'] = False
                preservation_errors.append({'phase': 'final_result', 'error': repr(exc)})
        closing_guard()
        print(json.dumps({'passed': bool(result['passed'] and not preservation_errors),
            'error': error, 'preservation_errors': preservation_errors, 'files': len(copied),
            'AST': len(ast_rows), 'result': str(ROOT / 'INSTALL_RESULT.json') if created else None,
            'candidate_calls': 0, 'source_manifest': TARGET_MANIFEST}, sort_keys=True), flush=True)
        closing_guard(); os._exit(0 if result['passed'] and not preservation_errors else 1)


if __name__ == '__main__': main()
