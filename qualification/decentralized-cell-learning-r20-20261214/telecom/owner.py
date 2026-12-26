"""Single SQLite adoption point. No external effects, money or peer authentication."""
from contextlib import closing
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from multiprocessing import get_context
import sqlite3, os, hashlib, json, argparse
from consensus import summary, join, materialize, Suite, training

def sha(b):
    return hashlib.sha256(b).hexdigest()

def tx(db):
    c=sqlite3.connect(db,isolation_level=None,timeout=30)
    c.execute('PRAGMA synchronous=FULL')
    c.execute('BEGIN IMMEDIATE')
    return c

def setup(db):
    with closing(tx(db)) as c:
        c.execute('CREATE TABLE scope(i INTEGER PRIMARY KEY, epoch INTEGER NOT NULL, bits BLOB)')
        c.executemany('INSERT INTO scope VALUES(?,0,NULL)',[(i,) for i in range(4)])
        c.execute('CREATE TABLE consume(id INTEGER PRIMARY KEY, parent TEXT, payload TEXT)')
        c.execute('COMMIT')

def replace(db,i,old,bits):
    if type(i)!=int or i not in range(4) or type(old)!=int or old<0:
        raise ValueError('bad index')
    if bits is not None and (type(bits)!=bytes or len(bits)!=3161):
        raise ValueError('wrong support layout')
    with closing(tx(db)) as c:
        ok=c.execute('UPDATE scope SET epoch=epoch+1,bits=? WHERE i=? AND epoch=?',
                     (bits,i,old)).rowcount==1
        c.execute('COMMIT')
        return ok

def snapshot(c):
    rows=c.execute('SELECT i,epoch,bits FROM scope ORDER BY i').fetchall()
    assert [r[0] for r in rows]==[0,1,2,3]
    v=tuple((i,epoch,sha(bits) if bits is not None else '-') for i,epoch,bits in rows)
    return sha(json.dumps(v,separators=(',',':')).encode()),[bits for i,e,bits in rows if bits is not None]

def propose(db):
    with closing(tx(db)) as c:
        parent,blocks=snapshot(c)
        c.execute('COMMIT')
    if not blocks:return None
    weights=materialize(join(blocks),21,14)
    if weights is None:return None
    return parent,sha(weights.astype('<i8').tobytes())

def consume(db,idx,proposal,crash=False):
    # Rebuild from current supports in the same local serializable transaction.
    # This commits only an internal simulation receipt.
    if proposal is None:return False
    with closing(tx(db)) as c:
        parent,blocks=snapshot(c)
        if not blocks or proposal[0]!=parent:return False
        w=materialize(join(blocks),21,14)
        if w is None or sha(w.astype('<i8').tobytes())!=proposal[1]:return False
        ok=c.execute('INSERT OR IGNORE INTO consume VALUES (?,?,?)',(idx,*proposal)).rowcount==1
        if crash:os._exit(77)
        c.execute('COMMIT')
        return ok

def race(db,proposal,q):
    q.put(consume(db,900,proposal))

def verify(s,record):
    x,y,g=training(s,groups=True)
    data=[summary(x[g%4==i],y[g%4==i]) for i in range(4)]
    ctx=get_context('spawn')
    with TemporaryDirectory() as td:
        db=Path(td)/'state.sqlite'
        setup(db)
        assert propose(db) is None
        for i,b in enumerate(data):assert replace(db,i,0,b)
        p=propose(db)
        assert p[1]==record['panels']['15']['head']
        assert consume(db,11,p)
        assert not consume(db,11,p)
        assert not consume(db,12,(p[0],'0'*64))
        same=[]
        for i,b in enumerate(data):
            before=propose(db)
            assert replace(db,i,1,None)
            current=propose(db)
            mask=15^(1<<i)
            assert current[1]==record['panels'][str(mask)]['head']
            if current[1]==before[1]:same.append(i)
            assert not consume(db,21+i,before)
            assert not replace(db,i,1,b)
            assert consume(db,31+i,current)
            assert replace(db,i,2,b)
            assert not consume(db,41+i,before)
            assert not consume(db,51+i,current)
            assert propose(db)[1]==before[1]
        assert same==[0,3]
        p=propose(db)
        proc=ctx.Process(target=consume,args=(db,800,p,True))
        proc.start()
        proc.join()
        assert proc.exitcode==77
        assert consume(db,800,p)
        q=ctx.Queue()
        jobs=[ctx.Process(target=race,args=(db,p,q)) for _ in range(4)]
        for j in jobs:j.start()
        for j in jobs:
            j.join()
            assert j.exitcode==0
        assert sum(q.get(timeout=5) for _ in jobs)==1
        for i in range(4):assert replace(db,i,3,None)
        assert propose(db) is None and not consume(db,1000,p)
        with closing(tx(db)) as c:
            n=c.execute('SELECT count(*) FROM consume').fetchone()[0]
            assert n==7 and c.execute('PRAGMA integrity_check').fetchone()==('ok',)
        return dict(equal_head_on_removal=same,stale_after_removal=4,stale_after_restore=8,
                    stale_compare_swap=4,racers=4,race_committed=1,rollback_exit=proc.exitcode,
                    committed=n,empty_refused=True,external_effects=False)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    info=verify(Suite(a.repo),json.loads((Path(__file__).resolve().parent/'evidence/consensus.json').read_bytes()))
    print(info)
    a.out.write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')
