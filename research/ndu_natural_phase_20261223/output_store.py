"""Private bounded create-only scientific originals and failure manifest."""
import hashlib
import json
import os
from pathlib import Path
import time

RAW_CAP = 94*1024**2
FINAL_RESERVE = 3*1024**2
MAX_FILES = 4500


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


class Store:
    def __init__(self, root, seconds):
        self.root = Path(root)
        if (not self.root.is_absolute() or self.root.parent.resolve() != self.root.parent
                or not 0 < seconds <= 576):
            raise ValueError('Canonical fresh output / bounded deadline required')
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.deadline = time.monotonic()+seconds
        self.total, self.files = 0, {}

    def check(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError('Cooperative scientific deadline')

    def write(self, name, raw, cap, final=False):
        if not final:
            self.check()
        if (not isinstance(raw, bytes) or not name.isascii() or len(name.encode()) > 128
                or name.startswith('/') or any(p in ('', '.', '..') for p in name.split('/'))
                or len(raw) > min(cap, 4*1024**2)):
            raise ValueError('Bounded relative output bytes required')
        item = dict(name=name, bytes=len(raw), sha256=sha(raw))
        if name in self.files:
            if self.files[name] != item or (self.root/name).read_bytes() != raw:
                raise ValueError('Content-addressed duplicate is not byte-identical')
            return item
        ceiling = RAW_CAP if final else RAW_CAP-FINAL_RESERVE
        if len(self.files) >= MAX_FILES or self.total+len(raw) > ceiling:
            raise ValueError('Output count/byte budget exceeded')
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        # A hard kill can leave an incomplete fresh file: collect the actual
        # directory too, never treat this completed-file index as all contents.
        with path.open('xb') as f:
            os.chmod(path, 0o600)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        self.files[name] = item
        self.total += len(raw)
        return item

    def json(self, name, value, cap=262144, final=False):
        return self.write(name, canonical(value), cap, final)

    def finish(self, report):
        report.update(completed_file_count=len(self.files), completed_file_bytes=self.total,
                      raw_cap_bytes=RAW_CAP, zip_header_reserve_bytes=2*1024**2,
                      private_scientific_outputs=True)
        result = self.json('verification.json', report, 262144, final=True)
        self.json('ARTIFACT_MANIFEST.json', dict(
            schema='natural-phase-artifact-manifest-v1', files=list(self.files.values()),
            verification_sha256=result['sha256'], bytes_before_manifest=self.total,
            count_before_manifest=len(self.files), partial_files_require_directory_collection=True),
            2*1024**2, final=True)
