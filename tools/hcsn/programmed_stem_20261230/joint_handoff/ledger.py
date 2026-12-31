"""Trusted local registration and at most one accepted candidate per generation."""
from contextlib import contextmanager
from dataclasses import dataclass,replace
from datetime import date
from hashlib import sha256
import json
import re
import sqlite3

from binding import Gate,Order,Proposal,Schedule


class Conflict(ValueError):
    """A local registration, correction or revocation has a stale precondition."""


@dataclass(frozen=True)
class Ticket:
    key: str
    generation: int
    serial: int


def encode(obj):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=False,sort_keys=True)


def digest(obj):
    return sha256(encode(obj).encode()).hexdigest()


def content_key(order):
    # A deliberate equivalence relation on this *date-only* query interface.
    # No self-declared packet ID, wording, source revision or media hash here.
    if (type(order) is not Order or type(order.source) is not Schedule or
            type(order.utterance) is not str or not 1<=len(order.utterance)<=1024 or
            type(order.task) is not str or order.task!='calendar_query' or
            type(order.day) is not str or date.fromisoformat(order.day).isoformat()!=order.day):
        raise ValueError('calendar date required')
    return digest(('date-only.v1',order.source.origin,order.task,order.day,'UTC'))


def rows(source):
    if (type(source) is not Schedule or type(source.origin) is not str or
            not re.fullmatch('[a-z0-9.]{1,64}',source.origin) or
            type(source.revision) is not int or not 1<=source.revision<2**63 or
            type(source.rows) is not tuple or not 1<=len(source.rows)<=32 or
            any(type(row) is not tuple or len(row)!=3 or
                any(type(s) is not str or len(s)>128 for s in row) for row in source.rows)):
        raise ValueError('local schedule required')
    return encode(sorted(source.rows))


def evidence(p):
    return digest((p.utterance,p.day,p.origin,p.revision,p.snapshot,p.task,p.place,
                   p.symbols,[sha256(track).hexdigest() for track in p.media]))


def response(reason=None,answer=None,kind='unknown',symbols=None,proof=None):
    return dict(status=kind,reason=reason,answer=answer,symbols=symbols,proof=proof,execution='unobserved',
                completed=False,authority='DENY_ALL',external_actions=0)


SCHEMA="""
CREATE TABLE sources(
    origin TEXT NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY(origin,revision));
CREATE TABLE events(
    serial INTEGER PRIMARY KEY, k TEXT NOT NULL, generation INTEGER NOT NULL,
    origin TEXT NOT NULL, revision INTEGER NOT NULL,
    utterance TEXT NOT NULL, day TEXT NOT NULL,
    phase TEXT NOT NULL CHECK(phase IN ('pending','active','revoked','invalid')),
    UNIQUE(k,generation), FOREIGN KEY(origin,revision) REFERENCES sources(origin,revision));
CREATE UNIQUE INDEX one_open ON events(k) WHERE phase IN ('pending','active');
CREATE TABLE accepted(
    serial INTEGER PRIMARY KEY REFERENCES events(serial),
    answer TEXT NOT NULL, symbols TEXT NOT NULL, proof TEXT NOT NULL);
CREATE TABLE journal(
    seq INTEGER PRIMARY KEY, serial INTEGER NOT NULL REFERENCES events(serial),
    transition TEXT NOT NULL, UNIQUE(serial,transition));
"""


