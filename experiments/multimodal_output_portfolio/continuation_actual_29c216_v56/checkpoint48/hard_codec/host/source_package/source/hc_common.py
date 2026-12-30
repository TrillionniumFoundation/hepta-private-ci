"""Bounded local-host I/O and source closure; no numerical project imports."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile

TASK = 'ndu-hard-codec-finite-arithmetic-host-29c21622-v1'
PROFILE = 'ndu.hard-codec-finite-arithmetic.host.v1'
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks') / TASK
SOURCE = ROOT / 'source_package'
PARENT_MF = 'a38cfbed428329c6efbf574d46e72150d91357060128c3a6c6516b4171a7eeaa'
FLAGS = ('exact_source_reviewed', 'unchanged_mathematics_and_inputs_reviewed',
         'host_resource_and_failure_preservation_reviewed', 'local_placement_transition_approved')
SAVED_FLAGS = ('whole_source_reviewed', 'actual_normal_lifecycle_reviewed',
               'whole_archive_reviewed', 'host_resource_close_reviewed')
PRODUCER_CAPS = {'ALGEBRA.json': 64 << 10, 'BASE_INPUT.json': 768 << 10,
    'HEAD_WORDS.row0.bin': 382464, 'HEAD_WORDS.row1.bin': 382464,
    'CASES.jsonl': 26 * 16384, 'PROOF_CHECKS.json': 16 << 10, 'RESULT.json': 16 << 10}
MATH_CAPS = {**PRODUCER_CAPS, 'SAVED_CHECKS.json': 64 << 10, 'NEGATIVE_CHECKS.json': 256 << 10}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('utf-8')


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'Unique complete JSON key'); out[key] = value
        return out
    def finite(text):
        value = float(text); need(math.isfinite(value), 'Finite JSON number'); return value
    def bad(_):
        raise ValueError('No JSON NaN or Infinity')
    return json.loads(raw, object_pairs_hook=pairs, parse_float=finite, parse_constant=bad)


def valid_pin(p, cap, zero=False):
    need(type(p) is dict and set(p) == {'bytes', 'sha256'} and type(p['bytes']) is int
         and (0 if zero else 1) <= p['bytes'] <= cap and type(p['sha256']) is str
         and len(p['sha256']) == 64 and all(c in '0123456789abcdef' for c in p['sha256']),
         'Exact bounded whole-file descriptor')


def token(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def directory_identity(path):
    st = os.lstat(path); need(stat.S_ISDIR(st.st_mode), 'Real directory, no symlink')
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid]


def parents(path):
    need(type(path) is Path or isinstance(path, Path), 'Explicit pathlib path')
    need(path.is_absolute() and '..' not in path.parts and str(path) == str(Path(str(path))), 'Absolute canonical path')
    for parent in path.parents:
        need(stat.S_ISDIR(os.lstat(parent).st_mode), 'Every parent is a real directory')


def read(path, cap, check, expected=None, retain=None):
    check(); path = Path(path); parents(path); before = os.lstat(path)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.geteuid()
         and 0 <= before.st_size <= cap, 'Owned bounded original regular file')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        need(token(before) == token(os.fstat(fd)), 'Opened the exact original inode')
        pieces = []; size = 0
        while True:
            check(); piece = os.read(fd, min(65536, cap - size + 1))
            if not piece:
                break
            size += len(piece); need(size <= cap, 'Complete original input cap')
            if retain is not None:
                retain(piece)
            pieces.append(piece)
        need(size == before.st_size and token(before) == token(os.fstat(fd)) == token(os.lstat(path)),
             'Complete original EOF and unchanged descriptor/path token')
    finally:
        os.close(fd)
    raw = b''.join(pieces)
    if expected is not None:
        valid_pin(expected, cap, zero=True); need(pin(raw) == expected, 'Exact original bytes/SHA')
    check(); return raw, token(before)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(path):
    parents(path); path.mkdir(mode=0o700); sync(path.parent)


class Expired(BaseException):
    pass


class Budget:
    def __init__(self, started, work=120, close=60):
        self.started = started; self.work = work; self.allow_close = close
        self.absolute = started + work + close; self.closing = False
        self.deadline = started + work
        signal.signal(signal.SIGALRM, self.alarm); signal.signal(signal.SIGXCPU, self.alarm)
        self.arm()

    def arm(self):
        signal.setitimer(signal.ITIMER_REAL, max(.001, self.deadline - time.monotonic()))

    def alarm(self, *_):
        if self.closing:
            os._exit(124)
        self.close(); raise Expired('Fixed host work/CPU boundary; no automatic retry')

    def close(self):
        if not self.closing:
            self.closing = True
            self.deadline = min(self.absolute, time.monotonic() + self.allow_close)
            self.arm()

    def check(self):
        if time.monotonic() >= self.deadline:
            self.alarm()


def limits(file_cap, cpu=(90, 120)):
    os.umask(0o077); sys.dont_write_bytecode = True
    wanted = {'CPU': cpu, 'AS': (256 << 20, 256 << 20), 'FSIZE': (file_cap, file_cap),
              'NOFILE': (64, 64), 'CORE': (0, 0)}
    for name, pair in wanted.items():
        key = getattr(resource, 'RLIMIT_' + name); old = resource.getrlimit(key)
        need(all(x == resource.RLIM_INFINITY or x >= y for x, y in zip(old, pair)),
             'Inherited limits must admit this explicit local profile')
        resource.setrlimit(key, pair)
    allowed = sorted(os.sched_getaffinity(0)); need(allowed, 'A real permitted CPU')
    os.sched_setaffinity(0, {allowed[0]})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    return {'limits': {k: list(resource.getrlimit(getattr(resource, 'RLIMIT_' + k))) for k in wanted},
            'initial_allowed_cpu': allowed, 'selected_cpu': allowed[0]}


def resources(wanted, minimum_free, minimum_inodes):
    parents(ROOT / 'source_package'); fs = os.statvfs(ROOT)
    actual = {k: list(resource.getrlimit(getattr(resource, 'RLIMIT_' + k))) for k in wanted['limits']}
    need(actual == wanted['limits'] and sorted(os.sched_getaffinity(0)) == [wanted['selected_cpu']]
         and os.nice(0) >= 15, 'Actual local single-CPU limits remain exact')
    return {'schema': PROFILE + '.local-resources', 'provider': 'heptaruntime-host', 'host': 'rog',
        'pid': os.getpid(), 'ppid': os.getppid(), 'euid': os.geteuid(),
        'executable': sys.executable, 'python_version': list(sys.version_info[:3]),
        'cwd': os.getcwd(), 'argv': sys.argv, 'orig_argv': sys.orig_argv,
        'actual_rlimits': actual, 'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
        'task_root_identity': directory_identity(ROOT), 'free_disk_bytes': fs.f_bavail * fs.f_frsize,
        'free_inodes': fs.f_favail, 'free_disk_required': minimum_free, 'free_inodes_required': minimum_inodes,
        'cgroup_enforced_by_this_program': False, 'cloud_attestation_claimed': False,
        'time_monotonic': time.monotonic(), 'work_close_absolute': [120, 60, 180]}


def check_free(r):
    need(r['free_disk_bytes'] >= r['free_disk_required'] and r['free_inodes'] >= r['free_inodes_required'],
         'Current local storage/inode gate before any numerical import')


def error(exc, phase):
    return {'phase': phase, 'type': type(exc).__name__, 'message': str(exc),
            'traceback': ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))}


def zip_members(raw, check, compression, expanded_cap, count_cap, canonical=False):
    need(len(raw) >= 22 and raw[-22:-18] == b'PK\x05\x06', 'Exact complete ordinary ZIP EOCD')
    sig, disk, cd_disk, n_disk, count, cd_bytes, cd_start, comment = struct.unpack('<4s4H2IH', raw[-22:])
    need(disk == cd_disk == comment == 0 and n_disk == count and 1 <= count <= count_cap
         and cd_start + cd_bytes == len(raw) - 22, 'Single-disk bounded ZIP, no prefix/trailer/ZIP64')
    bodies = {}; manifest = []; end = 0; total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = z.infolist()
        need(len(rows) == count and not z.comment, 'Complete central directory count')
        for row in rows:
            check(); name = row.filename; p = Path(name); name_raw = name.encode('utf-8')
            need(type(name) is str and 0 < len(name_raw) <= 256 and str(p) == name
                 and not p.is_absolute() and '..' not in p.parts and len(p.parts) <= 8
                 and not row.is_dir() and name not in bodies and stat.S_ISREG(row.external_attr >> 16)
                 and row.compress_type == compression and row.flag_bits == 0 and not row.extra and not row.comment,
                 'Complete regular safe original ZIP member')
            need(row.header_offset == end and raw[end:end+4] == b'PK\x03\x04', 'Contiguous exact local ZIP headers')
            local = struct.unpack_from('<4s5H3I2H', raw, end)
            need(local[2] == 0 and local[3] == compression and local[6] == row.CRC
                 and local[7] == row.compress_size and local[8] == row.file_size
                 and local[9] == len(name_raw) and local[10] == 0
                 and raw[end+30:end+30+len(name_raw)] == name_raw, 'Local/central/member length and CRC agreement')
            total += row.file_size; need(total <= expanded_cap, 'Complete ZIP expanded-byte cap')
            if canonical:
                need(row.date_time == (1980, 1, 1, 0, 0, 0) and row.create_system == 3
                     and row.external_attr == ((stat.S_IFREG | 0o600) << 16)
                     and row.compress_size == row.file_size, 'Canonical host ZIP_STORED member')
            body = z.read(row)
            need(len(body) == row.file_size, 'Complete member CRC/EOF')
            bodies[name] = body
            manifest.append({'name': name, **pin(body), 'crc32': row.CRC, 'header_offset': row.header_offset})
            end += 30 + len(name_raw) + row.compress_size
        need(end == cd_start and (not canonical or list(bodies) == sorted(bodies)),
             'Whole original ZIP local extent and canonical member order')
    return bodies, manifest


def source_snapshot(check, manifest_sha):
    check(); need(Path(__file__).absolute() == SOURCE / 'source/hc_common.py', 'Exact new host helper path')
    need(type(manifest_sha) is str and len(manifest_sha) == 64, 'Explicit frozen source manifest SHA')
    mf_raw, mf_token = read(SOURCE / 'SOURCE_MANIFEST.json', 128 << 10, check)
    need(pin(mf_raw)['sha256'] == manifest_sha, 'Exact complete frozen source manifest')
    mf = parse(mf_raw)
    need(type(mf) is dict and mf['schema'] == PROFILE + '.source-manifest'
         and type(mf['files']) is dict and 1 <= len(mf['files']) <= 127, 'Full fixed host source namespace')
    expected = mf['files']; wanted = set(expected) | {'SOURCE_MANIFEST.json'}
    names = set(); directories = {}; stack = [SOURCE]
    while stack:
        check(); directory = stack.pop(); directories[str(directory.relative_to(SOURCE))] = token(os.lstat(directory))
        need(len(directories) <= 64, 'Finite source directory count')
        for entry in os.scandir(directory):
            check(); path = Path(entry.path); st = entry.stat(follow_symlinks=False)
            rel = str(path.relative_to(SOURCE)); need(len(path.relative_to(SOURCE).parts) <= 8, 'Source depth bound')
            if stat.S_ISDIR(st.st_mode):
                stack.append(path)
            else:
                need(stat.S_ISREG(st.st_mode) and rel in wanted, 'All and only manifest source files')
                names.add(rel)
    need(names == wanted, 'No missing or additional source original')
    files = {}; total = 0
    for name in sorted(names):
        raw, tok = read(SOURCE / name, 1 << 20, check)
        total += len(raw); need(total <= 4 << 20, 'Complete expanded host source cap')
        value = pin(raw)
        if name != 'SOURCE_MANIFEST.json':
            valid_pin(expected[name], 1 << 20, zero=True)
            need(value == expected[name], 'Every original source payload full SHA/EOF')
        files[name] = {**value, 'token': tok}
    return {'schema': PROFILE + '.source-snapshot', 'manifest': pin(mf_raw),
            'source_root': str(SOURCE), 'files': files, 'directories': directories, 'total_bytes': total}


def source_archive(check, snap, expected=None):
    raw, tok = read(ROOT / 'SOURCE_ORIGINALS.zip', 1 << 20, check, expected)
    bodies, rows = zip_members(raw, check, zipfile.ZIP_DEFLATED, 4 << 20, 128)
    need(set(bodies) == set(snap['files']), 'Complete installed source ZIP member set')
    for name, body in bodies.items():
        need(pin(body) == {k: snap['files'][name][k] for k in ('bytes', 'sha256')},
             'Installed original source ZIP equals the entire current source tree')
    return raw, {'path': str(ROOT / 'SOURCE_ORIGINALS.zip'), **pin(raw), 'token': tok, 'members': len(rows)}


def root_review(raw, source_manifest, source_zip):
    r = parse(raw)
    t = parse((SOURCE / 'templates/ROOT_REVIEW.template.json').read_bytes())
    t['passed'] = True; t['flags'] = {name: True for name in FLAGS}
    t['source_manifest'] = source_manifest; t['source_archive'] = source_zip
    need(encode(r) == encode(t), 'Exactly the new root review template with only admitted fields filled')
    need(r['actual_execution'] is None, 'Source/placement approval is not a scientific outcome')
    return r


def unchanged_inputs(check):
    raw, _ = read(SOURCE / 'data/UNCHANGED_INPUTS.json', 16 << 10, check)
    data = parse(raw); need(data['parent_source_manifest']['sha256'] == PARENT_MF
        and data['bytes'] == 215904 and len(data['files']) == 10 and data['mathematical_changes'] is False,
        'Explicit exact ten parent numerical/input originals')
    out = {}
    for row in data['files']:
        name = row['path']; need(name not in out and set(row) == {'path', 'bytes', 'sha256'}, 'Distinct fixed original input')
        out[name], _ = read(SOURCE / name, 1 << 20, check, {k: row[k] for k in ('bytes', 'sha256')})
    need(sum(map(len, out.values())) == 215904, 'All ten input bodies retained in the complete source archive')
    return out


def loaded_origins(check, snapshot, allowed):
    rows = {}
    for name, relative in allowed.items():
        if name not in sys.modules:
            continue
        module = sys.modules[name]
        need(Path(module.__file__).absolute() == SOURCE / relative, 'Actual imported module from exact frozen source')
        raw, tok = read(SOURCE / relative, 1 << 20, check)
        need(pin(raw) == {k: snapshot['files'][relative][k] for k in ('bytes', 'sha256')}, 'Imported original bytes unchanged')
        rows[name] = {'path': str(SOURCE / relative), **pin(raw), 'token': tok}
    return rows


class Stream:
    def __init__(self, store, name, cap):
        self.store = store; self.name = name; self.cap = cap; self.size = 0; self.closed = False
        self.path = store.root / name
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.fchmod(self.fd, 0o600); sync(self.path.parent)

    def bytes(self, raw):
        self.store.check(); need(type(raw) is bytes and not self.closed, 'Open complete original byte stream')
        need(self.size + len(raw) <= self.cap, 'Per-role complete-byte cap; never truncate')
        self.store.reserve(self.name, len(raw)); self.size += len(raw)
        view = memoryview(raw)
        while view:
            self.store.check(); n = os.write(self.fd, view); need(n > 0, 'Original write makes progress'); view = view[n:]
        os.fsync(self.fd)

    def write(self, text):
        need(type(text) is str, 'Text stream input'); self.bytes(text.encode('utf-8')); return len(text)

    def flush(self):
        if not self.closed:
            self.store.check(); os.fsync(self.fd)

    def close(self):
        if self.closed:
            return
        try:
            self.flush()
        finally:
            os.close(self.fd); self.closed = True
        sync(self.path.parent)
        raw, tok = read(self.path, self.cap, self.store.check)
        need(len(raw) == self.size, 'Complete durable original write/readback')
        self.store.completed[self.name] = {**pin(raw), 'token': tok}


class Store:
    def __init__(self, root, check, total_cap, file_cap, name_cap=128):
        self.root = root; self.check = check; self.total_cap = total_cap; self.file_cap = file_cap
        self.name_cap = name_cap; self.used = 0; self.reservations = {}; self.streams = {}; self.completed = {}
        mkdir(root)

    def stream(self, name, cap):
        self.check(); path = Path(name)
        need(type(name) is str and str(path) == name and not path.is_absolute() and '..' not in path.parts
             and 0 < len(name.encode('utf-8')) <= self.name_cap and len(path.parts) <= 3,
             'Finite explicit relative output name')
        need(name not in self.reservations and len(self.reservations) < self.file_cap, 'One create-only original per role')
        self.reservations[name] = 0
        chain = list((self.root / name).parents)
        chain = chain[:chain.index(self.root)]
        for directory in reversed(chain):
            if os.path.lexists(directory):
                need(stat.S_ISDIR(os.lstat(directory).st_mode), 'Real existing own output directory')
            else:
                mkdir(directory)
        stream = Stream(self, name, cap); self.streams[name] = stream; return stream

    def reserve(self, name, count):
        need(type(count) is int and count >= 0 and self.used + count <= self.total_cap,
             'Nonrefundable pre-write total-byte reservation; partial failures still charged')
        self.used += count; self.reservations[name] += count

    def keep(self, name, raw, cap):
        s = self.stream(name, cap); s.bytes(raw); s.close(); return self.completed[name]

    def json(self, name, value, cap=128 << 10):
        return self.keep(name, encode(value), cap)

    def close_all(self):
        errors = []
        for name, stream in self.streams.items():
            if not stream.closed:
                try:
                    stream.close()
                except BaseException as exc:
                    errors.append(error(exc, 'close-stream:' + name))
        return errors

    def inventory(self):
        out = {}; total = 0
        for path in sorted(self.root.rglob('*')):
            self.check(); mode = os.lstat(path).st_mode
            if stat.S_ISDIR(mode):
                continue
            name = str(path.relative_to(self.root))
            need(name in self.reservations and stat.S_ISREG(mode), 'Only original reserved output files')
            raw, tok = read(path, self.total_cap, self.check)
            total += len(raw); need(total <= self.total_cap, 'All actual partial and complete output bytes bounded')
            out[name] = {**pin(raw), 'token': tok, 'write_completed': name in self.completed,
                         'reserved_bytes': self.reservations[name]}
            need(len(raw) <= self.reservations[name], 'Partial original size cannot exceed charged reservation')
        need(len(out) <= self.file_cap, 'Whole output file-count cap')
        return out


class CappedZipFile:
    def __init__(self, path, cap, check):
        self.path = path; self.cap = cap; self.check = check; self.high_water = 0
        self.fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.fchmod(self.fd, 0o600); sync(path.parent)

    def tell(self):
        return os.lseek(self.fd, 0, os.SEEK_CUR)

    def seek(self, offset, whence=0):
        self.check(); need(type(offset) is int and whence in (0, 1, 2), 'Finite seek interface')
        pos = offset if whence == 0 else (self.tell() if whence == 1 else self.high_water) + offset
        need(0 <= pos <= self.cap, 'ZIP seek within fixed high-water cap')
        return os.lseek(self.fd, pos, os.SEEK_SET)

    def write(self, raw):
        self.check(); pos = self.tell(); end = pos + len(raw)
        need(end <= self.cap, 'All ZIP writes, including exception-close, obey the same hard cap')
        self.high_water = max(self.high_water, end)
        view = memoryview(raw); count = len(view)
        while view:
            self.check(); n = os.write(self.fd, view); need(n > 0, 'ZIP original write progress'); view = view[n:]
        return count

    def flush(self):
        self.check(); os.fsync(self.fd)

    def close(self):
        try:
            self.flush()
        finally:
            os.close(self.fd)
        sync(self.path.parent)


def external(path, raw, cap, check):
    check(); need(len(raw) <= cap, 'Explicit complete external terminal role cap'); parents(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(fd, 0o600); view = memoryview(raw)
        while view:
            check(); n = os.write(fd, view); need(n > 0, 'Terminal original write progress'); view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent); observed, tok = read(path, cap, check)
    need(observed == raw, 'Whole terminal original durable readback')
    return {'path': str(path), **pin(raw), 'token': tok}


def archive(store, out, cap):
    rows = store.inventory()
    need('FILE_INDEX.json' not in rows, 'Exactly one closing original file index')
    store.json('FILE_INDEX.json', {'schema': PROFILE + '.file-index', 'files': rows,
        'nonrefundable_reserved_bytes_before_index': store.used,
        'all_reserved_names_before_index': sorted(store.reservations)}, 128 << 10)
    complete = store.inventory(); sink = CappedZipFile(out / 'ORIGINALS.zip', cap, store.check)
    z = None
    try:
        z = zipfile.ZipFile(sink, mode='w', compression=zipfile.ZIP_STORED, allowZip64=False)
        for name in sorted(complete):
            store.check(); raw, tok = read(store.root / name, store.total_cap, store.check)
            need(pin(raw) == {k: complete[name][k] for k in ('bytes', 'sha256')}
                 and tok == complete[name]['token'], 'Every full closing original unchanged')
            zi = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)); zi.create_system = 3
            zi.external_attr = (stat.S_IFREG | 0o600) << 16; zi.compress_type = zipfile.ZIP_STORED
            z.writestr(zi, raw)
    finally:
        try:
            if z is not None:
                z.close()
        finally:
            sink.close()
    raw, tok = read(out / 'ORIGINALS.zip', cap, store.check)
    bodies, member_rows = zip_members(raw, store.check, zipfile.ZIP_STORED,
                                      store.total_cap, store.file_cap, canonical=True)
    need(set(bodies) == set(complete), 'Complete archive closes every saved prefix original')
    for name, body in bodies.items():
        need(pin(body) == {k: complete[name][k] for k in ('bytes', 'sha256')}, 'All full archived original SHA/CRC/EOF')
        st = os.lstat(store.root / name)
        need(token(st) == complete[name]['token'], 'Original token unchanged after whole archive readback')
    info = {'path': str(out / 'ORIGINALS.zip'), **pin(raw)}
    report = {'schema': PROFILE + '.archive-report', 'archive': info, 'archive_token': tok,
        'zip_high_water_bytes': sink.high_water, 'members': member_rows, 'all_crc_eof_sha_verified': True,
        'raw_reserved_bytes': store.used, 'raw_cap': store.total_cap, 'archive_cap': cap}
    rp = external(out / 'ARCHIVE_REPORT.json', encode(report), 128 << 10, store.check)
    return info, {k: rp[k] for k in ('path', 'bytes', 'sha256')}, report


def finish(budget, store, out, wanted, manifest_sha, before, archive_before,
           allowed_modules, state, primary, archive_cap, kind):
    budget.close(); closing_errors = []; after = None; loaded = {}; current_archive = None
    def attempt(label, fn):
        try:
            return fn()
        except BaseException as exc:
            closing_errors.append(error(exc, label)); return None
    if store is not None:
        closing_errors.extend(store.close_all())
        if before is not None:
            after = attempt('source-after', lambda: source_snapshot(budget.check, manifest_sha))
            if after is not None:
                attempt('source-before-after-equality', lambda: need(encode(after) == encode(before),
                        'All source bytes, file tokens and directories unchanged through full work'))
                attempt('save-source-after', lambda: store.json('SOURCE_AFTER.json', after))
                loaded = attempt('loaded-original-modules', lambda: loaded_origins(budget.check, after, allowed_modules))
            if archive_before is not None:
                current_archive = attempt('source-archive-after', lambda: source_archive(budget.check, before,
                    {k: archive_before[k] for k in ('bytes', 'sha256')})[1])
                if current_archive is not None:
                    attempt('source-archive-token-equality', lambda: need(current_archive == archive_before,
                        'Entire original source archive and opened identity unchanged'))
        resource_after = attempt('resources-after', lambda: resources(wanted, 0, 0)) if wanted is not None else None
        if resource_after is not None:
            attempt('save-resources-after', lambda: store.json('RESOURCE_AFTER.json', resource_after))
        process = {'schema': PROFILE + '.process', 'kind': kind, 'provider': 'heptaruntime-host', 'host': 'rog',
            'pid': os.getpid(), 'ppid': os.getppid(), 'elapsed_before_archive_seconds': time.monotonic()-budget.started,
            'work_close_absolute': [budget.work, budget.allow_close, budget.work+budget.allow_close],
            'state': state, 'primary_error': primary, 'preservation_errors_so_far': closing_errors.copy(),
            'source_after_verified': before is not None and after is not None and encode(before) == encode(after),
            'source_archive_before': archive_before, 'source_archive_after': current_archive,
            'loaded_originals': loaded, 'cloud_runtime_actions': 0, 'model_or_native_calls': 0,
            'old_HOLD_reclassified': False, 'root_actual_admission': None}
        attempt('save-process', lambda: store.json('PROCESS.json', process))
        attempt('save-state', lambda: store.json('STATE.json', state))
        if primary is not None or closing_errors:
            attempt('save-failed-prefix', lambda: store.json('FAILED_PREFIX.json', {
                'schema': PROFILE + '.failed-prefix', 'state': state, 'primary_error': primary,
                'preservation_errors': closing_errors.copy(), 'completed_files': store.completed,
                'nonrefundable_reservations': store.reservations, 'root_actual_admission': None}))
    archive_info = report_info = None; report = None
    if store is not None:
        packed = attempt('whole-original-archive', lambda: archive(store, out, archive_cap))
        if packed is not None:
            archive_info, report_info, report = packed
    passed = (primary is None and not closing_errors and state.get('returned') is True
              and before is not None and after is not None and archive_info is not None)
    receipt = {'schema': PROFILE + '.' + kind + '-receipt', 'passed': passed, 'state': state,
        'provider': 'heptaruntime-host', 'host': 'rog', 'source_manifest_sha256': manifest_sha,
        'archive': archive_info, 'archive_report': report_info,
        'archive_members': None if report is None else len(report['members']),
        'primary_error': primary, 'preservation_errors': closing_errors,
        'complete_artifact_set': passed, 'elapsed_seconds': time.monotonic()-budget.started,
        'work_close_absolute': [budget.work, budget.allow_close, budget.work+budget.allow_close],
        'cloud_attestation_claimed': False, 'automatic_retry': False,
        'old_HOLD_reclassified': False, 'root_actual_admission': None}
    raw = encode(receipt); saved_receipt = False
    if out is not None:
        try:
            external(out / 'RECEIPT.json', raw, 128 << 10, budget.check); saved_receipt = True
        except BaseException as exc:
            receipt['passed'] = False; receipt['complete_artifact_set'] = False
            receipt['preservation_errors'].append(error(exc, 'terminal-receipt'))
            raw = encode(receipt)
    budget.check(); sys.stdout.buffer.write(raw); sys.stdout.buffer.flush(); budget.check()
    os._exit(0 if passed and saved_receipt else 1)
