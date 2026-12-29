"""Bounded named-file I/O; the first exception is not replaced by cleanup."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback

META_KEYS = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink',
             'st_size', 'st_mtime_ns', 'st_ctime_ns')


def metadata(value):
    return [str(getattr(value, key)) for key in META_KEYS]


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(',', ':')) + '\n').encode('ascii')


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      allow_nan=False, separators=(',', ':')).encode('ascii')


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def parse(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key: ' + str(key))
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError('nonfinite JSON literal: ' + value)

    return json.loads(data, object_pairs_hook=pairs, parse_constant=nonfinite)


class Evidence:
    def __init__(self, root, began):
        self.root = Path(root)
        self.began = began
        self.deadline = began + 480
        self.first_error = None
        self.late_errors = []
        self.read_bytes = 0
        self.write_bytes = 0
        self.read_records = []
        self.output_records = []
        self.active_operation = None
        self.error_objects = {}

    def tick(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError('absolute shared endpoint deadline')

    def finalization(self):
        self.deadline = self.began + 570

    def failure(self, error, where):
        previous = self.error_objects.get(id(error))
        if previous is not None and previous[0] is error:
            return previous[1]
        item = {'type': type(error).__name__, 'message': str(error)[:8192],
                'where': where, 'traceback': ''.join(traceback.format_exception(
                    type(error), error, error.__traceback__))[-32768:]}
        if self.first_error is None:
            self.first_error = item
        else:
            self.late_errors.append(item)
        self.error_objects[id(error)] = (error, item)
        return item

    def close(self, fd, primary, where):
        try:
            os.close(fd)
        except BaseException as error:
            self.failure(error, where)
            if primary is None:
                primary = error
        return primary

    def read(self, path, expected=None, *, limit=2 * 1024 * 1024, keep=True):
        self.tick()
        path = str(path)
        row = {'path': path, 'started': True, 'complete': False,
               'bytes_read': 0, 'expected': expected}
        self.read_records.append(row)
        self.active_operation = {'operation': 'read', 'record': len(self.read_records)-1}
        fd = None
        primary = None
        pieces = []
        digest = hashlib.sha256()
        try:
            if os.path.realpath(path) != path:
                raise ValueError('read path must be its actual regular-file path')
            before = os.lstat(path)
            if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= limit:
                raise ValueError('named read type/size cap')
            row['metadata_before'] = metadata(before)
            if self.read_bytes + before.st_size > 256 * 1024 * 1024:
                raise ValueError('aggregate read byte cap')
            if expected is not None:
                if before.st_size != expected['bytes']:
                    raise ValueError('expected read byte count')
                if 'metadata_decimal' in expected and metadata(before) != expected['metadata_decimal']:
                    raise ValueError('original nine-field metadata identity changed')
                if 'metadata' in expected and any(getattr(before, key) != value
                                                  for key, value in expected['metadata'].items()):
                    raise ValueError('original declared metadata subset changed')
            fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
            if metadata(os.fstat(fd)) != metadata(before):
                raise ValueError('read descriptor identity mismatch')
            remaining = before.st_size
            while remaining:
                self.tick()
                block = os.read(fd, min(65536, remaining))
                if not block:
                    raise OSError('premature EOF on named input')
                self.read_bytes += len(block)
                row['bytes_read'] += len(block)
                digest.update(block)
                if keep:
                    pieces.append(block)
                remaining -= len(block)
            self.tick()
            extra = os.read(fd, 1)
            self.read_bytes += len(extra)
            row['bytes_read'] += len(extra)
            if extra:
                raise ValueError('named input grew during read')
            after = os.lstat(path)
            row['metadata_after'] = metadata(after)
            if (metadata(after) != metadata(before) or metadata(os.fstat(fd)) != metadata(before)
                    or os.path.realpath(path) != path):
                raise ValueError('named input changed during read')
            row['bytes'] = before.st_size
            row['sha256'] = digest.hexdigest()
            if expected is not None and row['sha256'] != expected['sha256']:
                raise ValueError('named input SHA256 mismatch')
        except BaseException as error:
            primary = error
            row['error'] = self.failure(error, 'read:' + path)
        finally:
            if fd is not None:
                primary = self.close(fd, primary, 'read_close:' + path)
        if primary is not None:
            raise primary
        row['complete'] = True
        self.active_operation = None
        return (b''.join(pieces) if keep else None), {
            'path': path, 'bytes': row['bytes'], 'sha256': row['sha256'],
            'metadata_decimal': row['metadata_after']}

    def special_maps(self):
        self.tick()
        row = {'path': '/proc/self/maps', 'started': True, 'complete': False,
               'bytes_read': 0, 'scope': 'process mappings, not an immutable file'}
        self.read_records.append(row)
        fd = None
        primary = None
        pieces = []
        try:
            fd = os.open('/proc/self/maps', os.O_RDONLY | os.O_CLOEXEC)
            while True:
                self.tick()
                block = os.read(fd, min(65536, 1048577-row['bytes_read']))
                if not block:
                    break
                row['bytes_read'] += len(block)
                self.read_bytes += len(block)
                if row['bytes_read'] > 1048576 or self.read_bytes > 256*1024*1024:
                    raise ValueError('mapping/read aggregate cap')
                pieces.append(block)
        except BaseException as error:
            primary = error
            row['error'] = self.failure(error, 'maps_read')
        finally:
            if fd is not None:
                primary = self.close(fd, primary, 'maps_close')
        if primary is not None:
            raise primary
        raw = b''.join(pieces)
        row.update(pin(raw))
        row['complete'] = True
        return raw

    def write(self, relative, value):
        self.tick()
        data = encoded(value)
        if len(data) > 8*1024*1024 or self.write_bytes + len(data) > 32*1024*1024:
            raise ValueError('output file/aggregate byte cap')
        name = Path(relative)
        if name.is_absolute() or '..' in name.parts or len(name.parts) > 2:
            raise ValueError('bounded relative output path')
        path = self.root / 'output' / name
        if not path.parent.is_dir():
            raise ValueError('output directory must be pre-created by owner')
        row = {'path': str(path), 'relative': relative, 'started': True,
               'complete': False, 'expected_bytes': len(data), 'written_bytes': 0}
        self.output_records.append(row)
        self.active_operation = {'operation': 'write', 'record': len(self.output_records)-1}
        fd = None
        primary = None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            while row['written_bytes'] < len(data):
                self.tick()
                offset = row['written_bytes']
                count = os.write(fd, memoryview(data)[offset:offset+65536])
                if count <= 0:
                    raise OSError('no progress on output write')
                row['written_bytes'] += count
                self.write_bytes += count
            self.tick()
            os.fsync(fd)
            row['metadata_decimal'] = metadata(os.fstat(fd))
        except BaseException as error:
            primary = error
            row['error'] = self.failure(error, 'write:' + relative)
        finally:
            if fd is not None:
                primary = self.close(fd, primary, 'write_close:' + relative)
        directory = None
        try:
            self.tick()
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
            os.fsync(directory)
        except BaseException as error:
            self.failure(error, 'directory_sync:' + relative)
            if primary is None:
                primary = error
        finally:
            if directory is not None:
                primary = self.close(directory, primary, 'directory_close:' + relative)
        if primary is not None:
            raise primary
        row.update(pin(data))
        row['complete'] = True
        self.active_operation = None
        return {key: row[key] for key in ('path', 'relative', 'bytes', 'sha256', 'metadata_decimal')}

    def summary(self):
        return {'read_bytes': self.read_bytes, 'write_bytes': self.write_bytes,
                'read_attempts': len(self.read_records),
                'read_completions': sum(r['complete'] for r in self.read_records),
                'output_attempts': len(self.output_records),
                'output_completions': sum(r['complete'] for r in self.output_records),
                'active_operation': self.active_operation}
