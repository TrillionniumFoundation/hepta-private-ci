"""Positive SQLite prepare-count and transaction-state checks on disposable local databases."""
import ctypes as ct
import fcntl
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent
lib = ct.CDLL('libsqlite3.so.0')
ptr, int32, cstring = ct.c_void_p, ct.c_int, ct.c_char_p


def api(name, result, *args):
    fn = getattr(lib, 'sqlite3_' + name)
    fn.restype, fn.argtypes = result, args
    return fn


version = api('libversion', cstring)
source = api('sourceid', cstring)
open_db = api('open_v2', int32, cstring, ct.POINTER(ptr), int32, cstring)
close_db = api('close', int32, ptr)
prepare = api('prepare_v3', int32, ptr, cstring, int32, ct.c_uint, ct.POINTER(ptr), ct.POINTER(cstring))
finish = api('finalize', int32, ptr)
step = api('step', int32, ptr)
reset = api('reset', int32, ptr)
clear = api('clear_bindings', int32, ptr)
bind = api('bind_blob', int32, ptr, int32, cstring, int32, ptr)
bind_count = api('bind_parameter_count', int32, ptr)
columns = api('column_count', int32, ptr)
kind = api('column_type', int32, ptr, int32)
num = api('column_int64', ct.c_int64, ptr, int32)
blob = api('column_blob', ptr, ptr, int32)
size = api('column_bytes', int32, ptr, int32)
status = api('stmt_status', int32, ptr, int32, int32)
state = api('txn_state', int32, ptr, cstring)
changed = api('total_changes64', ct.c_int64, ptr)
busy = api('busy_timeout', int32, ptr, int32)
message = api('errmsg', cstring, ptr)
ROW, DONE = 100, 101
NONE, READ, WRITE = 0, 1, 2
REPREPARE = 5
PERSISTENT = 1


def check(ok, why):
    if not ok:
        raise ValueError(why)


def extract(text, match):
    rows = re.findall(match, text)
    check(len(rows) == 1, match)
    return rows[0]


def sql(text):
    queries = dict(schema=extract(text, r'"(SELECT type,substr\(name,[^"]+)"'),
                   meta=extract(text, r'"(SELECT substr\(context,[^"]+)"'),
                   row=extract(text, r'"(SELECT substr\(sequence,[^"]+)"'),
                   ddl_meta=extract(text, r'"(CREATE TABLE discovery_meta[^"]+)"'),
                   ddl_rows=extract(text, r'"(CREATE TABLE discovery_providers[^"]+)"'),
                   init=extract(text, r'"(INSERT INTO discovery_meta[^"]+)"'),
                   insert=extract(text, r'"(INSERT INTO discovery_providers[^"]+)"'),
                   counts=extract(text, r'"(SELECT count\(\*\),coalesce[^"]+)"'),
                   clock=extract(text, r'"(UPDATE discovery_meta[^"]+)"'),
                   update=extract(text, r'"(UPDATE discovery_providers[^"]+)"'))
    return queries


OLD, NEW = [(D/f).read_text() for f in ['before.rs', 'directory.rs']]
Q = sql(NEW)
check(sql(OLD) == Q, 'identical SQL')
CACHED = {Q['schema'], Q['meta'], Q['row']}
check(set(re.findall(r'prepare_cached\("([^"]+)"\)', NEW)) == CACHED, 'candidate cache')
check('prepare_cached(' not in OLD, 'baseline cache')
check('let readback = db.transaction()?;\n        validate_schema(&readback)?;' in NEW, 'cold read snapshot')
ints = lambda n: n.to_bytes(8, 'big')
context = bytes(range(128))
clock = ints(1700000000)
origin = b'\x04' + bytes(12) + bytes([127,0,0,1])
prefix = origin[:-1] + b'\0'
# Synthetic fixed-length SQLite fields only. No networking or signed-record claim.
def fields(key, seq):
    return (bytes([key])*32, bytes([key+2])*32, ints(seq), bytes([key+seq])*335, bytes([key+seq+1])*32, origin, prefix)


