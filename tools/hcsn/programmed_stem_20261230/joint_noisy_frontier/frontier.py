"""Prefix recovery for two local storage domains. An experiment with no external activation."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import fcntl
import struct
import sqlite3
import sys
from pathlib import Path
from threading import RLock
from typing import NamedTuple

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_noisy_owner'))
from owner import Owner, Page, Kernel, ROOT, check, sha

LIMIT = 64
MAGIC = b'HNFO0001'


class Seal(NamedTuple):
    seq: int
    epoch: int
    version: str
    digest: str
    chain: str


@dataclass(frozen=True)
class Entry:
    seal: Seal
    event: bytes
    page: Page
    prior: Page | None


def _next(seed, parent, event):
    """Re-derive every page from a fixed seed and issued feedback. No alternate policy."""
    check(type(event) is bytes)
    if parent is None:
        check(event == b'I')
        seq, link, page, prior = 0,bytes(32),seed,None
    else:
        seq,link = parent.seal.seq+1,bytes.fromhex(parent.seal.chain)
        check(seq < LIMIT)
        old = parent.page
        if event == b'L':
            page,prior = old,parent.prior
        elif event == b'U':
            backup = parent.prior
            check(backup is not None)
            page,prior = Page(old.kernel,backup.raw,old.epoch+1,backup.digest),None
        else:
            check(event[:1] == b'F' and 3 <= len(event) <= 65 and len(event)%2 == 1)
            contexts, answers = event[1::2],event[2::2]
            check(list(contexts) == sorted(set(contexts)) and max(contexts) < 32)
            check(max(answers) <= 1)
            feedback = []
            for c,b in zip(contexts,answers,strict=True):
                q = old.ask(c)
                check(q is not None)
                feedback.append((q,bool(b)))
            page,prior = old.evolve(feedback),old
    frame = (MAGIC + struct.pack('<QQB',seq,page.epoch,len(event)) + event + link
             + bytes.fromhex(page.version) + bytes.fromhex(page.digest))
    return Entry(Seal(seq,page.epoch,page.version,page.digest,sha(frame)),event,page,prior)


def _nop(_):
    pass


class Book:
    """No transaction spans two database files. The vote before a full page is durable intent."""
    def __init__(self,root,kernel,raw,*,floor=None):
        check(floor is None or (type(floor) is Seal and type(floor.seq) is int
                                and 0 <= floor.seq < LIMIT))
        self._floor = floor
        self.root = Path(root)
        self.seed = Page(kernel,raw,5,ROOT)
        self.pages = self.root/'pages'/'frames.sqlite'
        self.witness = self.root/'witness'/'frontier.sqlite'
        self._lock = self.root/'arbitration.lock'

    def create(self):
        self.root.mkdir()
        self._lock.touch(exist_ok=False)
        first = _next(self.seed,None,b'I')
        for file,full in ((self.witness,False),(self.pages,True)):
            file.parent.mkdir()
            with closing(sqlite3.connect(file,isolation_level=None)) as db:
                db.execute('PRAGMA synchronous=FULL')
                optional = ',raw BLOB NOT NULL' if full else ''
                db.execute('CREATE TABLE ledger (seq INTEGER PRIMARY KEY, epoch INTEGER NOT NULL, '
                           'version TEXT NOT NULL, digest TEXT NOT NULL, chain TEXT NOT NULL, '
                           'event BLOB NOT NULL'+optional+')')
                self._append(db,[first],full)
        return self

    @contextmanager
    def _pair(self):
        # The lock contains zero data. All cooperating readers, writers and repairs take it.
        with self._lock.open('rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            check(self.pages.is_file() and self.witness.is_file())
            check(not self.pages.samefile(self.witness))
            def connect(path):
                return sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True,
                                       timeout=5,isolation_level=None)
            with closing(connect(self.pages)) as primary, closing(connect(self.witness)) as vote:
                for db in (primary,vote):
                    db.execute('PRAGMA synchronous=FULL')
                yield primary,vote

    def _read(self,db,full):
        rows = db.execute('SELECT * FROM ledger ORDER BY seq LIMIT ?', (LIMIT+1,)).fetchall()
        check(0 < len(rows) <= LIMIT)
        history = []
        for row in rows:
            check(len(row) == 6+int(full))
            entry = _next(self.seed,history[-1] if history else None,row[5])
            check(row[:5] == entry.seal)
            if full:
                check(row[6] == entry.page.raw)
            history.append(entry)
        return history

    @staticmethod
    def _append(db,entries,full,point=_nop):
        role = 'page' if full else 'witness'
        db.execute('BEGIN IMMEDIATE')
        try:
            for entry in entries:
                fields = (*entry.seal,entry.event)
                if full:
                    fields += (entry.page.raw,)
                marks = ','.join('?'*len(fields))
                db.execute('INSERT INTO ledger VALUES ('+marks+')',fields)
            point(role+'_pending')
            db.commit()
        except BaseException:
            db.rollback()
            raise
        point(role+'_durable')

    def _verify(self,pair,*,repair=False,point=_nop):
        primary,vote = pair
        a = self._read(primary,True)
        b = self._read(vote,False)
        for x,y in zip(a,b):
            check(x.seal == y.seal and x.event == y.event and x.page.raw == y.page.raw)
        if self._floor is not None:
            high = a if len(a) >= len(b) else b
            expected = self._floor
            check(expected.seq < len(high) and high[expected.seq].seal == expected)
        if len(a) == len(b):
            return a,'equal',0
        check(repair)
        if len(a) < len(b):
            self._append(primary,b[len(a):],True,point)
            repaired = 'pages'
        else:
            self._append(vote,a[len(b):],False,point)
            repaired = 'witness'
        after,_,_ = self._verify(pair)
        return after,repaired,abs(len(a)-len(b))

    def reconcile(self,point=_nop):
        """Only two valid histories and an actual prefix allow extension. No forced reset."""
        with self._pair() as pair:
            history,repair,n = self._verify(pair,repair=True,point=point)
            return history[-1].seal,repair,n

    def inspect(self):
        with self._pair() as pair:
            return self._verify(pair)[0][-1].seal

    def locate(self,receipt):
        """A valid receipt identifies a recorded transition, not an external business outcome."""
        check(type(receipt) is Seal and type(receipt.seq) is int and 0 <= receipt.seq < LIMIT)
        with self._pair() as pair:
            history = self._verify(pair)[0]
            if receipt.seq >= len(history):
                return 'absent'
            return 'recorded' if history[receipt.seq].seal == receipt else 'different'

    def _write(self,pair,candidate,point=_nop):
        primary,vote = pair
        point('staged')
        self._append(vote,[candidate],False,point)
        self._append(primary,[candidate],True,point)
        tail = self._verify(pair)[0][-1]
        check(tail.seal == candidate.seal)
        point('checked')
        return tail


class Session(Owner):
    """Retain the upstream Task/Station identity checks, explicit proposal and HIA trace."""
    def __init__(self,book):
        self._lock = RLock()
        self._kernel = book.seed.kernel
        self._session = self._serial = 0
        self._tasks,self._stations = {},{}
        self._closed = False
        self._draft = None
        self.book = book
        with book._pair() as pair:
            previous = book._verify(pair)[0][-1]
            self._current = book._write(pair,_next(book.seed,previous,b'L'))
        self._era = self._current.seal.seq
        self._page = self._current.page

    def close(self):
        with self._lock:
            self._closed = True
            self._tasks.clear()
            self._stations.clear()
            self._draft = None

    @contextmanager
    def _transaction(self):
        with self._lock, self.book._pair() as pair:
            check(not self._closed)
            tail = self.book._verify(pair)[0][-1]
            check(tail.seal == self._current.seal)
            yield pair

    def _propose(self,undo,expected):
        if undo:
            check(expected is self._page)
            return _next(self.book.seed,self._current,b'U')
        check(self._draft is not None and self._draft is expected)
        verified = self._candidate()
        check(verified.raw == expected.raw and verified.epoch == expected.epoch)
        pairs = sorted((b.context,int(b.answer.bit)) for b in self._tasks.values()
                       if b.ticket is not None)
        event = b'F'+bytes(value for pair in pairs for value in pair)
        next_entry = _next(self.book.seed,self._current,event)
        check(next_entry.page.raw == verified.raw and next_entry.page.epoch == verified.epoch)
        return next_entry

    def proposed_receipt(self,expected,*,undo=False):
        """Precompute a stable identifier for later lookup after a missing acknowledgement."""
        with self._transaction():
            return self._propose(undo,expected).seal

    def _replace(self,undo,expected):
        with self._transaction() as pair:
            candidate = self._propose(undo,expected)
            self._current = self.book._write(pair,candidate,self._point)
            self._page = self._current.page
            self._draft = None
            self._tasks.clear()
            self._stations.clear()
            return self._page
