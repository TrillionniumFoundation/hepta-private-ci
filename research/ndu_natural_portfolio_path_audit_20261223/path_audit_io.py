"""Bounded original-byte reads and create-only private audit evidence."""
import os
from pathlib import Path
import stat

from path_audit_model import canonical, digest, keys, need, parse, sha

ROOT = Path(__file__).resolve().parent
SOURCE_FILES = {
    'path_audit_model.py', 'path_audit.py', 'path_audit_io.py', 'audit_portfolio_paths.py',
    'path_fixture.py', 'qualify_paths.py', 'PROTOCOL.json', 'README_ZH.md',
}


def stamp(info):
    return [getattr(info, name) for name in
            ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')]


def read_original(path, cap, expected=None):
    path = Path(path).absolute()
    need(path.resolve() == path, 'Canonical original path without symlink parents')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
         'Bounded ordinary original file')
    with path.open('rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Opened the same original inode')
        raw = stream.read(cap + 1)
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Original unchanged during read')
    need(len(raw) == before.st_size and stamp(path.lstat()) == stamp(before), 'Complete stable original bytes')
    identity = dict(bytes=len(raw), sha256=sha(raw), stat=stamp(before))
    if expected is not None:
        need(type(expected) is dict and type(expected.get('bytes')) is int
             and expected['bytes'] == len(raw) and digest(expected.get('sha256'))
             and expected['sha256'] == identity['sha256'], 'External byte and SHA identity')
    return raw, identity


def read_sources(expected_sha256):
    need(digest(expected_sha256), 'External reader closure SHA')
    raw, identity = read_original(ROOT / 'SOURCE_MANIFEST.json', 65536)
    need(identity['sha256'] == expected_sha256, 'Exact independent reader closure')
    manifest = parse(raw, 65536)
    keys(manifest, ('schema', 'files'), 'source manifest')
    need(manifest['schema'] == 'independent-public-path-audit-source-v1'
         and type(manifest['files']) is dict and set(manifest['files']) == SOURCE_FILES,
         'Exact closed independent source namespace')
    words = {'SOURCE_MANIFEST.json': raw}
    identities = {'SOURCE_MANIFEST.json': identity}
    for name in sorted(SOURCE_FILES):
        words[name], identities[name] = read_original(ROOT / name, 262144, manifest['files'][name])
    return words, identities


class Output:
    def __init__(self, destination, input_roots):
        self.root = Path(destination).absolute()
        need(self.root.resolve() == self.root and not self.root.exists() and not self.root.is_symlink(),
             'New canonical output before creating directories')
        need(not self.root.is_relative_to(ROOT)
             and all(not self.root.is_relative_to(Path(path).resolve()) for path in input_roots),
             'Do not write inside source or original artifact directories')
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.attempts = {}
        self.intended_bytes = 0
        self.finalizing = False

    def write(self, name, raw, cap=1048576):
        need(type(name) is str and name.isascii() and not name.startswith('/') and '\\' not in name
             and all(part not in ('', '.', '..') for part in name.split('/')), 'Safe evidence member')
        need(name not in self.attempts and type(raw) is bytes and len(raw) <= cap, 'Create-only bounded complete evidence')
        limit, count = (32 * 1024**2, 64) if self.finalizing else (24 * 1024**2, 48)
        need(self.intended_bytes + len(raw) <= limit and len(self.attempts) < count,
             'Finite total retention limit with finalization reserve')
        wanted = dict(bytes=len(raw), sha256=sha(raw))
        self.attempts[name] = dict(intended=wanted, complete=False, durability_confirmed=False)
        self.intended_bytes += len(raw)
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(path.parent.resolve() == path.parent, 'No output parent symlink')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            need(stream.write(raw) == len(raw), 'Complete evidence write')
            stream.flush()
            os.fsync(stream.fileno())
        self.attempts[name].update(complete=True, durability_confirmed=True)
        return dict(name=name, **wanted)

    def json(self, name, value, cap=1048576):
        return self.write(name, canonical(value), cap)

    def inventory(self):
        rows, total, directories = {}, 0, 0
        def onerror(error):
            raise error
        for base, children, names in os.walk(self.root, followlinks=False, onerror=onerror):
            directories += 1
            need(directories <= 64, 'Bounded complete evidence directory walk')
            for child in children:
                need(stat.S_ISDIR((Path(base) / child).lstat().st_mode), 'No evidence directory symlink')
            for name in names:
                path = Path(base) / name
                _raw, identity = read_original(path, 32 * 1024**2)
                relative = path.relative_to(self.root).as_posix()
                rows[relative] = dict(bytes=identity['bytes'], sha256=identity['sha256'],
                                      attempt=self.attempts.get(relative))
                total += identity['bytes']
                need(len(rows) <= 64 and total <= 32 * 1024**2, 'Complete actual evidence within fixed cap')
        return dict(files=rows, bytes=total, files_count=len(rows),
                    absent_attempts=sorted(set(self.attempts) - set(rows)))

    def finish(self, require_complete):
        listing = self.inventory()
        if require_complete:
            need(listing['absent_attempts'] == [] and set(listing['files']) == set(self.attempts),
                 'All write attempts and actual files accounted for')
            for name, row in listing['files'].items():
                attempt = row['attempt']
                need(attempt is not None and attempt['complete'] is True
                     and attempt['durability_confirmed'] is True
                     and attempt['intended'] == {key: row[key] for key in ('bytes', 'sha256')},
                     'Every complete write remains exactly as intended')
        return self.json('OUTPUT_MANIFEST.json',
                         dict(schema='independent-public-path-audit-output-files-v1', **listing), 4 * 1024**2)