class Database:
    def __init__(self, path, cache):
        self.path = path
        self.fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(os.path.samestat(os.stat(path), os.fstat(self.fd)), 'identity')
        self.db = ptr()
        self.cache = cache
        self.plans = {}
        self.ok(open_db(os.fsencode(path), ct.byref(self.db), 2|0x01000000, None))
        self.ok(busy(self.db, 100))
        self.measures = {}
        self.focus('init')

    def focus(self, name):
        self.c = Counter(prepare=0, select_prepare=0, select_step=0, hit=0, auto_reprepare=0, read_started=0)
        self.measures[name] = self.c

    def txn(self):
        return state(self.db, b'main')

    def ok(self, rc):
        if rc:
            raise ValueError((rc, message(self.db)))

    def val(self, statement, col):
        typ = kind(statement, col)
        if typ == 1:
            return num(statement, col)
        if typ in (3,4):
            data = ct.string_at(blob(statement, col), size(statement, col))
            return data.decode() if typ == 3 else data
        check(typ == 5, 'column type')
        return None

    def run(self, query, *args):
        before = self.txn()
        cached = self.cache and query in CACHED
        st = self.plans.get(query)
        if st is None:
            st, tail = ptr(), cstring()
            self.ok(prepare(self.db, query.encode(), -1, PERSISTENT if cached else 0, ct.byref(st), ct.byref(tail)))
            self.c['prepare'] += 1
            self.c['select_prepare'] += int(query in CACHED)
            if cached:
                self.plans[query] = st
        else:
            self.c['hit'] += 1
        check(bind_count(st) == len(args), 'number of bindings')
        for i, value in enumerate(args, 1):
            self.ok(bind(st, i, value, len(value), ptr(-1)))
        rows, seen = [], False
        self.c['select_step'] += int(query in CACHED)
        while True:
            rc = step(st)
            seen |= self.txn() == READ
            if rc == DONE:
                break
            if rc != ROW:
                self.ok(rc)
            rows.append(tuple(self.val(st, j) for j in range(columns(st))))
        self.c['read_started'] += int(before == NONE and seen)
        self.c['auto_reprepare'] += status(st, REPREPARE, 1)
        self.ok(reset(st))
        self.ok(clear(st))
        if not cached:
            self.ok(finish(st))
        return rows

    def close(self):
        check(self.txn() == NONE, 'dangling snapshot')
        for st in self.plans.values():
            self.ok(finish(st))
        self.ok(close_db(self.db))
        check(os.path.samestat(os.stat(self.path), os.fstat(self.fd)), 'identity')
        os.close(self.fd)


def validate(d):
    q = d.run
    for name, expected in [('application_id', 0x43445031), ('user_version',1), ('journal_mode','delete'),
                           ('page_size',4096), ('max_page_count',4096), ('page_count',4)]:
        check(q('PRAGMA '+name) == [(expected,)], name)
    check(q(Q['schema']) == [('table','discovery_meta_v1','discovery_meta_v1', Q['ddl_meta']),
                            ('table','discovery_providers_v1','discovery_providers_v1', Q['ddl_rows']),
                            ('index','sqlite_autoindex_discovery_providers_v1_1','discovery_providers_v1',None)], 'live schema')



def metadata(d, revision):
    check(d.run(Q['meta']) == [(context, clock, ints(revision))], 'metadata')


