"""A single synthetic event stream per SQLite database. No client-supplied state."""
from dataclasses import dataclass
from contextlib import closing, contextmanager
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import struct

from runtime import D, MAGIC, TOKEN, live_token, request, check

SLOT = struct.Struct('<16sQ560s32s')
SEAL_BYTES = 32
POINTS = ('started','computed','written','committed')


@dataclass(frozen=True)
class Record:
    token: bytes
    frame: bytes
    last: bytes

    @property
    def rank(self):
        _,_,epoch,seq,tag,_ = TOKEN.unpack(self.token)
        return epoch,seq,tag


def serial(token):
    check(type(token) is bytes and len(token)==TOKEN.size,'token')
    magic,domain,n,s,t,_ = TOKEN.unpack(token)
    check(magic==MAGIC and t<=2,'unrecognized edition')
    return domain,n,s,int(t>0)


def floor_check(stamp,prior):
    if prior is None:
        return
    domain,n,s,child = serial(stamp)
    d,p,q,k = serial(prior)
    check(d==domain and n>=p and s>=q and (n>p or child>=k),'below supplied floor')
    if n==p and child==k==1:
        check(TOKEN.unpack(stamp)[4]==TOKEN.unpack(prior)[4],'different branch')
    if (n,s,child)==(p,q,k):
        check(prior==stamp,'equal-rank disagreement')


def payload(domain,epoch,frame,last):
    check(len(domain)==16 and len(frame)==560 and len(last)==32,'slot dimensions')
    data = SLOT.pack(domain,epoch,frame,last)
    return data+sha256(data).digest()


class Book:
    """All consumers must use this transaction and maintain one immutable stream domain."""
    def __init__(self,root,runtime,domain):
        self.root = Path(root).resolve()
        check(self.root.parent.parent==D and self.root.parent.name.startswith('.epoch-'),
              'isolated test directory required')
        self.file = self.root/'events.sqlite'
        self.runtime = runtime
        check(type(domain) is bytes and len(domain)==16,'domain')
        self.domain = domain

    def create(self):
        self.root.mkdir(exist_ok=False)
        with self.file.open('xb'):
            pass
        raw = payload(self.domain,0,self.runtime.engine(0).state,bytes(32))
        with self.transaction() as db:
            db.execute('CREATE TABLE entry(id INTEGER PRIMARY KEY CHECK(id=1), cell BLOB NOT NULL)')
            db.execute('INSERT INTO entry VALUES(1,?)',(raw,))
        return self

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.file.as_uri()+'?mode=rw',uri=True,timeout=20,
                                     isolation_level=None)) as db:
            db.execute('PRAGMA synchronous=FULL')
            check(db.execute('PRAGMA journal_mode').fetchone()[0]=='delete','journal mode')
            db.execute('BEGIN IMMEDIATE')
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def _read(self,db,floor):
        rows = db.execute('SELECT id,cell FROM entry').fetchall()
        check(len(rows)==1 and rows[0][0]==1,'missing stream')
        data = rows[0][1]
        check(type(data) is bytes and len(data)==SLOT.size+SEAL_BYTES,'bad length')
        check(sha256(data[:-SEAL_BYTES]).digest()==data[-SEAL_BYTES:],'inconsistent storage')
        domain,epoch,frame,last = SLOT.unpack_from(data)
        check(domain==self.domain,'wrong stream')
        token = live_token(domain,epoch,frame)
        floor_check(token,floor)
        return Record(token,frame,last)

    def inspect(self,*,floor=None):
        with self.transaction() as db:
            row = self._read(db,floor)
            self.runtime.validate(row.frame,row.rank[2])
            return row

    def locate(self,token,action,events=(),*,floor=None):
        _,receipt,_ = request(token,action,events)
        check(serial(token)[0]==self.domain,'other stream')
        row = self.inspect(floor=floor)
        if row.last==receipt:
            return 'applied_last'
        if token==row.token:
            return 'unchanged'
        return 'unknown'

    def point(self,when):
        """Used only in the process-stop tests."""

    def apply(self,token,action,events=(),*,floor=None):
        message,receipt,events = request(token,action,events)
        with self.transaction() as db:
            old = self._read(db,floor)
            self.point('started')
            epoch,frame,answer = self.runtime.apply(old.token,old.frame,message,events)
            fresh = live_token(self.domain,epoch,frame)
            check(fresh!=old.token,'token collision')
            self.point('computed')
            data = payload(self.domain,epoch,frame,receipt)
            check(db.execute('UPDATE entry SET cell=? WHERE id=1',(data,)).rowcount==1,'write')
            self.point('written')
        self.point('committed')
        return fresh,answer
