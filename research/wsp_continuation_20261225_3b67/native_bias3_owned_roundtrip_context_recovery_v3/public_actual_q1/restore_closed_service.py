"""Prepare-only exact qualified-service copier; no Hepta import or open."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import sqlite3
import stat
import zipfile

PREFIX = 'prepared_rog_v1/run_q1/service/'
ARCHIVE = {'bytes': 1314622, 'sha256':
    'b8a806f5bd316c2d4600da7958203e7228a511fba35183875dd3cccb5171e7aa'}
METADATA = {'bytes': 15502, 'sha256':
    '00f38576e031f8694678575e4bbc48c69c0178f88a6d189feb12fb805b453bea'}


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    need(type(raw) is bytes, 'original immutable bytes required')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def snapshot(root):
    result = {}
    fields = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns,
                        x.st_mode, x.st_nlink)
    for p in sorted(root.rglob('*')):
        before = p.lstat()
        need(not stat.S_ISLNK(before.st_mode), 'no service symlink')
        if stat.S_ISDIR(before.st_mode):
            continue
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size <= 8 << 20, 'bounded single-link file')
        raw = p.read_bytes()
        need(fields(before) == fields(p.lstat()) and len(raw) == before.st_size,
             'stable restored file')
        result[str(p.relative_to(root))] = pin(raw)
    return result


def restore(archive_raw, metadata_raw, destination):
    need(pin(archive_raw) == ARCHIVE and pin(metadata_raw) == METADATA,
         'actual patch service archive and metadata')
    contract = json.loads(metadata_raw)
    need(contract['schema'] == 'hepta.bias3-owned.qualified-closed-service-metadata.v1'
         and contract['archive'] == ARCHIVE and contract['archive_service_prefix'] == PREFIX
         and contract['archive_and_sqlite_bytes_after_equal'] is True, 'preparation identity')
    expected = contract['members']
    need(type(expected) is dict and len(expected) == contract['member_count'] == 66
         and sum(x['bytes'] for x in expected.values()) == contract['total_bytes'] == 2946831,
         'actual complete 66-file service extent')
    need(set(n for n in expected if not n.startswith('artifacts/')) == {'state.sqlite3'},
         'closed database plus immutable artifacts')
    target = Path(destination)
    need(target.is_absolute() and target.parent.resolve(strict=True) == target.parent
         and not target.exists(), 'fresh ordinary service directory')
    target.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)), 'no duplicate archive member')
        actual = {x[len(PREFIX):] for x in names if x.startswith(PREFIX) and not x.endswith('/')}
        need(actual == set(expected), 'complete service member set')
        for suffix in sorted(expected):
            relative = PurePosixPath(suffix)
            need(not relative.is_absolute() and all(x not in ('', '.', '..') for x in relative.parts)
                 and str(relative) == suffix, 'canonical relative service member')
            member = archive.getinfo(PREFIX + suffix)
            need(not member.is_dir() and stat.S_ISREG(member.external_attr >> 16),
                 'archived ordinary service file')
            raw = archive.read(member)
            need(pin(raw) == expected[suffix], 'original service bytes')
            path = target.joinpath(*relative.parts)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            path.chmod(0o600)
    before = snapshot(target)
    need(before == expected, 'restored source namespace')
    db = sqlite3.connect('file:' + str(target / 'state.sqlite3') + '?mode=ro&immutable=1', uri=True)
    try:
        sql = {'empty_namespace_counts': {t: db.execute('SELECT count(*) FROM ' + t).fetchone()[0]
               for t in ('slots', 'versions', 'leases')},
               'request_states': [list(x) for x in db.execute('SELECT state,count(*) FROM requests GROUP BY state')],
               'execution_budgets': [list(x) for x in db.execute('SELECT used_native_ns,owner FROM execution_budgets')],
               'owned_tables': [x[0] for x in db.execute(
                   "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'hia_owned_%'")]}
    finally:
        db.close()
    need(sql == contract['read_only_sql'], 'exact actual closed service metadata')
    after = snapshot(target)
    need(after == before and pin(archive_raw) == ARCHIVE and pin(metadata_raw) == METADATA,
         'unchanged original inputs and restored bytes')
    return {'schema': 'hepta.bias3-owned.service-restore-receipt.v1', 'passed': True,
            'archive': ARCHIVE, 'metadata': METADATA, 'members': after, 'read_only_sql': sql,
            'source_copy_only': True, 'Hepta_imports_or_calls': 0,
            'original_qualification_modified': False}