def configure(d, snapshot, new, revision):
    q = d.run
    q('PRAGMA trusted_schema=OFF')
    q('PRAGMA application_id')
    q('PRAGMA user_version')
    if new:
        check(q('SELECT count(*) FROM sqlite_schema') == [(0,)], 'empty')
        for statement in ('PRAGMA page_size=4096', 'PRAGMA journal_mode=DELETE', 'PRAGMA synchronous=FULL',
                          'BEGIN IMMEDIATE', Q['ddl_meta'], Q['ddl_rows'], 'PRAGMA application_id=0x43445031',
                          'PRAGMA user_version=1'):
            q(statement)
        q(Q['init'], context, clock, ints(0))
        q('COMMIT')
        parent = os.open(d.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    for statement in ('PRAGMA synchronous=FULL','PRAGMA max_page_count=4096','PRAGMA cache_size=-2048','PRAGMA mmap_size=0'):
        q(statement)
    check(q('PRAGMA synchronous') == [(2,)], 'FULL')
    d.focus('open_checks')
    if snapshot:
        q('BEGIN DEFERRED')
    validate(d)
    metadata(d, revision)
    if snapshot:
        check(d.txn() == READ, 'read snapshot')
        q('COMMIT')
    check(d.txn() == NONE and changed(d.db) == int(new), 'open did not update existing metadata')


def publish(d, row, previous, rev):
    q = d.run
    d.focus('publication_'+str(rev+1))
    q('BEGIN IMMEDIATE')
    check(d.txn() == WRITE, 'writer')
    validate(d)
    metadata(d,rev)
    check(q(Q['row'], *row[:2]) == ([previous[2:]] if previous else []), 'prior')
    if previous:
        q(Q['update'], *row[2:5], *row[:2], previous[2], previous[4])
    else:
        check(q(Q['counts'], row[1], row[0], *row[-2:]) == [(rev,0,0,rev,rev)], 'limits')
        q(Q['insert'], *row)
    q(Q['clock'], clock, ints(rev+1), clock, ints(rev))
    validate(d)
    check(q(Q['row'], *row[:2]) == [row[2:]], 'transaction readback')
    metadata(d,rev+1)
    q('COMMIT')
    check(d.txn() == NONE, 'commit')
    q('BEGIN DEFERRED')
    validate(d)
    metadata(d,rev+1)
    check(q(Q['row'], *row[:2]) == [row[2:]] and d.txn() == READ, 'fresh readback')
    q('COMMIT')
    check(d.txn() == NONE, 'readback ended')


def arm(path, snapshot, cache):
    key1, key2, next1 = fields(1,1), fields(2,1), fields(1,2)
    a = Database(path,cache)
    configure(a,snapshot,True,0)
    publish(a,key1,None,0)
    publish(a,key2,None,1)
    a.close()
    b = Database(path,cache)
    configure(b,snapshot,False,2)
    publish(b,next1,key1,2)
    b.close()
    before = path.read_bytes()
    c = Database(path,cache)
    configure(c,snapshot,False,3)
    c.focus('independent_read')
    for record in [key2,next1,key2]:
        check(c.run(Q['row'], *record[:2]) == [record[2:]], 'revision 3')
    check(changed(c.db) == 0, 'read only')
    c.close()
    check(path.read_bytes() == before, 'cold close did not modify database')
    return dict(snapshot=snapshot, cached=cache, fresh=a.measures, reopen=b.measures, final=c.measures,
                file_bytes=len(before), file_sha256=hashlib.sha256(before).hexdigest())


def main():
    with tempfile.TemporaryDirectory(dir=D) as path:
        rows = [arm(Path(path)/str(i), snapshot, cache) for i,(snapshot,cache) in
                enumerate(((False,False),(True,False),(False,True),(True,True)))]
    check(len({x['file_sha256'] for x in rows}) == 1, 'identical final bytes')
    for x in rows:
        first = x['fresh']['publication_1']
        check(first['select_step'] == 9 and first['select_prepare'] == (1 if x['cached'] else 9), 'first counts')
        check(first['auto_reprepare'] == 0, 'automatic reprepare')
        for name in ('fresh', 'reopen', 'final'):
            opens = x[name]['open_checks']
            if x['snapshot']:
                check(opens['read_started'] == 1, 'group reads')
            else:
                check(opens['read_started'] > 1, 'prior distinct reads')
    print(json.dumps(dict(sqlite=version().decode(), sqlite_source=source().decode(), arms=rows,
                      scope='local SQLite only, not Rust, signatures, durability tracing or latency'), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
