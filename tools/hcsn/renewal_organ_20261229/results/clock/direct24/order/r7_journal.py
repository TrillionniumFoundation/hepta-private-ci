"""Closed research profiles, local-only SQLite installation, checked parent and LIFO undo.
The caller must construct this object using verified profiles in a trusted evaluator.
"""
from pathlib import Path
import json,sqlite3,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
from r7_core import sha,need,bits,apply
from contextlib import contextmanager
def connect(path):
    q=sqlite3.connect(str(path),isolation_level=None,timeout=4)
    need(q.execute('PRAGMA journal_mode=WAL').fetchone()==('wal',),'WAL required')
    q.execute('PRAGMA synchronous=FULL')
    q.execute('PRAGMA wal_autocheckpoint=0')
    return q
@contextmanager
def transaction(q):
    q.execute('BEGIN IMMEDIATE')
    try:
        yield
        q.execute('COMMIT')
    except BaseException:
        if q.in_transaction:q.execute('ROLLBACK')
        raise
def create(q):
    with transaction(q):
        q.execute('CREATE TABLE head(id INTEGER PRIMARY KEY CHECK(id=1), seq INTEGER, ref TEXT, core TEXT, digest TEXT, body BLOB)')
        q.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, kind TEXT, ppm INTEGER, old TEXT, new TEXT, flips TEXT)')
        q.execute('INSERT INTO head VALUES(1,0,?,?,?,?)',(c.REFERENCE,c.CORE,c.ROOT,c.initial()))
def view(q):
    row=q.execute('SELECT seq,ref,core,digest,body FROM head WHERE id=1').fetchone()
    need(row is not None and row[1:3]==(c.REFERENCE,c.CORE),'state identity')
    bits(row[4]);need(sha(row[4])==row[3],'body drift')
    return row
def check(q):
    head=view(q)
    W=c.initial();stack=[];count=0
    for i,kind,ppm,old,new,raw in q.execute('SELECT * FROM events ORDER BY seq'):
        count+=1
        need(i==count and old==sha(W),'event chain')
        idx=json.loads(raw)
        if kind=='write':
            stack.append((old,new,ppm,idx))
        elif kind=='undo':
            need(stack and stack.pop()==(new,old,ppm,idx),'undo chain')
        else:raise ValueError('event type')
        W=apply(W,idx)
        need(sha(W)==new,'event content')
    need(count==head[0] and W==head[4],'head consistency')
    return head,stack
class Policy:
    def __init__(self,verified):
        self.rows={};self.heads={c.ROOT}
        for row in verified:
            z=row['check']
            need(z['before'] in self.heads and z['after'] not in self.heads,'profile path')
            self.heads.add(z['after'])
            self.rows[z['before'],z['after'],z['ppm']]=tuple(z['flips'])
    def commit(self,q,expected,kind,ppm,idx,*,observe=None):
        with transaction(q):
            head,stack=check(q)
            seq,ref,core,old,W=head
            need(expected==head[:4] and old in self.heads,'stale or changed parent')
            need(type(ppm)is int and 0<ppm<=100000 and kind in('write','undo'),'transition type')
            V=apply(W,idx);new=sha(V)
            if kind=='write':
                need(self.rows.get((old,new,ppm))==tuple(idx),'uncertified edit')
            else:
                need(stack and stack[-1]==(new,old,ppm,list(idx)),'undo order')
                need(self.rows.get((new,old,ppm))==tuple(idx),'uncertified undo')
            q.execute('INSERT INTO events VALUES(?,?,?,?,?,?)',(seq+1,kind,ppm,old,new,json.dumps(list(idx))))
            if observe is not None:observe('log')
            cursor=q.execute('UPDATE head SET seq=?,digest=?,body=? WHERE id=1 AND seq=? AND digest=? AND core=?',
                       (seq+1,new,V,seq,old,core))
            need(cursor.rowcount==1,'compare and swap')
            if observe is not None:observe('head')
        if observe is not None:observe('done')
        return seq+1,ref,core,new
