"""Versioned local user facts. One SQLite connection per Session."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import numpy as np

from .bank import Bank,FIELDS,WIDTH,CAP,MASK,tag,check,number,rows_from,sha


def names_check(names):
    check(type(names) is list and 1<=len(names)<=7 and
          all(type(x) is str and 1<=len(x)<=64 and x==x.strip() and x.isprintable() for x in names)
          and len(set(names))==len(names),'one to seven unique namespace names')


def space_id(names,name):
    check(type(name) is str and name in names,'unknown namespace')
    return names.index(name)+1


def key(names,name,subject,predicate):
    return tag(space_id(names,name),number(subject,'Q')),number(predicate,'P')


def facts(spec):
    check(type(spec) is dict and set(spec)=={'namespaces','facts'},'expected namespaces and facts')
    names=spec['namespaces']
    names_check(names)
    items=spec['facts']
    check(type(items) is list and len(items)<=CAP,'facts must be a list within capacity')
    keys=[]
    values=[]
    for row in items:
        check(type(row) is list and len(row)==4,'fact must be [namespace,Q,P,Q]')
        name,s,r,o=row
        keys.append(key(names,name,s,r))
        values.append(tag(space_id(names,name),number(o,'Q')))
    return names,rows_from(keys,values)


def plan(names,rows,ops):
    check(type(ops) is list and 0<len(ops)<=2*CAP,'transaction size')
    existing={(int(s),int(r)):(int(i),int(v)) for i,s,r,v in rows}
    available=set(range(CAP))-{p[0] for p in existing.values()}
    seen=set()
    pending=[]
    for op in ops:
        check(type(op) is list and len(op) in (4,5),'operation array')
        action,name,s,r=op[:4]
        check(action in ('add','replace','delete') and len(op)==(4 if action=='delete' else 5),
              'add/replace require a target, delete does not')
        k=key(names,name,s,r)
        check(k not in seen,'one operation per key')
        seen.add(k)
        if action=='delete':
            check(k in existing,'absent key')
            available.add(existing.pop(k)[0])
        else:
            target=tag(space_id(names,name),number(op[4],'Q'))
            if action=='add':
                check(k not in existing,'duplicate key')
                pending.append((k,target))
            else:
                check(k in existing and existing[k][1]!=target,'absent key or value unchanged')
                existing[k]=(existing[k][0],target)
    check(len(pending)<=len(available),'capacity exhausted')
    for i,(k,v) in zip(sorted(available),pending):
        existing[k]=(i,v)
    return np.array(sorted((i,s,r,v) for (s,r),(i,v) in existing.items()),dtype=FIELDS)


def connect(path):
    uri=Path(path).absolute().as_uri()+'?mode=rw'
    db=sqlite3.connect(uri,uri=True,timeout=20)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA synchronous=FULL')
    return db


def bind(names,seq,frame,digest):
    return sha(json.dumps([names,seq,digest],separators=(',',':')).encode()+frame)


def snapshot(db,names,seq,bank):
    frame=bank.frame()
    checksum=bind(names,seq,frame,bank.digest)
    db.execute('INSERT INTO history VALUES(?,?,?,?)',(seq,frame,bank.digest,checksum))
    return len(frame)


def describe(names,bank,revision,depth,size):
    return dict(namespaces=names,revision=revision,undo_available=depth,
                capacity=CAP,keys=len(bank.loc),snapshot_bytes=size,active_sha256=bank.digest)


def initialize(path,spec):
    names,rows=facts(spec)
    bank=Bank(rows)
    path=Path(path)
    os.close(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600))
    try:
        with closing(connect(path)) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('PRAGMA user_version=2401')
            db.execute('CREATE TABLE session (id INTEGER PRIMARY KEY CHECK(id=1),'
                       'names TEXT NOT NULL,revision INTEGER NOT NULL)')
            db.execute('CREATE TABLE history (seq INTEGER PRIMARY KEY,raw BLOB NOT NULL,'
                       'digest TEXT NOT NULL,checksum TEXT NOT NULL)')
            db.execute('INSERT INTO session VALUES(1,?,0)',(json.dumps(names),))
            size=snapshot(db,names,0,bank)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return describe(names,bank,0,0,size)


class Session:
    def __init__(self,path):
        self.db=connect(path)
        self.stamp=None
        try:
            check(self.db.execute('PRAGMA user_version').fetchone()==(2401,),'invalid store')
            self._sync()
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.close()

    def close(self):
        self.bank=None
        self.db.close()

    def _load(self,offset=0):
        row=self.db.execute('SELECT names,revision,seq,raw,digest,checksum,'
            '(SELECT count(*) FROM history) FROM session JOIN history ON session.id=1 '
            'ORDER BY seq DESC LIMIT 1 OFFSET ?',(offset,)).fetchone()
        check(row is not None,'nothing to undo' if offset else 'empty session')
        raw_names,rev,seq,frame,digest,checksum,count=row
        names=json.loads(raw_names)
        names_check(names)
        check(type(rev) is type(seq) is int and 0<=seq<=rev and
              type(frame) is bytes and checksum==bind(names,seq,frame,digest),'snapshot checksum')
        stamp=(rev,seq,checksum,count,len(frame))
        if stamp==self.stamp:
            bank=self.bank
        else:
            bank=Bank.restore(frame,digest)
            check(np.all((bank.sig&0xffffffff)>>29<=len(names)),'invalid namespace')
        return names,stamp,bank

    def _sync(self):
        self.names,self.stamp,self.bank=self._load()
        return self.stamp[0]

    def status(self):
        self._sync()
        rev,_,_,count,size=self.stamp
        return describe(self.names,self.bank,rev,count-1,size)

    def _update(self,ops,expect,undo):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            rev=self._sync()
            check(type(expect) is int and rev==expect,'stale revision, use status')
            if undo:
                names,stamp,old=self._load(1)
                check(names==self.names,'namespace change')
                new,writes=self.bank.patch(old.rows())
                check(new.digest==old.digest and new.frame()==old.frame(),'physical undo failed')
                gone=self.db.execute('DELETE FROM history WHERE seq=?',(self.stamp[1],))
                check(gone.rowcount==1,'lost history')
                size=stamp[4]
                count=self.stamp[3]-1
            else:
                new,writes=self.bank.patch(plan(self.names,self.bank.rows(),ops))
                size=snapshot(self.db,self.names,rev+1,new)
                count=self.stamp[3]+1
            changed=self.db.execute('UPDATE session SET revision=? WHERE id=1 AND revision=?',
                                    (rev+1,rev))
            check(changed.rowcount==1,'write conflict')
            names,stamp,verified=self._load()
            check(stamp[0]==rev+1 and stamp[3]==count and verified.digest==new.digest,
                  'commit verification failed')
        self.names,self.stamp,self.bank=names,stamp,verified
        return dict(**describe(names,verified,rev+1,count-1,size),writes=writes)

    def apply(self,ops,expect):
        return self._update(ops,expect,False)

    def undo(self,expect):
        return self._update(None,expect,True)

    def query(self,name,start,relations,*,offset=0.,seed=None,physical=False):
        rev=self._sync()
        check(type(relations) in (list,tuple) and 1<=len(relations)<=4,'one to four relations')
        s=tag(space_id(self.names,name),number(start,'Q'))
        query=(s,tuple(number(r,'P') for r in relations))
        paths,steps=self.bank.rollout([query],offset,seed)
        trace=['Q'+str(x&MASK) for x in paths[0]]
        solved=len(trace)==len(relations)
        output=dict(revision=rev,namespace=name,trace=trace,answer=trace[-1] if solved else None,
                    status='ok' if solved else 'unresolved',steps=steps)
        if physical:
            from .dense import verify
            output['dense']=verify(self.bank,query,paths[0],offset,seed)
        return output
