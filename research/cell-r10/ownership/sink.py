"""R10 controlled receiver. No daemon, network, real payments or credentials."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
REQUESTS = json.loads((HERE / 'requests.json').read_bytes())


def digest(obj):
    return hashlib.sha256(json.dumps(obj, separators=(',', ':'), sort_keys=True).encode()).hexdigest()


def native_build(tmp):
    # Reuse R10's verified copy of the compiler, and R9's unchanged HIA source.
    sys.path.insert(0, str(HERE.parent / 'hia'))
    import kernel
    assert kernel.inputs(tmp) == 65
    sys.path.insert(0, str(tmp))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine

    source = (HERE / 'score.hepta').read_bytes()
    assert kernel.sha(source) == 'b79661e5e52786cacdea4a5a0caea1e0eda9ef16d715fc66fb24062209690598'
    artifact = tmp / 'score.so'
    result = build_program_machine(assemble_program(source), artifact, linker='ld')
    assert result['exports'] == ['score']
    assert result['claims']['direct_machine_code'] and not result['claims']['fallback_used']
    assert result['artifact_sha256'] == kernel.sha(artifact.read_bytes())
    return artifact, result['artifact_sha256']


def native(artifact, sha):
    assert hashlib.sha256(artifact.read_bytes()).hexdigest() == sha
    tool = ctypes.CDLL(str(artifact)).score
    tool.argtypes = [ctypes.c_int64] * 3
    tool.restype = ctypes.c_int64
    return tool


class Request(NamedTuple):
    idx: int
    run: str
    key: str
    body: str
    version: int
    deadline: int


def initial(i):
    r = REQUESTS[i]
    return Request(i, 'run-%02d' % i, r['id'], digest([r, 'grid-1270']), 0, 10 if i < 6 else 20)


def connect(path):
    db = sqlite3.connect(path, timeout=20, isolation_level=None)
    db.execute('pragma synchronous=FULL')
    return db


def initialize(path):
    db = connect(path)
    assert db.execute('pragma journal_mode=WAL').fetchone() == ('wal',)
    db.executescript('''
        CREATE TABLE clock(t INTEGER NOT NULL);
        INSERT INTO clock VALUES(0);
        CREATE TABLE head(idx INTEGER PRIMARY KEY, run TEXT UNIQUE, business TEXT UNIQUE,
                          body TEXT, version INTEGER, deadline INTEGER);
        CREATE TABLE part(idx INTEGER, version INTEGER, slot INTEGER, pos INTEGER,
                          score INTEGER, PRIMARY KEY(idx, version, slot));
        CREATE TABLE effects(idx INTEGER PRIMARY KEY, business TEXT UNIQUE, body TEXT,
                             doc INTEGER, seq INTEGER, charge INTEGER CHECK(charge=1),
                             receipt TEXT UNIQUE);
    ''')
    db.executemany('INSERT INTO head VALUES(?,?,?,?,?,?)', map(initial, range(len(REQUESTS))))
    db.close()


def head(db, i):
    item = db.execute('SELECT * FROM head WHERE idx=?', (i,)).fetchone()
    return Request(*item) if item else None


def process(db, q, op, value):
    """The caller holds BEGIN IMMEDIATE through effect + fee + receipt."""
    leader = head(db, q.idx)
    if not leader or leader.run != q.run:
        return 'wrong_run'
    if leader.key != q.key:
        return 'wrong_key'
    if leader.body != q.body:
        return 'conflict'
    known = db.execute('SELECT receipt FROM effects WHERE business=?', (q.key,)).fetchone()
    if op == 'resolve':  # Stable business lookup is intentionally independent of version.
        return ('prior', known[0]) if known else 'absent'
    if q.version != leader.version:
        return 'stale'
    if q.deadline != leader.deadline:
        return 'wrong_deadline'
    if known:
        return ('prior', known[0]) if op == 'join' else 'closed'

    now, = db.execute('SELECT t FROM clock').fetchone()
    if op == 'reopen':  # Trusted controller. Caller cannot name an arbitrary new deadline.
        if now < q.deadline:
            return 'live'
        db.execute('UPDATE head SET version=version+1, deadline=? WHERE idx=?', (now + 10, q.idx))
        return 'reopened'
    if now >= q.deadline:
        return 'expired'

    positions = (q.idx, q.version)
    facts = REQUESTS[q.idx]['facts']
    if op == 'branch':
        slot, pos, score = value
        if slot not in range(4):
            return 'bad_slot'
        # Re-evaluate this 8-candidate claim without relying on worker computation.
        winner = max((facts[j][1] + 2 * facts[j][2] + 7 * facts[j][3], -j)
                     for j in range(slot * 8, slot * 8 + 8))
        if (score, -pos) != winner:
            return 'bad_value'
        prior = db.execute('SELECT pos,score FROM part WHERE idx=? AND version=? AND slot=?',
                           (*positions, slot)).fetchone()
        if prior:
            return 'same' if prior == (pos, score) else 'conflict'
        db.execute('INSERT INTO part VALUES(?,?,?,?,?)', (*positions, slot, pos, score))
        return 'accepted'
    assert op == 'join'
    rows = db.execute('SELECT slot,pos,score FROM part WHERE idx=? AND version=? ORDER BY slot',
                      positions).fetchall()
    if [slot for slot, _, _ in rows] != list(range(4)):
        return 'missing'
    _, pos, _ = max(rows, key=lambda item: (item[2], -item[1]))
    doc = facts[pos][0]
    effect = (q.idx, q.key, q.body, doc, q.version, 1)
    receipt = digest([q.run, q.deadline, effect, rows])
    db.execute('INSERT INTO effects VALUES(?,?,?,?,?,?,?)', (*effect, receipt))
    return ('committed', receipt)


def fenced_sink(db, q, op, doc=None):
    """Alternative for *at most one delivery per epoch*, with an atomic drain barrier.

    This deliberately does not enforce uniqueness of raw effects. An exact-once
    claim here needs a separate single-issuer + nonduplicating channel assumption.
    """
    state = db.execute('SELECT body, epoch FROM permit WHERE business=?', (q.key,)).fetchone()
    if not state or state[0] != q.body:
        return 'conflict'
    if op == 'seal':
        prior = db.execute('SELECT status,doc,fee FROM seals WHERE business=? AND epoch=?',
                           (q.key, q.version)).fetchone()
        if prior:
            return prior
    if state[1] != q.version:
        return 'fenced'
    if op == 'deliver':
        assert doc is not None
        db.execute('INSERT INTO raw VALUES(?,?,?)', (q.key, doc, 1))
        return 'ok'
    assert op == 'seal'
    rows = db.execute('SELECT doc,fee FROM raw WHERE business=? LIMIT 2', (q.key,)).fetchall()
    count = len(rows)
    status = ('absent', 'settled', 'duplicate')[count]
    receipt = (status, *rows[0]) if count == 1 else (status, None, None)
    db.execute('INSERT INTO seals VALUES(?,?,?,?,?)', (q.key, q.version, *receipt))
    db.execute('UPDATE permit SET epoch=? WHERE business=?',
               (q.version + 1 if count == 0 else None, q.key))
    return receipt


def execute(db, tool, op, q, slot=None, failure=None):
    """Prepare pure scores outside the transaction. Inject identical lost replies."""
    facts = REQUESTS[q.idx]['facts']
    value = None
    if op in ('branch', 'changed'):
        if slot in range(4):
            score, neg = max((tool(*facts[j][1:4]), -j)
                             for j in range(8 * slot, 8 * slot + 8))
            assert score >= 0
            value = slot, -neg, score + int(op == 'changed')
        else:
            value = slot, 0, 0
        op = 'branch'
    doc = None
    if op in ('opaque', 'deliver'):
        # Separate control receiver. No keyed uniqueness, receipt or lookup for the caller.
        doc = max(facts, key=lambda row: tool(*row[1:4]))[0]
    db.execute('BEGIN IMMEDIATE')
    if op == 'opaque':
        db.execute('INSERT INTO raw VALUES(?,?,?)', (q.key, doc, 1))
        reply = 'ok'
    elif op in ('seal', 'deliver'):
        reply = fenced_sink(db, q, op, doc)
    else:
        reply = process(db, q, op, value)
    if failure == 'before':
        os._exit(71)
    db.commit()
    if failure == 'after':
        os._exit(71)
    return reply