class Ledger:
    """One SQLite connection per local client. Only submit handles a proposal.

    publish, register, revoke and view are trusted host operations. An approved
    re-registration must cite the latest closed generation explicitly.
    """
    def __init__(self,path,*,initialize=False):
        # Never silently create an empty ledger while reopening a lost file.
        path=path.resolve()
        if initialize:
            path.touch(mode=0o600,exist_ok=False)
        self.db=sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=20,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA synchronous=FULL')
        if initialize:
            self.db.execute('PRAGMA journal_mode=DELETE')
            self.db.executescript('BEGIN IMMEDIATE;'+SCHEMA+'PRAGMA user_version=1;COMMIT;')
        if (self.db.execute('PRAGMA user_version').fetchone()[0]!=1 or
                self.db.execute('PRAGMA journal_mode').fetchone()[0]!='delete'):
            self.close()
            raise ValueError('local ledger unavailable')

    def close(self):
        self.db.close()

    @contextmanager
    def tx(self,write=True):
        self.db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise

    def _source(self,origin):
        row=self.db.execute('SELECT revision,payload FROM sources WHERE origin=? '
                            'ORDER BY revision DESC LIMIT 1',(origin,)).fetchone()
        return tuple(row) if row else None

    def _latest(self,key):
        return self.db.execute('SELECT * FROM events WHERE k=? ORDER BY generation DESC LIMIT 1',
                               (key,)).fetchone()

    @staticmethod
    def _same(ticket,row):
        return (type(ticket) is Ticket and type(ticket.key) is str and
                type(ticket.generation) is int and type(ticket.serial) is int and
                row is not None and ticket==Ticket(row['k'],row['generation'],row['serial']))

    def _transition(self,serial,phase):
        self.db.execute('UPDATE events SET phase=? WHERE serial=?',(phase,serial))
        self.db.execute('INSERT INTO journal(serial,transition) VALUES (?,?)',(serial,phase))

    def publish(self,source,previous=None):
        """Initial trusted source or a strictly newer version with comparison."""
        payload=rows(source)
        with self.tx():
            old=self._source(source.origin)
            if previous is not None:
                expected=(previous.revision,rows(previous))
                if (previous.origin!=source.origin or old!=expected or
                        source.revision<=previous.revision):
                    raise Conflict('stale source')
            elif old is not None:
                raise Conflict('source already registered')
            self.db.execute('INSERT INTO sources VALUES (?,?,?)',
                            (source.origin,source.revision,payload))
            live=self.db.execute("SELECT serial FROM events WHERE origin=? AND "
                                 "phase IN ('pending','active') ORDER BY serial",(source.origin,)).fetchall()
            for item in live:
                self._transition(item[0],'invalid')
            return len(live)

    def register(self,order,previous=None):
        key=content_key(order)
        source=order.source
        payload=rows(source)
        with self.tx():
            if self._source(source.origin)!=(source.revision,payload):
                raise Conflict('source not registered')
            old=self._latest(key)
            if old is None and previous is None:
                generation=1
            elif self._same(previous,old) and old['phase'] in ('invalid','revoked'):
                generation=old['generation']+1
            else:
                raise Conflict('duplicate or stale event')
            serial=self.db.execute(
                "INSERT INTO events(k,generation,origin,revision,utterance,day,phase) "
                "VALUES (?,?,?,?,?,?,'pending')",
                (key,generation,source.origin,source.revision,order.utterance,order.day)).lastrowid
            self._transition(serial,'pending')
            return Ticket(key,generation,serial)

    def locate(self,order):
        """Recover a trusted local ticket even if the submitting process lost it."""
        key=content_key(order)
        source=order.source
        payload=rows(source)
        with self.tx(False):
            if self._source(source.origin)!=(source.revision,payload):
                raise Conflict('source not current')
            current=self._latest(key)
            if current is None:
                return None
            return Ticket(key,current['generation'],current['serial'])

    def revoke(self,ticket):
        with self.tx():
            row=self._latest(ticket.key)
            if not self._same(ticket,row) or row['phase'] not in ('pending','active'):
                raise Conflict('event not open')
            self._transition(ticket.serial,'revoked')

    def view(self,ticket):
        """Inspect the current stored answer. Never returns a new offer."""
        with self.tx(False):
            row=self._latest(ticket.key)
            if not self._same(ticket,row):
                return response('superseded')
            if row['phase']!='active':
                return response(row['phase'])
            if self._source(row['origin'])[0]!=row['revision']:
                return response('invalid')
            item=self.db.execute('SELECT answer,symbols,proof FROM accepted WHERE serial=?',
                                 (ticket.serial,)).fetchone()
            return response(answer=item[0],kind='stored',symbols=tuple(json.loads(item[1])),proof=item[2])

    def _pending(self,ticket):
        row=self._latest(ticket.key)
        if not self._same(ticket,row):
            return 'superseded',None
        if row['phase']!='pending':
            return 'duplicate' if row['phase']=='active' else row['phase'],None
        revision,payload=self._source(row['origin'])
        if row['revision']!=revision:
            return 'invalid',None
        source=Schedule(row['origin'],revision,tuple(map(tuple,json.loads(payload))))
        order=Order(row['utterance'],row['day'],source)
        if content_key(order)!=ticket.key:
            return 'order',None
        return None,order

    def _checkpoint(self,stage):
        """Overridden in the isolated local fault-injection experiment only."""

    def submit(self,ticket,p,host):
        if (type(ticket) is not Ticket or type(ticket.key) is not str or
                type(p) is not Proposal or type(p.request) is not int or p.request!=ticket.serial):
            return response('serial')
        with self.tx(False):
            reason,order=self._pending(ticket)
        if reason:
            return response(reason)
        # Never hold the writer lock over numerical inference. Gate's internal
        # serial is bound to this fresh validation after checking the durable one.
        gate=Gate(host)
        internal=gate.open(order)
        verdict=gate.submit(internal,replace(p,request=internal))
        if verdict['status']!='hypothesis':
            return response(verdict['reason'])
        proof=evidence(p)
        self._checkpoint('verified')
        with self.tx():
            reason,order2=self._pending(ticket)
            if reason or order2!=order:
                return response(reason or 'order')
            self.db.execute('INSERT INTO accepted VALUES (?,?,?,?)',
                            (ticket.serial,p.place,encode(p.symbols),proof))
            self._transition(ticket.serial,'active')
            self._checkpoint('written')
        self._checkpoint('committed')
        return response(answer=p.place,kind='hypothesis',symbols=p.symbols,proof=proof)
