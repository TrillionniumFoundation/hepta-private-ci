"""Root-authorized, bounded restoration of five exact historical report copies.

No project import, scientific call, existing-file replacement, chmod of an old
file, directory repair, or retry. The formal request supplies this exact source,
the complete package on stdin, and its two immutable SHA256 identities.
"""
import time
T0 = time.monotonic()
import base64
import hashlib
import io
import json
import os
import resource
import signal
import stat
import struct
import sys
import traceback
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path('/data/HeptaRuntimeTasks/ndu-five-provenance-report-restore-29c21622-v1')
KEY = 'ndu-five-provenance-report-restore-29c21622-v1-first'
PLAN_PIN = {'bytes': 27920, 'sha256': 'f16f6b5cc8f6d23d0552e232667c3e776a024c2486b47f7e57b7ff685347660b'}
READ_CAP, SINGLE_CAP, OUTPUT_CAP = 64 << 20, 16 << 20, 8 << 20
READ_BYTES = 0
NOFOLLOW = os.O_NOFOLLOW | os.O_CLOEXEC
RESOURCES = dict(work_seconds=180, closing_seconds=60, absolute_seconds=240,
                 normal_seconds=300, CPU_soft_hard=[90, 120], AS_bytes=256 << 20,
                 input_base64_cap_bytes=1 << 20, package_expanded_cap_bytes=2 << 20,
                 package_members_cap=32, read_cap_bytes=READ_CAP,
                 single_file_cap_bytes=SINGLE_CAP, output_cap_bytes=OUTPUT_CAP,
                 namespace_entries_cap=512, namespace_depth_cap=8)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def token(s):
    return dict(dev=s.st_dev, ino=s.st_ino, mode=s.st_mode, uid=s.st_uid,
                gid=s.st_gid, nlink=s.st_nlink, size=s.st_size,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)


def directory_identity(t):
    return {k: t[k] for k in ('dev', 'ino', 'mode', 'uid', 'gid', 'nlink')}


def safe_rel(name):
    p = PurePosixPath(name)
    need(isinstance(name, str) and name and not p.is_absolute() and
         str(p) == name and all(x not in ('', '.', '..') for x in p.parts) and
         '\\' not in name and '\x00' not in name, 'Safe canonical relative path')
    return p


class Deadline:
    def __init__(self):
        self.end = T0 + 180
        self.closing = False
        signal.signal(signal.SIGALRM, self.expire)
        signal.signal(signal.SIGXCPU, self.expire)
        signal.signal(signal.SIGTERM, self.expire)
        self.arm()

    def arm(self):
        signal.setitimer(signal.ITIMER_REAL, max(.000001, self.end - time.monotonic()))

    def close(self):
        if not self.closing:
            self.closing = True
            self.end = min(T0 + 240, time.monotonic() + 60)
            resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
            self.arm()

    def expire(self, signum, frame):
        if self.closing:
            os._exit(124)
        self.close()
        raise TimeoutError('Work deadline reached; the same absolute close boundary applies')

    def check(self):
        if time.monotonic() >= self.end:
            self.expire(signal.SIGALRM, None)


def directory(path):
    """Walk every absolute component via O_DIRECTORY|O_NOFOLLOW."""
    path = Path(path)
    need(path.is_absolute() and str(path) == str(PurePosixPath(str(path))), 'Absolute directory')
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | NOFOLLOW)
    try:
        for name in path.parts[1:]:
            D.check()
            child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def dir_token(path):
    fd = directory(path)
    try:
        return token(os.fstat(fd))
    finally:
        os.close(fd)


def sync_dir(path):
    fd = directory(path)
    try:
        D.check()
        os.fsync(fd)
        D.check()
    finally:
        os.close(fd)


def observed_token(path):
    fd = directory(Path(path).parent)
    try:
        return token(os.stat(Path(path).name, dir_fd=fd, follow_symlinks=False))
    finally:
        os.close(fd)


