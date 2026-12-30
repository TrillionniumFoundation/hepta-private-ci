"""Bounded source/readback/ZIP control; never imports mathematical modules."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'Duplicate metadata key'); result[key] = value
        return result
    def bad(value):
        raise ValueError('Nonfinite metadata token: ' + value[:20])
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def token(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns]


def parents(path):
    need(path.is_absolute() and str(path) == os.path.normpath(str(path)), 'Canonical absolute path')
    for item in path.parents:
        need(stat.S_ISDIR(os.lstat(item).st_mode), 'Real directory ancestry, no symlink')


def read(path, cap, check=lambda: None):
    path = Path(path); parents(path); check()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, 'Bounded single-link regular input')
        data = bytearray()
        while True:
            check(); part = os.read(fd, min(65536, cap + 1 - len(data)))
            if not part:
                break
            data.extend(part); need(len(data) <= cap, 'Read byte limit')
        after = os.fstat(fd)
        need(len(data) == before.st_size and token(before) == token(after)
             == token(os.lstat(path)), 'Complete EOF and stable original file')
        return bytes(data), token(before)
    finally:
        os.close(fd)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, raw, check=lambda: None):
    path = Path(path); parents(path); check()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            check(); n = os.write(fd, view); need(n > 0, 'Write progress'); view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent)
    data, _ = read(path, len(raw), check)
    need(data == raw, 'File fsync, directory fsync, complete readback before ACK')
    return pin(raw)


def source_snapshot(root, manifest_sha, C, check):
    raw, mf_token = read(root / 'SOURCE_MANIFEST.json', 128 << 10, check)
    need(pin(raw)['sha256'] == manifest_sha, 'Exact full source manifest')
    mf = parse(raw)
    need(mf.get('schema') == C.SOURCE_SCHEMA and mf.get('profile') == C.MATH_PROFILE
         and mf.get('actual') is None and type(mf.get('files')) is dict
         and len(mf['files']) + 1 <= C.SOURCE_FILES, 'Frozen source-only package schema')
    expected = set(mf['files']) | {'SOURCE_MANIFEST.json'}
    got, directories, size = {}, {}, 0
    for current, ds, fs in os.walk(root, followlinks=False):
        p = Path(current); check()
        need(stat.S_ISDIR(os.lstat(p).st_mode), 'Real source directory')
        directories[str(p.relative_to(root))] = token(os.lstat(p))
        for d in ds:
            need(stat.S_ISDIR(os.lstat(p / d).st_mode), 'No source directory symlink')
        for name in fs:
            path = p / name; rel = path.relative_to(root).as_posix()
            need(rel in expected and rel not in got, 'Exact source namespace')
            data, identity = read(path, C.SOURCE_FILE_CAP, check)
            size += len(data); need(size <= C.SOURCE_CAP, 'Complete source byte cap')
            wanted = pin(raw) if rel == 'SOURCE_MANIFEST.json' else mf['files'][rel]
            need(pin(data) == wanted, 'Every complete source byte pin: ' + rel)
            got[rel] = {'pin': wanted, 'token': identity}
    need(set(got) == expected and got['SOURCE_MANIFEST.json']['token'] == mf_token,
         'No missing or extra source files')
    return {'schema': C.PROFILE + '.source-snapshot', 'manifest': pin(raw),
            'files': got, 'directories': directories, 'total_bytes': size}


def member_name(name):
    p = Path(name)
    return (type(name) is str and name.isascii() and len(name) <= 240
            and not p.is_absolute() and p.as_posix() == name
            and all(x not in ('', '.', '..') for x in p.parts))


def unpack(raw, C, check):
    import io
    need(len(raw) <= C.ARCHIVE_CAP, 'Whole original archive cap')
    result = {}; total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(not z.comment and 1 <= len(z.infolist()) <= 64, 'Finite complete archive')
        for row in z.infolist():
            check(); name = row.filename
            need(member_name(name) and name not in result and not row.is_dir()
                 and stat.S_ISREG(row.external_attr >> 16) and not row.flag_bits
                 and not row.extra and not row.comment and row.compress_type == zipfile.ZIP_STORED
                 and 0 <= row.file_size <= C.FILE_CAP, 'Canonical original member')
            total += row.file_size; need(total <= C.TOTAL_CAP, 'Complete expanded archive cap')
            body = z.read(row); need(len(body) == row.file_size, 'Every CRC and member EOF')
            result[name] = body
    need('OUTPUT_MANIFEST.json' in result, 'Original complete output manifest')
    mf = parse(result['OUTPUT_MANIFEST.json'])
    need(type(mf) is dict and set(mf) == {'schema', 'files'}
         and mf['schema'] == C.PROFILE + '.output-manifest'
         and set(mf['files']) == set(result) - {'OUTPUT_MANIFEST.json'}
         and all(pin(result[n]) == d for n, d in mf['files'].items()),
         'Every output pinned exactly, no omitted original')
    return result


def archive(directory, C, check):
    files = {}; total = 0
    for p in sorted(directory.rglob('*')):
        check()
        if stat.S_ISDIR(os.lstat(p).st_mode):
            continue
        rel = p.relative_to(directory).as_posix()
        need(member_name(rel) and rel not in ('OUTPUT_MANIFEST.json', 'ORIGINALS.zip',
             'ARCHIVE_REPORT.json', 'RECEIPT.json'), 'Create-only archive namespace')
        raw, _ = read(p, C.FILE_CAP, check)
        total += len(raw); need(total <= C.TOTAL_CAP and len(files) < 63, 'Archive prefix cap')
        files[rel] = pin(raw)
    manifest = encoded({'schema': C.PROFILE + '.output-manifest', 'files': files})
    put(directory / 'OUTPUT_MANIFEST.json', manifest, check)
    names = sorted(set(files) | {'OUTPUT_MANIFEST.json'})
    target = directory / 'ORIGINALS.zip'
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as f:
        with zipfile.ZipFile(f, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for name in names:
                check(); raw, _ = read(directory / name, C.FILE_CAP, check)
                row = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                row.external_attr = (stat.S_IFREG | 0o600) << 16; row.create_system = 3
                z.writestr(row, raw)
        f.flush(); os.fsync(f.fileno())
    sync(directory)
    raw, _ = read(target, C.ARCHIVE_CAP, check)
    originals = unpack(raw, C, check)
    need(set(originals) == set(names), 'Whole archived namespace read back')
    return {'schema': C.PROFILE + '.archive-report', 'archive': pin(raw),
            'members': {name: pin(originals[name]) for name in names},
            'expanded_bytes': sum(map(len, originals.values())),
            'complete_CRC_SHA_EOF': True, 'archive_path': str(target)}
