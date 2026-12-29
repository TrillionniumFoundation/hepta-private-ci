"""SQLite transaction and physical reload. Single-connection ownership per Session."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3

from .engine import Physical,ROOT,PARENT,CAPACITY,check,sha,patch,identifiers,unpack
from .source import load_world,EDITED


def connect(path):
    db=sqlite3.connect(Path(path).absolute().as_uri()+'?mode=rw',uri=True,timeout=30)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA synchronous=FULL')
    return db


def save(db,m,rev,expected=None):
    body=m.frame()
    digest=m.model.digest()
    check(expected is None or digest==expected,'unexpected model digest')
    db.execute('INSERT INTO snapshots VALUES(?,?,?,?)',(rev,body,sha(body),digest))
    return digest


def describe(m,rev,depth,digest):
    return dict(revision=rev,undo_available=depth,keys=len(m.slots),capacity=CAPACITY,
                parameters=m.layout['scalars'],tensors=m.layout['full_tensors'],
                parent_sha256=PARENT,model_sha256=digest)


def initialize(path,triples=None,*,source=None,world=None,edited=False,kit=ROOT):
    if source is not None:
        check(triples is None and world in EDITED,'world required, no user facts during import')
        start=load_world(source,world,False)
        goal=load_world(source,world,True) if edited else None
    else:
        check(world is None and not edited,'world and edited require a source')
        start=identifiers([] if triples is None else triples)
        goal=None
    path=Path(path)
    check(not path.exists(),'existing session')
    m=Physical(kit)
    writes=m.install(start)
    os.close(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600))
    try:
        with closing(connect(path)) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('PRAGMA user_version=1')
            db.execute('CREATE TABLE meta(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL)')
            db.execute('CREATE TABLE snapshots(id INTEGER PRIMARY KEY,body BLOB NOT NULL,'
                       'checksum TEXT NOT NULL,model TEXT NOT NULL)')
            digest=save(db,m,0)
            rev=0
            if goal is not None:
                writes=m.install(goal)
                digest=save(db,m,1,EDITED[world])
                rev=1
            db.execute('INSERT INTO meta VALUES(1,?)',(rev,))
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return dict(**describe(m,rev,rev,digest),last_writes=writes)


class Session:
    def __init__(self,path,kit=ROOT):
        self.db=connect(path)
        self.stamp=None
        self.dirty=False
        try:
            check(self.db.execute('PRAGMA user_version').fetchone()==(1,),'unknown format')
            self.m=Physical(kit)
            self.sync()
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()
        self.m=None

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.close()

    def read(self,offset=0):
        row=self.db.execute('SELECT revision,s.id,s.body,s.checksum,s.model,'
            '(SELECT count(*) FROM snapshots) FROM meta JOIN snapshots AS s ON meta.id=1 '
            'ORDER BY s.id DESC LIMIT 1 OFFSET ?',(offset,)).fetchone()
        check(row is not None,'no earlier state' if offset else 'empty store')
        rev,head,body,checksum,digest,total=row
        check(type(rev) is int and type(head) is int and 0<=head<=rev and
              sha(body)==checksum and total>=1,'invalid snapshot')
        return (rev,head,checksum,digest,total),body

    def sync(self):
        stamp,body=self.read()
        if self.dirty:
            self.m.reset()
            self.stamp=None
        if stamp!=self.stamp:
            self.dirty=True
            self.m.install(unpack(body))
            check(self.m.frame()==body and self.m.model.digest()==stamp[3],'restore mismatch')
            self.stamp=stamp
            self.dirty=False
        return self.stamp[0]

    def status(self):
        self.sync()
        return describe(self.m,self.stamp[0],self.stamp[4]-1,self.stamp[3])

    def query(self,start,relations):
        rev=self.sync()
        answer=self.m.query_many([(start,relations)])[0][0]
        return dict(revision=rev,**answer)

    def ask(self,parser,text):
        return dict(revision=self.sync(),**self.m.ask(parser,text))

    def apply(self,ops,expect):
        return self._commit(ops,expect,False)

    def undo(self,expect):
        return self._commit(None,expect,True)

    def _commit(self,ops,expect,undo):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            rev=self.sync()
            check(type(expect) is int and expect==rev,'stale revision')
            if undo:
                earlier,body=self.read(1)
                plan=unpack(body)
            else:
                plan=patch(self.m.slots,ops)
            self.dirty=True
            writes=self.m.install(plan)
            if undo:
                check(self.m.frame()==body and self.m.model.digest()==earlier[3],'undo mismatch')
                changed=self.db.execute('DELETE FROM snapshots WHERE id=?',(self.stamp[1],))
                check(changed.rowcount==1,'head lost')
                digest=earlier[3]
            else:
                digest=save(self.db,self.m,rev+1)
            changed=self.db.execute('UPDATE meta SET revision=? WHERE id=1 AND revision=?',
                                    (rev+1,rev))
            check(changed.rowcount==1,'revision conflict')
            stamp,_=self.read()
            check(stamp[0]==rev+1 and stamp[3]==digest,'commit mismatch')
        self.stamp=stamp
        self.dirty=False
        return dict(**describe(self.m,rev+1,stamp[4]-1,digest),last_writes=writes)
