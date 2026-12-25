"""Fixed complete artifact slots; atomic writes precede in-memory commit."""
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

PARTS = 14
PART_LIMIT = 3 * 1024**2
ENTRY_LIMIT = 2 * 1024**2
MANIFEST_LIMIT = 128 * 1024


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def atomic(path, raw):
    assert len(raw) <= PART_LIMIT
    temporary = path.with_name(path.name + '.pending')
    with temporary.open('xb') as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    sync_dir(path.parent)
    return {'file': path.name, **pin(raw)}


def zip_bytes(entries):
    manifest = {'schema': 'fixed-joint-law-evidence-part-v1',
                'entries': [{'name': name, **pin(raw)} for name, raw in entries.items()]}
    encoded = json_bytes(manifest)
    assert len(encoded) <= MANIFEST_LIMIT
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in entries.items():
            archive.writestr(name, raw)
        archive.writestr('MANIFEST.json', encoded)
    raw = stream.getvalue()
    return raw


class Evidence:
    def __init__(self, root):
        self.root = Path(root)
        self.entries = [dict() for _ in range(PARTS)]
        self.locations = {}
        self.current = 0
        self.parts = []
        empty = zip_bytes({})
        for index in range(PARTS):
            path = self.path(index)
            assert not path.exists()
            self.parts.append(atomic(path, empty))

    def path(self, index):
        return self.root / ('EVIDENCE_' + str(index).zfill(2) + '.zip')

    def add(self, name, raw, reserved=False):
        assert isinstance(raw, bytes) and len(raw) <= ENTRY_LIMIT
        assert type(name) is str and name not in self.locations and 1 <= len(name) <= 160
        assert name != 'MANIFEST.json' and '/' not in name and '\\' not in name
        first, last = (PARTS - 1, PARTS) if reserved else (self.current, PARTS - 1)
        for index in range(first, last):
            proposed = dict(self.entries[index])
            proposed[name] = raw
            if sum(map(len, proposed.values())) > PART_LIMIT - MANIFEST_LIMIT:
                continue
            zipped = zip_bytes(proposed)
            if len(zipped) > PART_LIMIT:
                continue
            part = atomic(self.path(index), zipped)
            self.entries[index] = proposed
            self.parts[index] = part
            result = {'part': index, 'name': name, **pin(raw)}
            self.locations[name] = result
            if not reserved:
                self.current = index
            return result
        raise ValueError('FROZEN_COMPLETE_EVIDENCE_CAP_EXHAUSTED')

    def inventory(self):
        return {'all_fixed_parts_required': True, 'parts': list(self.parts),
                'entries': list(self.locations.values()), 'reserved_failure_part': PARTS - 1}