def read_file(path, expected=None, keep=False):
    global READ_BYTES
    path = Path(path)
    parent = directory(path.parent)
    fd = None
    try:
        pt = token(os.fstat(parent))
        before = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid() and
             before.st_nlink == 1 and 0 <= before.st_size <= SINGLE_CAP,
             'Owned single-link bounded regular file: ' + str(path))
        if expected is not None:
            need(before.st_size == expected['bytes'], 'Declared byte length: ' + str(path))
        fd = os.open(path.name, os.O_RDONLY | NOFOLLOW, dir_fd=parent)
        need(token(os.fstat(fd)) == token(before), 'Open matches named file')
        h, parts, remaining = hashlib.sha256(), [], before.st_size
        while remaining:
            D.check()
            block = os.read(fd, min(65536, remaining))
            need(block, 'Full EOF before declared length: ' + str(path))
            READ_BYTES += len(block)
            need(READ_BYTES <= READ_CAP, 'Total physical-path read cap')
            h.update(block)
            if keep:
                parts.append(block)
            remaining -= len(block)
        D.check()
        need(os.read(fd, 1) == b'', 'EOF exactly at declared length')
        need(token(os.fstat(fd)) == token(before) ==
             token(os.stat(path.name, dir_fd=parent, follow_symlinks=False)),
             'Stable file descriptor and pathname')
        need(token(os.fstat(parent)) == pt == dir_token(path.parent), 'Stable reachable parent')
        got = dict(bytes=before.st_size, sha256=h.hexdigest())
        if expected is not None:
            need(got == expected, 'Complete exact body: ' + str(path))
        return dict(pin=got, token=token(before), eof=True), b''.join(parts) if keep else None
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)


def unzip(raw, members_cap, expanded_cap):
    need(len(raw) >= 22 and raw[-22:-18] == b'PK\x05\x06' and
         struct.unpack('<H', raw[-2:])[0] == 0, 'Whole ZIP exact final EOCD; no comment/trailer')
    out = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) <= members_cap and sum(x.file_size for x in infos) <= expanded_cap,
             'Finite whole ZIP bounds')
        for inf in infos:
            D.check()
            safe_rel(inf.filename)
            mode = inf.external_attr >> 16
            need(inf.filename not in out and not inf.is_dir() and not inf.flag_bits & 1 and
                 stat.S_IFMT(mode) in (0, stat.S_IFREG) and inf.file_size <= SINGLE_CAP,
                 'Unique regular unencrypted ZIP member')
            with z.open(inf) as f:
                b = f.read(inf.file_size + 1)
                need(len(b) == inf.file_size and f.read(1) == b'', 'Whole member CRC and EOF')
            out[inf.filename] = b
    return out


def manifest_files(raw, data):
    obj = json.loads(raw)
    expected = obj['files']
    need(isinstance(expected, dict) and set(expected) == set(data) - {'SOURCE_MANIFEST.json'},
         'Manifest exactly covers all payload')
    for name, desc in expected.items():
        safe_rel(name)
        need(pin(data[name]) == desc, 'Manifest payload identity: ' + name)
    return expected


class Saved:
    def __init__(self):
        need(ROOT.parent == Path.cwd(), 'Fixed actual cwd')
        parent = directory(ROOT.parent)
        try:
            os.mkdir(ROOT.name, 0o700, dir_fd=parent)
            os.fsync(parent)
        finally:
            os.close(parent)
        self.files, self.bytes = {}, 0

    def put(self, name, body):
        safe_rel(name)
        need('/' not in name and name not in self.files and len(self.files) < 64,
             'New flat evidence filename')
        need(self.bytes + len(body) <= OUTPUT_CAP, 'Evidence byte cap')
        D.check()
        pfd = directory(ROOT)
        fd = None
        try:
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW,
                         0o600, dir_fd=pfd)
            view = memoryview(body)
            while view:
                D.check()
                count = os.write(fd, view[:65536])
                need(count > 0, 'Progress writing evidence')
                view = view[count:]
            os.fsync(fd)
            written = token(os.fstat(fd))
            os.fsync(pfd)
            D.check()
        finally:
            if fd is not None:
                os.close(fd)
            os.close(pfd)
        got, _ = read_file(ROOT / name, pin(body))
        need(got['token'] == written, 'Durably written evidence is the read-back inode')
        self.files[name] = pin(body)
        self.bytes += len(body)
        return self.files[name]

    def obj(self, name, value):
        return self.put(name, json_bytes(value))

    def archive(self):
        index = dict(schema='ndu.five-report-restore.file-index.v1', files=dict(self.files))
        self.obj('FILE_INDEX.json', index)
        expected = dict(self.files)
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, desc in sorted(expected.items()):
                D.check()
                _, body = read_file(ROOT / name, desc, True)
                zi = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                zi.external_attr = (stat.S_IFREG | 0o600) << 16
                zi.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(zi, body)
        raw = stream.getvalue()
        desc = self.put('ORIGINALS.zip', raw)
        _, saved = read_file(ROOT / 'ORIGINALS.zip', desc, True)
        files = unzip(saved, 64, OUTPUT_CAP)
        need({n: pin(b) for n, b in files.items()} == expected, 'All saved archive members exact')
        return dict(**desc, members=len(files), whole_readback=True,
                    all_member_SHA_CRC_EOF=True, path=str(ROOT / 'ORIGINALS.zip'))


