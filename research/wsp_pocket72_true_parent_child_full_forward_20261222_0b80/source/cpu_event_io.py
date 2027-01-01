"""Bounded byte IO for one CPU event; no model import."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

def need(ok, code):
    if not ok: raise ValueError(code)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def jb(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()

def identity(s):
    return {key: getattr(s, key) for key in ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_uid',
            'st_gid', 'st_nlink', 'st_mtime_ns', 'st_ctime_ns')}

def read_pin(path, pin, cap, *, retain=True):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid in (0, 1000) and not before.st_mode & 0o022
             and before.st_size == pin['bytes'] <= cap, 'PINNED_REGULAR_EXTENT')
        h = hashlib.sha256(); chunks = []; count = 0
        while True:
            block = stream.read(min(65536, pin['bytes'] - count + 1))
            if not block: break
            count += len(block); need(count <= pin['bytes'], 'PINNED_READ_OVERSIZE'); h.update(block)
            if retain: chunks.append(block)
        after = os.fstat(stream.fileno())
    need(identity(before) == identity(after) and count == pin['bytes']
         and h.hexdigest() == pin['sha256'], 'STABLE_PINNED_BYTES')
    return b''.join(chunks) if retain else {'bytes': count, 'identity': identity(after)}

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def new_file(path, raw, cap=1 << 20):
    need(len(raw) <= cap, 'NEW_FILE_CAP')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as out: out.write(raw); out.flush(); os.fsync(out.fileno())
    fsync_dir(Path(path).parent)
    return {'name': Path(path).name, 'bytes': len(raw), 'sha256': sha(raw)}

def unpack_source(path, destination, inventory):
    need(len(inventory) == 20 and sum(x['bytes'] for x in inventory) <= 512 << 10, 'SOURCE_PACK_SCOPE')
    expected = {x['name']: x for x in inventory}; need(len(expected) == 20, 'SOURCE_UNIQUE')
    destination.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(path) as archive:
        rows = archive.infolist()
        need(len(rows) == 20 and {r.filename for r in rows} == set(expected) and not archive.comment,
             'SOURCE_EXACT_NAMESPACE')
        for row in rows:
            rel = PurePosixPath(row.filename); pin = expected[row.filename]
            need(not rel.is_absolute() and '..' not in rel.parts and '\\' not in row.filename
                 and 1 <= len(rel.parts) <= 3 and not row.is_dir()
                 and stat.S_ISREG(row.external_attr >> 16) and not row.flag_bits & 1
                 and row.compress_type == zipfile.ZIP_STORED and row.file_size == pin['bytes'] <= 128 << 10,
                 'SOURCE_MEMBER_CONTRACT')
            raw = archive.read(row); need(sha(raw) == pin['sha256'], 'SOURCE_MEMBER_SHA')
            target = destination.joinpath(*rel.parts); target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            new_file(target, raw, 128 << 10)
    fsync_dir(destination)

def verify_overlay(root, manifest):
    rows = manifest['files']; need(len(rows) <= 20000 and sum(r['bytes'] for r in rows) <= 256 << 20,
                                   'OVERLAY_TOTAL_CAP')
    names = set(); total = 0
    for row in rows:
        rel = PurePosixPath(row['name'])
        need(not rel.is_absolute() and '..' not in rel.parts and '\\' not in row['name']
             and row['name'] not in names and len(rel.parts) <= 16, 'OVERLAY_NAMESPACE')
        names.add(row['name']); read_pin(root.joinpath(*rel.parts), row, 32 << 20, retain=False)
        total += row['bytes']
    return {'files': len(rows), 'bytes': total, 'complete_all_declared_files': True,
            'namespace_not_exhaustively_inventoried': True}

def cache_snapshot(root):
    if not root.exists(): return {'exists': False, 'files': [], 'bytes': 0, 'directories': 0}
    stack = [(root, 0)]; discovered = 1; files = []; total = 0
    while stack:
        path, depth = stack.pop()
        with os.scandir(path) as entries:
            for entry in entries:
                st = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(st.st_mode):
                    need(discovered + 1 <= 128 and depth + 1 <= 8, 'CACHE_DISCOVERY_CAP')
                    discovered += 1; stack.append((Path(entry.path), depth + 1))
                else:
                    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == 1000
                         and len(files) < 256 and st.st_size <= 1 << 20 and total + st.st_size <= 2 << 20,
                         'CACHE_TERMINAL_CAP')
                    total += st.st_size; files.append({'name': str(Path(entry.path).relative_to(root)),
                                                       'bytes': st.st_size})
    return {'exists': True, 'files': files, 'bytes': total, 'directories': discovered,
            'scope': 'Observed terminal inventory, not a reserved hard cache cap'}

def event_snapshot(root):
    """Terminal 70MiB check reserves two <=1MiB controller files inside72MiB."""
    stack = [(root, 0)]; discovered = 1; files = []; total = 0
    while stack:
        path, depth = stack.pop()
        with os.scandir(path) as entries:
            for entry in entries:
                s = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):
                    need(discovered + 1 <= 256 and depth + 1 <= 8, 'EVENT_DIRECTORY_CAP')
                    discovered += 1; stack.append((Path(entry.path), depth + 1))
                else:
                    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == 1000
                         and len(files) < 4094 and s.st_size <= 32 << 20
                         and total + s.st_size <= 70 << 20, 'EVENT_TERMINAL_SIZE_CAP')
                    total += s.st_size
                    files.append({'name': str(Path(entry.path).relative_to(root)), 'bytes': s.st_size})
    return {'files': files, 'bytes_before_two_reserved_final_files': total,
            'directories': discovered, 'reserved_final_controller_bytes': 2 << 20,
            'event_final_total_bound_bytes': 72 << 20,
            'scope': 'Terminal acceptance with two explicit final-file reservations, not a live shared write quota'}
