"""One fixed existing cloud job: bounded SQLite read-only transaction only.

No SDK/client/auth imports, cloud requests, Ledger construction or state update.
This observation cannot establish that an unobserved cloud execution never ran.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import sqlite3
import stat
import time

ROOT = Path('/home/qian-qi/.local/state/hepta-colab/jobs')
JOB = '63c872ab-21f3-4adf-9469-4df99c05f9e7'
KEY = 'ndu-colab-encoder-metadata-29c21622-v1'
PIN = '35a9a9e6a7114d3bb243b482660dcfc914b82f1e031cd6f5be01b9d306a351ec'
CODE = 'a03c594fa7c27b645073f531142bc842209b01ed03611e8fd5164be8c602cb30'
PAYLOAD = 'b4c34b8e15dbc2fbf3a5ab2182cb57f07879b715ef17a8166ad567d3cc855bd5'
RUNNER = '80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171'
MAX_EVENTS = 256

def require(v, message):
    if not v:
        raise ValueError(message)

def private_file(path):
    require(all(not p.is_symlink() for p in (path, *path.parents)), 'No symlink ledger path')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    info = os.fstat(fd)
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
            and info.st_nlink == 1 and not info.st_mode & 0o077, 'Existing private regular ledger')
    return fd, info

def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    start = time.monotonic()
    path = ROOT / 'jobs.sqlite3'
    fd, before = private_file(path)
    db = None
    auxiliary = []
    try:
        for suffix in ('-wal', '-shm', '-journal'):
            q = Path(str(path) + suffix)
            if q.exists():
                other, info = private_file(q)
                os.close(other)
                auxiliary.append({'suffix': suffix, 'bytes': info.st_size,
                                  'device': info.st_dev, 'inode': info.st_ino})
        # An active WAL must already have its shared-memory index. Never cause
        # creation of a missing auxiliary merely to perform this observation.
        suffixes = {r['suffix'] for r in auxiliary}
        require('-wal' not in suffixes or '-shm' in suffixes, 'Existing WAL index required')
        db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        columns = ('job_id,idempotency_key,profile_hash,payload_sha256,code_sha256,runner_sha256,'
                   'state,submit_attempts,endpoint,kernel_id,session_id,remote_dir,worker_pid,'
                   'worker_start_ticks,created_at,updated_at,dispatched_at,cancel_requested_at,error_code')
        rows = db.execute('SELECT ' + columns + ' FROM jobs WHERE job_id=? AND idempotency_key=?',
                          (JOB, KEY)).fetchall()
        require(len(rows) == 1, 'One original job and key')
        job = dict(rows[0])
        require((job['profile_hash'], job['code_sha256'], job['payload_sha256'], job['runner_sha256'])
                == (PIN, CODE, PAYLOAD, RUNNER), 'Original request and source identities')
        result = db.execute('SELECT seq,job_id,event,at,details_json FROM events WHERE job_id=? '
                            'ORDER BY seq LIMIT ?', (JOB, MAX_EVENTS + 1)).fetchall()
        require(len(result) <= MAX_EVENTS, 'Bounded complete original event history')
        events = []
        for row in result:
            require(time.monotonic() - start < 20, 'Read-only work boundary')
            value = dict(row)
            require(type(value['details_json']) is str and len(value['details_json'].encode()) <= 8192,
                    'Bounded original event details')
            # Preserve the exact stored JSON text; parsing is a second view.
            value['parsed_details'] = json.loads(value['details_json'])
            events.append(value)
        after = path.lstat()
        require((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino), 'Same ledger inode')
        out = {'schema': 'ndu.colab.original-metadata-job-events.v1', 'job': job, 'events': events,
               'complete_matching_events': True, 'max_events': MAX_EVENTS,
               'snapshot': 'SQLite mode=ro / query_only / one read transaction',
               'ledger': {'path': str(path), 'device': before.st_dev, 'inode': before.st_ino},
               'existing_auxiliary_metadata': auxiliary, 'cloud_calls': 0, 'scientific_calls': 0,
               'ledger_mutation_statements': 0, 'credentials_read': False,
               'absence_or_nonexecution_claimed': False}
        raw = (json.dumps(out, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        require(len(raw) <= 1 << 20, 'Bounded complete return')
        os.write(1, raw)
    finally:
        if db is not None:
            db.close()
        os.close(fd)

if __name__ == '__main__':
    main()