def package():
    need(len(sys.argv) == 3 and all(len(x) == 64 and all(c in '0123456789abcdef' for c in x)
                                  for x in sys.argv[1:]), 'Explicit package and source-manifest SHA256')
    encoded = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(encoded) <= 1 << 20, 'Complete bounded stdin')
    raw = base64.b64decode(encoded, validate=True)
    need(pin(raw)['sha256'] == sys.argv[1], 'Formal request complete package SHA')
    files = unzip(raw, 32, 2 << 20)
    mf = files['SOURCE_MANIFEST.json']
    need(pin(mf)['sha256'] == sys.argv[2], 'Formal request manifest SHA')
    manifest_files(mf, files)
    pos = sys.orig_argv.index('-c')
    need(sys.orig_argv[pos + 1].encode('utf-8') == files['RESTORE_ONCE.py'], 'Exact executed source')
    need(pin(files['PLAN.json']) == PLAN_PIN, 'Fixed original restoration plan')
    p = json.loads(files['PLAN.json'])
    need(p['key'] == KEY and p['root'] == str(ROOT) and p['resources'] == RESOURCES,
         'Fixed root, key and all finite resources')
    need(pin(files['data/V5_SOURCE_ORIGINALS.original.zip']) == p['donor_zip'], 'Original donor ZIP')
    donor = unzip(files['data/V5_SOURCE_ORIGINALS.original.zip'], 54, 2 << 20)
    need(len(donor) == 54 and pin(donor['SOURCE_MANIFEST.json']) == p['donor_manifest'],
         'Complete original 54-member V5 source')
    mf5 = manifest_files(donor['SOURCE_MANIFEST.json'], donor)
    need(pin(donor['V4_SOURCE_MANIFEST.original.json']) == p['donor_V4_manifest'], 'V4 parent source pin')
    mf4 = json.loads(donor['V4_SOURCE_MANIFEST.original.json'])['files']
    for scope, mf0, mfp in zip(p['scopes'][:2], [mf4, mf5],
                                [p['donor_V4_manifest'], p['donor_manifest']]):
        need(scope['files'] == dict(mf0, **{'SOURCE_MANIFEST.json': mfp}), 'Exact source-tree closure')
    need(len(p['scopes']) == 3 and [x['file_count'] for x in p['scopes']] == [49, 54, 30] and
         sum(x['total_bytes'] for x in p['scopes']) == p['namespaces_total_bytes'] == 9154273,
         'Complete three-tree bounds')
    targets = {t['path']: t for t in p['targets']}
    need(len(targets) == 5 and sum(t['pin']['bytes'] for t in targets.values()) == 216816,
         'Only five exact report copies')
    for t in targets.values():
        need(t['donor_member'] in p['donor_members'] and
             pin(donor[t['donor_member']]) == t['pin'] == p['donor_members'][t['donor_member']] and
             t['create_mode'] in (0o444, 0o600), 'Complete donor body and declared new-file mode')
    rows = json.loads(files['data/FIVE_MISSING_ROWS.actual.json'])
    need(pin(files['data/FIVE_MISSING_ROWS.actual.json']) == p['actual_missing_rows'] and
         rows['target_count'] == 5 and rows['restoration_performed'] is False,
         'Actual five-row diagnostic, not a restoration result')
    for item in rows['items']:
        r, loc = item['row'], item['source']
        rowraw = files['data/' + loc['name'].replace('.jsonl', '.original.jsonl')]
        need(pin(rowraw) == dict(bytes=loc['bytes'], sha256=loc['sha256']), 'Complete original row file')
        line = rowraw.splitlines()[loc['line'] - 1]
        need(hashlib.sha256(line).hexdigest() == item['complete_line_sha256'] and
             json.loads(line) == r and r['classification'] == 'missing' and
             targets[r['path']]['pin'] == r['expected'], 'Actual full missing row and target join')
    return raw, files, p, donor, targets


