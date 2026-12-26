"""Finite local use registry, atomic deployment binding and cost-preserving retries.

This is an offline evaluator.  No identity service, external consumption or payment
is implemented.  All authorization assumptions are deliberately local.
"""
from contextlib import contextmanager
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from uuid import UUID

PURPOSE_NAMESPACE = 'tau2-public-telecom-simulation-v1'


def enc(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)


def sha(x):
    return hashlib.sha256(x if isinstance(x, bytes) else x.encode()).hexdigest()


def digest(x):
    return sha(enc(x))


def integer(x, lo=0, hi=2**63-1):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError('strict integer required')
    return x


def rational(x):
    if isinstance(x, bool) or not isinstance(x, (str, int, F)):
        raise ValueError('exact rational required')
    y = F(x)
    if y < 0 or max(y.numerator, y.denominator) > 10**12:
        raise ValueError('cost outside exact domain')
    return y


def purpose_key(descriptor):
    # Source hashes bind evidence, not occurrence identity: repackaging a log file
    # must not produce a second use.  The public namespace/UUID are trusted here.
    if set(descriptor) != {'namespace','simulation_id','mode','task_set_sha256','source_sha256'}:
        raise ValueError('exact purpose descriptor required')
    if descriptor['namespace'] != PURPOSE_NAMESPACE or descriptor['mode'] not in ('original','joint'):
        raise ValueError('unknown public evaluation purpose')
    sid=descriptor['simulation_id']
    if type(sid) is not str or str(UUID(sid)) != sid:
        raise ValueError('canonical simulation UUID required')
    for name in ('task_set_sha256','source_sha256'):
        if type(descriptor[name]) is not str or not re.fullmatch('[0-9a-f]{64}',descriptor[name]):
            raise ValueError('canonical provenance digest required')
    return digest(['r20-local-purpose-v1',descriptor['namespace'],sid,descriptor['mode']])


