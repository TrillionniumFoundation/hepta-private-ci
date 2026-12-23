"""Bounded file helpers for the independently named Kaggle attempt."""
import hashlib
import json
import os
from pathlib import Path
import stat
from kaggle_contract import need, pin


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def unique(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, 'DUPLICATE_JSON_KEY'); out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))


def stat_key(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read(path, cap, expected=None, *, private=False):
    path = Path(path)
    need(path.is_absolute() and path.parent.resolve(strict=True) == path.parent, 'READ_PARENT_CANONICAL')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, 'READ_REGULAR_BOUNDED')
        if private:
            need(before.st_uid == os.geteuid() and before.st_nlink == 1
                 and not before.st_mode & 0o077, 'READ_OWN_PRIVATE_FILE')
        chunks = []; size = 0
        while True:
            block = os.read(fd, min(65536, cap + 1 - size))
            if not block: break
            size += len(block); need(size <= cap, 'READ_SIZE_CAP'); chunks.append(block)
        raw = b''.join(chunks)
        need(stat_key(before) == stat_key(os.fstat(fd)) and len(raw) == before.st_size,
             'READ_FD_CHANGED')
    finally:
        os.close(fd)
    if expected is not None: need(pin(raw) == expected, 'READ_CONTENT_PIN')
    return raw


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def names_bounded(path, cap):
    result = set()
    with os.scandir(path) as entries:
        for entry in entries:
            need(len(result) < cap and entry.name not in result, 'DIRECTORY_ENTRY_CAP')
            result.add(entry.name)
    return result


def new_file(path, raw, cap):
    need(type(raw) is bytes and len(raw) <= cap, 'WRITE_CAP')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view); need(count > 0, 'WRITE_PROGRESS'); view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    fsync_dir(Path(path).parent)
    need(read(Path(path), cap, private=True) == raw, 'WRITE_READBACK')
    return pin(raw)


def copy_input_inventory(source, destination, inventory):
    records = []
    for name, expected in sorted(inventory.items()):
        raw = read(source / name, expected['bytes'], expected)
        stored = new_file(destination / name, raw, expected['bytes'])
        records.append({'name': name, **stored})
    fsync_dir(destination)
    return records


def verify_inventory(source, destination, inventory):
    records = []
    need(names_bounded(destination, 7) == set(inventory), 'OWN_INPUT_DIRECTORY_SHAPE')
    for name, expected in sorted(inventory.items()):
        original = read(source / name, expected['bytes'], expected)
        copied = read(destination / name, expected['bytes'], expected, private=True)
        need(original == copied, 'INPUT_COPY_CHANGED')
        records.append({'name': name, **expected})
    return records
