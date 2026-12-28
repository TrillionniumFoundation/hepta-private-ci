"""Create-only streamed math records and a fully checked stored archive."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile
from literal_words import need
from outer_budget import ZIP_CAP

FILE_CAP, MATH_CAP = 4 << 20, 320 << 20
RECORD_COUNT, OUTPUT_CAP = 300, 584 << 20


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(v):
    return (json.dumps(v, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode()


def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_nlink, s.st_uid, s.st_gid)


class MathRecords:
    def __init__(self, root, budget):
        self.root = Path(root); self.budget = budget
        need(self.root.parent.is_dir() and not self.root.exists(), 'New math record directory')
        self.root.mkdir(mode=0o700); self.sync(self.root.parent)
        self.records = []; self.bytes = 0; self.read_bytes = 0; self.zip_returned_bytes = 0
        self.journal = self.root / 'ACKS.jsonl'
        fd = os.open(self.journal, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try: os.fsync(fd)
        finally: os.close(fd)
        self.sync(self.root)

    def sync(self, path):
        self.budget.check()
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try: os.fsync(fd)
        finally: os.close(fd)
        self.budget.check()

    def read(self, path, cap, *, raw=True):
        self.budget.check()
        p = Path(path); fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        parts = []; size = 0; digest = hashlib.sha256()
        try:
            a = os.fstat(fd)
            need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_uid == os.getuid()
                 and a.st_size <= cap, 'Bounded owned single-link original')
            while True:
                self.budget.check(); b = os.read(fd, 1 << 20)
                if not b: break
                size += len(b); self.read_bytes += len(b)
                need(size <= cap and self.read_bytes <= 4 << 30, 'Complete aggregate read cap'); digest.update(b)
                if raw: parts.append(b)
            z = os.fstat(fd)
        finally: os.close(fd)
        need(token(a) == token(z) == token(p.lstat()) and size == a.st_size, 'Stable full EOF')
        return b''.join(parts) if raw else {'bytes': size, 'sha256': digest.hexdigest()}

    def put(self, path, data):
        p = Path(path)
        need(type(data) is bytes and len(data) <= FILE_CAP and p.parent.is_dir(), 'Bounded retained raw bytes')
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            offset = 0
            while offset < len(data):
                self.budget.check(); n = os.write(fd, data[offset:offset + (1 << 20)])
                need(n > 0, 'Write progress'); offset += n
            os.fsync(fd)
        finally: os.close(fd)
        self.sync(p.parent)
        need(self.read(p, max(1, len(data))) == data, 'Whole retained byte readback before ACK')
        return pin(data)

    def retain(self, sequence, label, raw):
        need(type(sequence) is int and sequence == len(self.records) and sequence < RECORD_COUNT
             and type(label) is str and 0 < len(label) <= 160, 'Contiguous original math call sequence')
        need(self.bytes + len(raw) <= MATH_CAP, 'Fixed total math evidence cap')
        name = '%04d.original' % sequence
        desc = self.put(self.root / name, raw)
        row = {'sequence': sequence, 'label': label, 'name': name, **desc}
        line = canonical(row)
        fd = os.open(self.journal, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
        try:
            offset = 0
            while offset < len(line):
                self.budget.check(); n = os.write(fd, line[offset:])
                need(n > 0, 'Journal append progress'); offset += n
            os.fsync(fd)
        finally: os.close(fd)
        rows = self.read(self.journal, 256 << 10).splitlines()
        need(len(rows) == sequence + 1 and rows[-1] == line.rstrip(b'\n'), 'Durable sequence journal')
        self.records.append(row); self.bytes += len(raw)
        return {'sequence': sequence, **desc, 'durable': True}

    def archive(self, output):
        output = Path(output)
        inventory = {}; total = 0
        for p in sorted(output.rglob('*')):
            self.budget.check()
            if p.is_dir():
                need(not p.is_symlink(), 'No evidence directory alias'); continue
            need(not p.is_symlink() and p.name not in ('ORIGINALS.zip', 'RECEIPT.json'),
                 'Pre-archive finite evidence namespace')
            rel = p.relative_to(output).as_posix(); q = PurePosixPath(rel)
            need(not q.is_absolute() and '..' not in q.parts and '\\' not in rel, 'Canonical member')
            d = self.read(p, 128 << 20, raw=False)
            total += d['bytes']; need(total <= OUTPUT_CAP and len(inventory) < 8192, 'Complete evidence cap')
            inventory[rel] = d
        manifest = canonical({'files': inventory, 'total_bytes': total, 'math_records': len(self.records)})
        self.put(output / 'FILE_MANIFEST.json', manifest)
        inventory['FILE_MANIFEST.json'] = pin(manifest)
        zpath = output / 'ORIGINALS.zip'
        with zipfile.ZipFile(zpath, 'x', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for name, wanted in inventory.items():
                raw = self.read(output / name, 128 << 20)
                need(pin(raw) == wanted, 'Original member stable before ZIP write')
                zi = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
                zi.external_attr = (stat.S_IFREG | 0o400) << 16
                z.writestr(zi, raw)
                need(zpath.stat().st_size <= ZIP_CAP, 'Complete archive byte cap')
        fd = os.open(zpath, os.O_RDONLY | os.O_NOFOLLOW)
        try: os.fsync(fd)
        finally: os.close(fd)
        self.sync(output)
        identity = self.read(zpath, ZIP_CAP, raw=False)
        with zipfile.ZipFile(zpath) as z:
            need(z.namelist() == list(inventory) and not z.comment, 'Exact full ZIP namespace')
            for name, wanted in inventory.items():
                self.budget.check(); n = 0; h = hashlib.sha256()
                with z.open(name) as member:
                    while True:
                        self.budget.check(); raw = member.read(1 << 20)
                        if not raw: break
                        n += len(raw); self.zip_returned_bytes += len(raw)
                        need(n <= wanted['bytes'] and self.zip_returned_bytes <= OUTPUT_CAP + FILE_CAP,
                             'Member and complete ZIP returned-byte caps'); h.update(raw)
                need({'bytes': n, 'sha256': h.hexdigest()} == wanted, 'Whole member CRC/EOF/SHA')
        return {'path': str(zpath), **identity, 'members': len(inventory), 'whole_members_checked': True,
                'own_file_read_bytes': self.read_bytes, 'own_zip_returned_bytes': self.zip_returned_bytes}
