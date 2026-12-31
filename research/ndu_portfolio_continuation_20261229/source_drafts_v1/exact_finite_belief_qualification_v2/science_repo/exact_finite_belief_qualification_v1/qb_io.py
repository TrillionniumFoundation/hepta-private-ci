"""Create-only, bounded, fsynced qualification evidence."""
import hashlib
import json
import os
from pathlib import Path
from .qb_limits import MAX_FILE_BYTES, MAX_OUTPUT_BYTES, MAX_FILES, RESERVED_FINAL_BYTES


def raw_json(value):
    return (json.dumps(value, ensure_ascii=True, allow_nan=False,
        sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def protected_file(path, mode, action, secondary):
    stream = None
    primary = None
    traceback = None
    result = None
    try:
        stream = path.open(mode)
        result = action(stream)
    except BaseException as error:
        primary, traceback = error, error.__traceback__
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                if primary is None:
                    primary, traceback = error, error.__traceback__
                else:
                    try:
                        secondary.append({'stage': 'file.close', 'type': type(error).__name__,
                                          'message': str(error)[:512]})
                    except BaseException:
                        pass
    if primary is not None:
        raise primary.with_traceback(traceback)
    return result


def bounded_read(path, secondary):
    def consume(stream):
        pieces, size = [], 0
        while True:
            part = stream.read(65536)
            if not part:
                break
            size += len(part)
            if size > MAX_FILE_BYTES:
                raise ValueError('EVIDENCE_FILE_TOO_LARGE')
            pieces.append(part)
        return b''.join(pieces)
    return protected_file(path, 'rb', consume, secondary)


def file_identity(path, secondary):
    raw = bounded_read(path, secondary)
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


class Evidence:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        self.bytes_reserved = 0
        self.files_attempted = set()
        self.identities = {}
        self.partial_rows = 0
        self.retention_errors = []
        self.json_encodings = 0

    def path(self, relative):
        if type(relative) is not str or relative.startswith('/') or '..' in Path(relative).parts:
            raise ValueError('EVIDENCE_PATH')
        if not relative or len(relative) > 160:
            raise ValueError('EVIDENCE_PATH')
        path = self.root / relative
        if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != self.root.parent):
            raise ValueError('EVIDENCE_SYMLINK')
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        return path

    def reserve(self, relative, length, final=False):
        if type(length) is not int or length < 0 or length > MAX_FILE_BYTES:
            raise ValueError('EVIDENCE_ITEM_CAP')
        if relative not in self.files_attempted:
            if len(self.files_attempted) >= MAX_FILES:
                raise ValueError('EVIDENCE_FILE_COUNT')
            self.files_attempted.add(relative)
        cap = MAX_OUTPUT_BYTES if final else MAX_OUTPUT_BYTES - RESERVED_FINAL_BYTES
        self.bytes_reserved += length
        if self.bytes_reserved > cap:
            raise ValueError('EVIDENCE_TOTAL_CAP')

    def put(self, relative, raw, final=False):
        if type(raw) is not bytes:
            raise TypeError('EVIDENCE_BYTES')
        self.reserve(relative, len(raw), final)
        path = self.path(relative)
        def write(stream):
            if stream.write(raw) != len(raw):
                raise OSError('SHORT_EVIDENCE_WRITE')
            stream.flush()
            os.fsync(stream.fileno())
        protected_file(path, 'xb', write, self.retention_errors)
        row = dict(relative_path=relative, bytes=len(raw),
                   sha256=hashlib.sha256(raw).hexdigest())
        self.identities[relative] = row
        return row

    def json(self, relative, value, final=False):
        self.json_encodings += 1
        return self.put(relative, raw_json(value), final)

    def append(self, value):
        relative = 'CANDIDATE_PARTIAL.jsonl'
        self.json_encodings += 1
        raw = raw_json(value)
        self.reserve(relative, len(raw))
        path = self.path(relative)
        if path.exists() and path.stat().st_size + len(raw) > MAX_FILE_BYTES:
            raise ValueError('PARTIAL_ITEM_CAP')
        def write(stream):
            if stream.write(raw) != len(raw):
                raise OSError('SHORT_PARTIAL_WRITE')
            stream.flush()
            os.fsync(stream.fileno())
        protected_file(path, 'ab', write, self.retention_errors)
        self.partial_rows += 1
        row = dict(relative_path=relative, **file_identity(path, self.retention_errors))
        self.identities[relative] = row
        return row

    def read(self, row):
        path = self.path(row['relative_path'])
        raw = bounded_read(path, self.retention_errors)
        if {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} != {
                k: row[k] for k in ('bytes', 'sha256')}:
            raise ValueError('EVIDENCE_IDENTITY_CHANGED')
        return raw

    def seal(self, relative, rows, stage, calls):
        for row in rows:
            self.read(row)
        return self.json(relative, {'schema': 'hepta.finite-belief.evidence-seal.v1',
            'stage': stage, 'update_calls': calls, 'files': rows})

    def inventory(self):
        rows = []
        entries = 0
        for path in self.root.rglob('*'):
            entries += 1
            if entries > MAX_FILES + 40:
                raise ValueError('OUTPUT_ENTRY_COUNT')
            if path.is_symlink():
                raise ValueError('OUTPUT_SYMLINK')
            if path.is_file():
                relative = path.relative_to(self.root).as_posix()
                rows.append(dict(relative_path=relative, **file_identity(path, self.retention_errors)))
                if len(rows) > MAX_FILES:
                    raise ValueError('OUTPUT_FILE_COUNT')
        total = sum(row['bytes'] for row in rows)
        if total > MAX_OUTPUT_BYTES:
            raise ValueError('OUTPUT_TOTAL_BYTES')
        return sorted(rows, key=lambda row: row['relative_path']), total

    def finish_manifest(self):
        rows, total = self.inventory()
        value = {'schema': 'hepta.finite-belief.artifact-manifest.v1',
            'files_excluding_self': rows, 'files_including_self': len(rows) + 1,
            'bytes_excluding_self': total, 'bytes_including_self': 0,
            'self_identity_external': True, 'maximum_files': MAX_FILES,
            'maximum_total_bytes': MAX_OUTPUT_BYTES}
        for _ in range(8):
            self.json_encodings += 1
            raw = raw_json(value)
            count = total + len(raw)
            if value['bytes_including_self'] == count:
                break
            value['bytes_including_self'] = count
        else:
            raise ValueError('MANIFEST_SIZE_FIXPOINT')
        if count > MAX_OUTPUT_BYTES or len(rows) + 1 > MAX_FILES:
            raise ValueError('INCLUSIVE_OUTPUT_CAP')
        return self.put('ARTIFACT_MANIFEST.json', raw, final=True)