class Book:
    def __init__(self, path):
        self.path = Path(path)
        self.db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA synchronous=FULL')

    def close(self):
        self.db.close()

    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    @classmethod
    def create(cls, path, registry, deployment, frontier):
        path = Path(path)
        if path.exists():
            raise ValueError('new local database required')
        if not registry or len({r['purpose'] for r in registry}) != len(registry):
            raise ValueError('nonempty unique registry required')
        for r in registry:
            if r['purpose'] != purpose_key(r['descriptor']) or r['mode'] != r['descriptor']['mode']:
                raise ValueError('noncanonical purpose identity')
        b = cls(path)
        # Full synchronous WAL keeps each ticket/claim transition durable without
        # repeatedly copying the growing event table into a rollback journal.
        assert b.db.execute('PRAGMA journal_mode=WAL').fetchone()[0]=='wal'
        b.db.executescript('''
            CREATE TABLE metadata(k TEXT PRIMARY KEY, v TEXT NOT NULL);
            CREATE TABLE registry(purpose TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE deployment(revision INTEGER PRIMARY KEY, head TEXT NOT NULL,
                frontier TEXT NOT NULL, active INTEGER NOT NULL, body TEXT NOT NULL);
            CREATE TABLE request(idx INTEGER PRIMARY KEY, purpose TEXT NOT NULL,
                claim TEXT NOT NULL);
            CREATE TABLE consumed(purpose TEXT PRIMARY KEY REFERENCES registry(purpose),
                claim TEXT NOT NULL, body TEXT NOT NULL, revision INTEGER NOT NULL,
                FOREIGN KEY(revision) REFERENCES deployment(revision));
            CREATE TABLE attempt(token TEXT PRIMARY KEY, idx INTEGER NOT NULL,
                purpose TEXT NOT NULL, revision INTEGER NOT NULL, cap TEXT,
                cost_lo TEXT, cost_hi TEXT, status TEXT NOT NULL, cpu_ns INTEGER, claim TEXT);
            CREATE TABLE event(seq INTEGER PRIMARY KEY, previous TEXT NOT NULL,
                body TEXT NOT NULL, hash TEXT NOT NULL);
        ''')
        root = digest(sorted(registry, key=lambda r: r['purpose']))
        with b.tx():
            b.db.execute('INSERT INTO metadata VALUES (?,?)', ('registry_root', root))
            b.db.executemany('INSERT INTO registry VALUES (?,?)',
                            [(r['purpose'], enc(r)) for r in registry])
            b.db.execute('INSERT INTO deployment VALUES (?,?,?,?,?)',
                         (1, digest(deployment), frontier, 1, enc(deployment)))
            b.event('genesis', dict(registry_root=root, count=len(registry),
                                   deployment=deployment, frontier=frontier))
        return b

    def event(self, kind, body):
        last = self.db.execute('SELECT seq,hash FROM event ORDER BY seq DESC LIMIT 1').fetchone()
        seq, previous = (last['seq']+1, last['hash']) if last else (0, '0'*64)
        raw = enc(dict(kind=kind, data=body))
        h = digest([seq, previous, raw])
        self.db.execute('INSERT INTO event VALUES (?,?,?,?)', (seq, previous, raw, h))
        return h

    def snapshot(self, revision=None):
        if revision is None:
            r = self.db.execute('SELECT * FROM deployment ORDER BY revision DESC LIMIT 1').fetchone()
        else:
            integer(revision, 1)
            r = self.db.execute('SELECT * FROM deployment WHERE revision=?', (revision,)).fetchone()
            if r is None:
                raise ValueError('unknown deployment revision')
        return dict(revision=r['revision'], head=r['head'], frontier=r['frontier'],
                    active=bool(r['active']), deployment=json.loads(r['body']),
                    registry_root=self.db.execute(
                        "SELECT v FROM metadata WHERE k='registry_root'").fetchone()[0])

    def registered(self, purpose):
        r = self.db.execute('SELECT body FROM registry WHERE purpose=?', (purpose,)).fetchone()
        return None if r is None else json.loads(r[0])

    def move(self, expected_revision, deployment, frontier, active):
        integer(expected_revision, 1)
        if type(active) is not bool:
            raise ValueError('strict active boolean required')
        with self.tx():
            now = self.snapshot()
            if now['revision'] != expected_revision:
                return False
            new = expected_revision+1
            self.db.execute('INSERT INTO deployment VALUES (?,?,?,?,?)',
                (new, digest(deployment), frontier, int(active), enc(deployment)))
            self.event('move', dict(previous_revision=expected_revision, revision=new,
                head=digest(deployment), frontier=frontier, active=active, deployment=deployment))
            return True

    def start(self, token, idx, purpose, revision, cap, external=False):
        integer(idx); integer(revision, 1)
        if type(token) is not str or not re.fullmatch('[0-9a-f]{64}',token):
            raise ValueError('canonical execution token required')
        if type(external) is not bool or type(purpose) is not str or not purpose:
            raise ValueError('explicit execution kind and purpose required')
        cap = None if cap is None else str(rational(cap))
        status = 'external_pending' if external else 'pending'
        with self.tx():
            if self.db.execute('SELECT 1 FROM attempt WHERE token=?', (token,)).fetchone():
                raise ValueError('execution token already exists; use a new physical-attempt token')
            self.db.execute('INSERT INTO attempt VALUES (?,?,?,?,?,?,?,?,?,?)',
                            (token, idx, purpose, revision, cap, None, None, status, None, None))
            self.event('start', dict(token=token, idx=idx, purpose=purpose, revision=revision,
                                     cap=cap, external=external))

    def finish(self, token, lo, hi, cpu_ns=0):
        lo, hi = rational(lo), rational(hi)
        integer(cpu_ns)
        with self.tx():
            r = self.db.execute('SELECT * FROM attempt WHERE token=?', (token,)).fetchone()
            if r is None or r['cost_lo'] is not None or lo > hi or r['status'] in ('pending','verifying'):
                raise ValueError('invalid or repeated cost finish')
            if r['cap'] is not None and hi > F(r['cap']):
                raise ValueError('declared cap exceeded')
            self.db.execute('UPDATE attempt SET cost_lo=?,cost_hi=?,cpu_ns=? WHERE token=?',
                            (str(lo), str(hi), cpu_ns, token))
            if r['status'] == 'external_pending':
                self.db.execute("UPDATE attempt SET status='external_done' WHERE token=?",(token,))
            self.event('finish', dict(token=token, cost=[str(lo), str(hi)], cpu_ns=cpu_ns))

    def consume(self, token, claim, verifier, before_commit=None, crash=False):
        # Verification uses immutable referenced material.  Its snapshot is checked
        # AGAIN while holding the same write lock as insertion of the use tombstone.
        # Freeze the received JSON, then acquire exclusive ownership of this one
        # physical verification.  A second caller cannot recompute on this ticket.
        claim = json.loads(enc(claim))
        claim_hash = digest(claim)
        with self.tx():
            attempt = self.db.execute('SELECT * FROM attempt WHERE token=?', (token,)).fetchone()
            if attempt is None or attempt['status'] != 'pending' or attempt['cost_lo'] is not None:
                raise ValueError('live unclaimed execution ticket required')
            self.db.execute("UPDATE attempt SET status='verifying',claim=? WHERE token=?",(claim_hash,token))
            self.event('verify_begin',dict(token=token,claim_sha256=claim_hash))
        reg = self.registered(attempt['purpose'])
        try:
            valid = reg is not None and enc(verifier(reg, claim)) == enc(claim)
        except (ValueError, KeyError, TypeError, AssertionError, IndexError):
            valid = False
        with self.tx():
            # Two callers sharing a token may not both resolve it.
            attempt = self.db.execute('SELECT * FROM attempt WHERE token=?', (token,)).fetchone()
            if attempt['status'] != 'verifying' or attempt['claim'] != claim_hash or attempt['cost_lo'] is not None:
                raise ValueError('execution ticket already resolved')
            now = self.snapshot()
            binding = dict(revision=now['revision'], head=now['head'], frontier=now['frontier'],
                           registry_root=now['registry_root'])
            outcome = 'invalid_claim'
            if valid:
                if not now['active'] or any(enc(claim.get(k)) != enc(v) for k,v in binding.items()):
                    outcome = 'stale_or_withdrawn'
                elif claim['revision'] != attempt['revision'] or claim['purpose'] != attempt['purpose']:
                    outcome = 'ticket_conflict'
                else:
                    raw, h = enc(claim), digest(claim)
                    req = self.db.execute('SELECT * FROM request WHERE idx=?', (attempt['idx'],)).fetchone()
                    old = self.db.execute('SELECT * FROM consumed WHERE purpose=?', (reg['purpose'],)).fetchone()
                    if req is not None and (req['purpose'] != reg['purpose'] or req['claim'] != h):
                        outcome = 'idx_conflict'
                    elif old is not None and (old['claim'] != h or old['body'] != raw):
                        outcome = 'purpose_already_consumed_by_another_claim'
                    else:
                        self.db.execute('INSERT OR IGNORE INTO request VALUES (?,?,?)',
                                        (attempt['idx'], reg['purpose'], h))
                        outcome = 'replay' if old else 'committed'
                        if old is None:
                            self.db.execute('INSERT INTO consumed VALUES (?,?,?,?)',
                                            (reg['purpose'], h, raw, now['revision']))
            self.db.execute('UPDATE attempt SET status=? WHERE token=?', (outcome, token))
            self.event('resolve', dict(token=token, outcome=outcome, claim=claim,
                                       observed_binding=binding, observed_active=now['active']))
            if before_commit is not None:
                before_commit()
            if crash:
                os._exit(77)
        return outcome

    def cost(self, exclude=()):
        lo = hi = F(0)
        unfinished = []
        for r in self.db.execute('SELECT * FROM attempt'):
            if r['token'] in exclude:
                continue
            if r['cost_lo'] is None:
                unfinished.append(r['token'])
                if r['cap'] is None:
                    raise ValueError('unbounded unfinished execution: '+r['token'])
                hi += F(r['cap'])
            else:
                lo += F(r['cost_lo']); hi += F(r['cost_hi'])
        return dict(interval=[str(lo), str(hi)], unfinished=unfinished)

    def statistics(self, current=True):
        # Fixed registry first.  No successful-only, consumed-only or latest-head
        # denominators; absent/ineligible terminal observations contribute [0,1].
        now = self.snapshot()
        rows = self.db.execute('SELECT r.body registered,c.body claim FROM registry r '
                              'LEFT JOIN consumed c ON r.purpose=c.purpose')
        groups = {}
        for row in rows:
            reg = json.loads(row['registered'])
            key = reg['task_key'], reg['mode']
            a = groups.setdefault(key, [0, 0, 0])  # planned, available, clean
            a[0] += 1
            if row['claim'] is not None:
                c = json.loads(row['claim'])
                eligible = not current or (now['active'] and all(c[k] == now[k] for k in
                                                   ('revision','head','frontier','registry_root')))
                if eligible:
                    a[1] += 1; a[2] += c['terminal']['metrics'][1]
        result = {}
        for mode in sorted({mode for _, mode in groups}):
            counts = {task:v for (task,m),v in groups.items() if m == mode}
            lower = sum((F(v[2],v[0]) for v in counts.values()), F(0))/len(counts)
            upper = sum((F(v[2]+v[0]-v[1],v[0]) for v in counts.values()), F(0))/len(counts)
            result[mode] = dict(task_denominator=len(counts), planned_uses=sum(v[0] for v in counts.values()),
                eligible_uses=sum(v[1] for v in counts.values()), clean=sum(v[2] for v in counts.values()),
                mean_clean_bounds=[str(lower),str(upper)], by_task=counts)
        return result

    def audit_events(self):
        previous = '0'*64
        n = 0
        for row in self.db.execute('SELECT * FROM event ORDER BY seq'):
            if row['seq'] != n or row['previous'] != previous:
                raise ValueError('event discontinuity')
            if row['hash'] != digest([n, previous, row['body']]):
                raise ValueError('event hash mismatch')
            previous = row['hash']; n += 1
        return dict(events=n, head=previous)