def snapshot(plan, targets, allow_missing, result):
    # Every tree is traversed and every expected file is inspected before the
    # issue list is judged. A deadline/IO exception still prevents all writes.
    for scope in plan['scopes']:
        root = Path(scope['root'])
        expected = scope['files']
        need(len(expected) == scope['file_count'] and sum(x['bytes'] for x in expected.values()) ==
             scope['total_bytes'], 'Declared complete scope')
        dirs = {''}
        for name in expected:
            q = safe_rel(name).parent
            while str(q) != '.':
                dirs.add(str(q))
                q = q.parent
        seen_files, seen_dirs, stack, entries = set(), set(), [('', root)], 0
        while stack:
            rel, path = stack.pop()
            need(len(PurePosixPath(rel).parts) <= 8, 'Namespace depth cap')
            D.check()
            fd = directory(path)
            try:
                before = token(os.fstat(fd))
                need(before['uid'] == os.geteuid(), 'Owned source/preparation directory')
                names = sorted(os.listdir(fd))
                entries += len(names)
                need(entries <= 512, 'Finite complete namespace')
                for name in names:
                    D.check()
                    part = str(PurePosixPath(rel) / name)
                    safe_rel(part)
                    t = token(os.stat(name, dir_fd=fd, follow_symlinks=False))
                    if stat.S_ISDIR(t['mode']):
                        if part in dirs:
                            stack.append((part, path / name))
                        else:
                            result['issues'].append(dict(path=str(path / name), error='unexpected_directory'))
                    elif stat.S_ISREG(t['mode']):
                        seen_files.add(part)
                    else:
                        result['issues'].append(dict(path=str(path / name), error='nonregular_or_link'))
                need(before == token(os.fstat(fd)) == dir_token(path), 'Stable full directory enumeration')
                result['directories'][str(path)] = before
                seen_dirs.add(rel)
            finally:
                os.close(fd)
        for name in sorted(seen_files - set(expected)):
            result['issues'].append(dict(path=str(root / name), error='unexpected_file'))
        for name in sorted(dirs - seen_dirs):
            result['issues'].append(dict(path=str(root / name), error='missing_directory'))
        for name, desc in sorted(expected.items()):
            path = root / name
            try:
                got, _ = read_file(path, desc)
                result['files'][str(path)] = got
            except FileNotFoundError as ex:
                result['missing'].append(str(path))
                if not allow_missing or str(path) not in targets:
                    result['issues'].append(dict(path=str(path), error='unexpected_missing', detail=str(ex)))
            except (OSError, ValueError) as ex:
                result['issues'].append(dict(path=str(path), error=type(ex).__name__, detail=str(ex)))
    result['complete'] = True
    return result


def revisit(snapshot0):
    for path, record in snapshot0['files'].items():
        D.check()
        need(observed_token(path) == record['token'], 'Pre-existing file stayed current: ' + path)
    for path, t in snapshot0['directories'].items():
        D.check()
        need(dir_token(path) == t, 'Pre-existing namespace stayed current: ' + path)
    for path in snapshot0['missing']:
        try:
            observed_token(path)
        except FileNotFoundError:
            continue
        raise ValueError('Previously missing path appeared before writes: ' + path)


