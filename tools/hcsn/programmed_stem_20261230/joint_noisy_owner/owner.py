"""A local single-writer owner for the frozen HIA reader. No external or device authority."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3
import sys
from threading import RLock

READER = Path(__file__).resolve().parent.parent/'joint_noisy_hia'
sys.path.insert(0,str(READER))
from native import Kernel, Page, Probe, Trace, check, sha

ROOT = '27608d688245d88ba4d41f1c9142a93b99b011743e4d3023a49ca674aa87ca44'


# Opaque local endpoints. Copies and re-created messages have different identities.
class Task:
    __slots__ = ()


class Station:
    __slots__ = ()


@dataclass(frozen=True,slots=True,eq=False)
class Ticket:
    era: int
    generation: int
    serial: int
    query: Probe


@dataclass(frozen=True,slots=True,eq=False)
class Reply:
    ticket: Ticket
    bit: bool


@dataclass(slots=True)
class _Binding:
    context: int
    generation: int
    station: Station
    stream: Trace
    ticket: Ticket | None = None
    answer: Reply | None = None
    received: bool = False


class Owner:
    """One trusted SQLite file and one live process incarnation per book of 32 contexts.

    The first open needs the sealed seed. Subsequent opens require an existing database.
    An open advances the fence, invalidating every outstanding ticket of the earlier process.
    """
    def __init__(self, path, kernel, *, seed=None):
        self._lock = RLock()
        self._kernel = kernel
        self._session = self._serial = 0
        self._tasks = {}
        self._stations = {}
        self._closed = False
        self._draft = None
        path = Path(path)
        if seed is None:
            check(path.is_file())
        else:
            check(not path.exists())
            initial = Page(kernel,seed,5,ROOT)
        self._db = db = sqlite3.connect(path,timeout=5,isolation_level=None,check_same_thread=False)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            if seed is not None:
                db.execute('CREATE TABLE cell (id INTEGER PRIMARY KEY CHECK(id=1), '
                           'era INTEGER NOT NULL, epoch INTEGER NOT NULL, '
                           'digest TEXT NOT NULL, page BLOB NOT NULL, prior TEXT, backup BLOB)')
                db.execute('INSERT INTO cell VALUES (1,0,5,?,?,NULL,NULL)',(ROOT,initial.raw))
            generation, epoch, digest, raw = db.execute(
                'SELECT era,epoch,digest,page FROM cell WHERE id=1').fetchone()
            check(type(generation) is int and 0 <= generation < (1<<63)-1 and epoch>=5)
            self._page = Page(kernel,raw,epoch,digest)
            for c in range(32):
                self._page.state(c)
            self._era = generation+1
            db.execute('UPDATE cell SET era=? WHERE id=1',(self._era,))
            db.commit()
        except BaseException:
            db.close()
            raise

    def close(self):
        with self._lock:
            if not self._closed:
                self._closed = True
                self._draft = None
                self._tasks.clear()
                self._stations.clear()
                self._db.close()

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()

    @contextmanager
    def _transaction(self):
        with self._lock:
            check(not self._closed)
            db = self._db
            db.execute('BEGIN IMMEDIATE')
            try:
                check(db.execute('SELECT era,epoch,digest FROM cell WHERE id=1').fetchone()
                      == (self._era,self._page.epoch,self._page.digest))
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def snapshot(self):
        """Read-only for inspection. A detached Page cannot publish to this owner."""
        with self._transaction():
            return self._page

    def bind(self,c):
        with self._transaction():
            check(type(c) is int and 0 <= c < 32)
            check(all(b.context != c for b in self._tasks.values()))
            self._draft = None
            self._session += 1
            task, source = Task(), Station()
            b = _Binding(c,self._session,source,Trace(self._page,c))
            self._tasks[task] = b
            self._stations[source] = b
            return task,source

    def _binding(self,task):
        check(type(task) is Task and task in self._tasks)
        return self._tasks[task]

    def cancel(self,task):
        """Discard this binding and its pending work. It cannot undo a committed update."""
        with self._transaction():
            b = self._binding(task)
            self._draft = None
            del self._stations[b.station]
            del self._tasks[task]

    def ask(self,task):
        with self._transaction():
            b = self._binding(task)
            check(b.ticket is None)
            question = self._page.ask(b.context)
            if question is None:
                return None
            self._draft = None
            self._serial += 1
            b.ticket = Ticket(self._era,b.generation,self._serial,question)
            return b.ticket

    def observe(self,station,ticket,bit):
        """The independently provisioned station is the origin, never an echoed label."""
        with self._transaction():
            check(type(station) is Station and station in self._stations)
            b = self._stations[station]
            check(type(ticket) is Ticket and b.ticket is ticket and b.answer is None)
            check(type(bit) is bool)
            self._draft = None
            b.answer = Reply(ticket,bit)
            return b.answer

    def receive(self,task,ticket,reply):
        with self._transaction():
            b = self._binding(task)
            check(type(ticket) is Ticket and type(reply) is Reply)
            check(b.ticket is ticket and b.answer is reply and reply.ticket is ticket)
            check(not b.received)
            self._draft = None
            b.received = True

    def _candidate(self):
        feedback = []
        for b in self._tasks.values():
            if b.ticket is None:
                continue
            t, r = b.ticket, b.answer
            check(b.received and r is not None and r.ticket is t)
            check((t.era,t.generation,t.query.context) == (self._era,b.generation,b.context))
            check(t.query == self._page.ask(b.context))
            feedback.append((t.query,r.bit))
        check(feedback)
        return self._page.evolve(feedback)

    def preview(self):
        """Recomputed on commit. The returned snapshot has no write interface to the DB."""
        with self._transaction():
            self._draft = self._candidate()
            return self._draft

    def _point(self,phase):
        """Crash injection seam in the isolated tests."""

    def _replace(self,undo,expected):
        with self._lock:
            with self._transaction() as db:
                old = self._page
                if undo:
                    check(old is expected)
                    digest,raw = db.execute('SELECT prior,backup FROM cell WHERE id=1').fetchone()
                    check(raw is not None)
                    new = Page(self._kernel,raw,old.epoch+1,digest)
                    backup = (None,None)
                else:
                    check(self._draft is not None and self._draft is expected)
                    new = self._candidate()
                    check(new.raw == expected.raw and new.epoch == expected.epoch)
                    backup = (old.digest,old.raw)
                for c in range(32):
                    new.state(c)
                self._point('staged')
                db.execute('UPDATE cell SET epoch=?,digest=?,page=?,prior=?,backup=? WHERE id=1',
                           (new.epoch,new.digest,new.raw,*backup))
                self._point('written')
            self._point('committed')
            self._page = new
            self._draft = None
            # Every binding is scoped to one immutable generation, including its receipt stream.
            self._tasks.clear()
            self._stations.clear()
            return new

    def commit(self,expected_draft):
        return self._replace(False,expected_draft)

    def undo(self,expected_current):
        return self._replace(True,expected_current)

    def step(self,task,station,seq,obs,elapsed):
        with self._transaction():
            b = self._binding(task)
            check(b.station is station)
            return b.stream.step(self._page,b.context,seq,obs,elapsed,bits=True)