def configure():
    need(sys.version_info[:2] == (3, 12) and os.geteuid() == 1000, 'Observed Python 3.12 and owner 1000')
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    allowed = os.sched_getaffinity(0)
    need(allowed, 'Nonempty current allowed CPUs')
    os.sched_setaffinity(0, {min(allowed)})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    return dict(allowed_before=sorted(allowed), affinity=sorted(os.sched_getaffinity(0)),
                nice=os.getpriority(os.PRIO_PROCESS, 0), python=sys.executable,
                uid=os.geteuid(), cwd=str(Path.cwd()), limits=RESOURCES)


def main():
    global D
    D = Deadline()
    saved, raw, source, plan = None, None, None, None
    before, after = None, None
    active_fd, active_parent, active_path = None, None, None
    created, existing, closing_errors = [], [], []
    result = dict(schema='ndu.five-report-restore.result.v1', key=KEY, passed=False,
                  restoration_complete=False, scientific_or_B_admission=None,
                  work_error=None, closing_errors=closing_errors,
                  before=None, after=None, created=created, existing_exact_no_write=existing,
                  actual_model_native_project_calls=0, original_files_overwritten=0)
    try:
        result['resources'] = configure()
        saved = Saved()
        raw, source, plan, donor, targets = package()
        saved.put('SOURCE_PACKAGE.original.zip', raw)
        saved.put('SOURCE_MANIFEST.original.json', source['SOURCE_MANIFEST.json'])
        saved.put('PLAN.original.json', source['PLAN.json'])
        result['source_manifest'] = pin(source['SOURCE_MANIFEST.json'])
        before = dict(files={}, directories={}, missing=[], issues=[], complete=False)
        snapshot(plan, targets, True, before)
        result['before'] = saved.obj('BEFORE.json', before)
        need(not before['issues'] and len(before['files']) + len(before['missing']) == 133,
             'All three original namespaces and all nonmissing bodies exact before any target write')
        for i, t in enumerate(plan['targets']):
            if t['path'] not in before['missing']:
                got, body = read_file(t['path'], t['pin'], True)
                need(got == before['files'][t['path']], 'Existing same file kept current')
                saved.put('TARGET_%02d_BEFORE.original.json' % i, body)
                existing.append(dict(path=t['path'], observation=got, written=False, chmod=False))
        revisit(before)
        parents = dict(before['directories'])
        for i, t in enumerate(plan['targets']):
            if t['path'] not in before['missing']:
                continue
            path, body = Path(t['path']), donor[t['donor_member']]
            D.check()
            active_parent = directory(path.parent)
            need(token(os.fstat(active_parent)) == parents[str(path.parent)] == dir_token(path.parent),
                 'Exact currently authorized parent before create')
            fd = os.open(path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW,
                         t['create_mode'], dir_fd=active_parent)
            active_fd, active_path = fd, path
            opened = token(os.fstat(fd))
            need(opened['uid'] == os.geteuid() and opened['nlink'] == 1 and
                 stat.S_ISREG(opened['mode']), 'New private owned regular report')
            view = memoryview(body)
            while view:
                D.check()
                n = os.write(fd, view[:16384])
                need(n > 0, 'Report write makes progress')
                view = view[n:]
            # Only this new inode: explicit mode survives umask without touching any old inode.
            os.fchmod(fd, t['create_mode'])
            D.check()
            os.fsync(fd)
            written = token(os.fstat(fd))
            os.fsync(active_parent)
            parent_after = token(os.fstat(active_parent))
            need(directory_identity(parent_after) == directory_identity(parents[str(path.parent)]) and
                 parent_after == dir_token(path.parent), 'Same original directory after durable create')
            parents[str(path.parent)] = parent_after
            os.close(active_fd)
            active_fd = None
            os.close(active_parent)
            active_parent = None
            got, observed = read_file(path, t['pin'], True)
            need(got['token'] == written and stat.S_IMODE(written['mode']) == t['create_mode'],
                 'Created, fsynced and whole-read file is the same exact inode and mode')
            record = dict(path=str(path), donor_member=t['donor_member'], observation=got,
                          opened=opened, file_fsync=True, parent_fsync=True, create_only=True)
            created.append(record)
            saved.put('TARGET_%02d_AFTER.original.json' % i, observed)
            saved.obj('CREATE_%02d.json' % i, record)
            active_path = None
        after = dict(files={}, directories={}, missing=[], issues=[], complete=False)
        snapshot(plan, targets, False, after)
        result['after'] = saved.obj('AFTER.json', after)
        need(not after['issues'] and not after['missing'] and len(after['files']) == 133,
             'Full restored three-tree closure')
        for path, prior in before['files'].items():
            need(after['files'][path] == prior, 'Every pre-existing file remains exactly unchanged')
        need(after['directories'] == parents, 'Only explicitly observed directory-entry changes')
        for r in created:
            need(after['files'][r['path']] == r['observation'], 'Final new inode is its durable read-back inode')
        for t in plan['targets']:
            need(after['files'][t['path']]['pin'] == t['pin'], 'All five final donor bodies exact')
        revisit(after)
        need(pin(raw)['sha256'] == sys.argv[1] and pin(source['RESTORE_ONCE.py']) ==
             pin(sys.orig_argv[sys.orig_argv.index('-c') + 1].encode('utf-8')), 'Closing source identity')
        result['restoration_complete'] = True
        result['passed'] = True
    except BaseException as ex:
        result['passed'] = False
        result['work_error'] = dict(type=type(ex).__name__, message=str(ex), traceback=traceback.format_exc())
    finally:
        D.close()
        for label, partial in [('BEFORE', before), ('AFTER', after)]:
            if saved is not None and partial is not None and result[label.lower()] is None:
                try:
                    saved.obj(label + '_PARTIAL.json', partial)
                except BaseException as ex:
                    closing_errors.append(dict(where=label.lower() + '_partial', error=repr(ex)))
        # A failed newly created prefix is retained, never removed or overwritten.
        if active_fd is not None:
            try:
                D.check()
                os.fsync(active_fd)
            except BaseException as ex:
                closing_errors.append(dict(where='failed_prefix_file_fsync', error=repr(ex)))
            finally:
                os.close(active_fd)
        if active_parent is not None:
            try:
                D.check()
                os.fsync(active_parent)
            except BaseException as ex:
                closing_errors.append(dict(where='failed_prefix_parent_fsync', error=repr(ex)))
            finally:
                os.close(active_parent)
        if active_path is not None and saved is not None:
            try:
                got, body = read_file(active_path, keep=True)
                saved.put('FAILED_CREATED_PREFIX.original.bin', body)
                saved.obj('FAILED_CREATED_PREFIX.json', dict(path=str(active_path), observation=got,
                                                           complete_restoration_claim=False))
            except BaseException as ex:
                closing_errors.append(dict(where='failed_prefix_preservation', error=repr(ex)))
    archive = None
    result['passed'] = bool(result['passed'] and result['work_error'] is None and not closing_errors)
    result['logical_file_read_bytes'] = READ_BYTES
    result['work_and_initial_closing_seconds'] = time.monotonic() - T0
    try:
        need(saved is not None, 'New evidence root must have been created')
        saved.obj('RESULT.json', result)
        archive = saved.archive()
    except BaseException as ex:
        result['passed'] = False
        closing_errors.append(dict(where='result_or_archive_preservation', error=repr(ex)))
    receipt = dict(schema='ndu.five-report-restore.receipt.v1', key=KEY,
                   passed=bool(result['passed'] and not closing_errors and archive is not None),
                   restoration_complete=result['restoration_complete'], archive=archive,
                   work_error=result['work_error'], closing_errors=closing_errors,
                   root=str(ROOT), new_files=len(created), same_files_kept=len(existing),
                   scientific_or_B_admission=None, actual_elapsed_seconds=time.monotonic() - T0)
    try:
        need(saved is not None, 'Evidence root available for terminal receipt')
        saved.obj('RECEIPT.json', receipt)
    except BaseException as ex:
        receipt['passed'] = False
        closing_errors.append(dict(where='receipt_preservation', error=repr(ex)))
    D.check()
    sys.stdout.buffer.write(json_bytes(receipt))
    sys.stdout.buffer.flush()
    D.check()
    os._exit(0 if receipt['passed'] and not closing_errors else 1)


if __name__ == '__main__':
    main()
