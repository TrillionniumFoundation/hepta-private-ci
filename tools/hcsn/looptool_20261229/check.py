"""Offline package tests. Operate on synthetic facts and temporary user-owned states."""
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[var]='1'

from tools.hcsn.looptool_20261229.session import Session,initialize,facts,plan
from tools.hcsn.looptool_20261229.bank import Bank,CAP,MASK,rows_from,tag,check,sha

HERE=Path(__file__).resolve().parent


def reject(call,*args,**kwargs):
    try:
        call(*args,**kwargs)
    except ValueError:
        return
    raise ValueError('negative case accepted')


def test(tmp):
    init=json.loads((HERE/'demo.json').read_bytes())
    batch=json.loads((HERE/'batch.json').read_bytes())
    file=tmp/'demo.db'
    base=initialize(file,init)
    rel=['P1','P2','P3','P4']
    before=base['active_sha256']
    reject(facts,{'namespaces':['x','x'],'facts':[]})
    reject(facts,{'namespaces':['x'],'facts':[['x','Q1','P1','Q536870912']]})
    with Session(file) as first,Session(file) as second:
        north=first.query('north','Q1',rel,seed=290732,physical=True)
        check(north['answer']=='Q5','dense default')
        check(first.query('south','Q1',rel,offset=4.)['answer']=='Q99','namespace')
        check(first.query('north','Q1',rel[:2],offset=-4.)['answer']=='Q3','second hop')
        for extra in ({'offset':4.01},{'offset':-4.01},{'offset':float('nan')},
                      {'seed':-1},{'seed':2**32},{'offset':1,'seed':3}):
            reject(first.query,'north','Q1',rel,**extra)
        reject(first.query,'north','Q1',rel+['P5'])
        reject(first.query,'north','Q1',[])
        reject(first.query,'north','Q0',rel)
        reject(first.query,'other','Q1',rel)
        reject(first.query,'north','Q1',['P65536'])
        reject(first.apply,[['delete','north','Q4','P4'],['replace','north','Q4','P4','Q9']],0)
        reject(first.apply,[['replace','north','Q4','P4','Q8'],['delete','north','Q2','P4']],0)
        reject(first.apply,[['add','north','Q4','P4','Q9']],0)
        reject(first.undo,0)
        check(first.status()['active_sha256']==before,'rejected changes leaked')
        frame=first.bank.frame()
        reject(Bank.restore,frame[:-1],before)
        reject(Bank.restore,frame,'0'*64)
        replace=first.apply([['replace','north','Q2','P2','Q6']],0)
        check(replace['writes']['output_fields']==64 and not replace['writes']['drive_fields'],
              'two-column edit')
        reject(second.apply,batch,0)
        check(second.query('north','Q1',rel)['answer']=='Q8' and
              second.query('south','Q1',rel)['answer']=='Q99','reloaded update')
        drop=second.apply([['delete','north','Q6','P3']],1)
        partial=first.query('north','Q1',rel)
        check(partial['answer'] is None and partial['trace']==['Q2','Q6'],'deleted link')
        add=first.apply([['add','north','Q6','P3','Q4']],2)
        check(add['writes']['drive_fields']==49 and add['writes']['output_fields']==64,'insertion')
    with Session(file) as session:
        check(session.status()['active_sha256']==add['active_sha256'],'restart')
        check(session.query('north','Q1',rel)['answer']=='Q5','restart query')
        for i,expected in enumerate([drop['active_sha256'],replace['active_sha256'],before],3):
            check(session.undo(i)['active_sha256']==expected,'restore digest')
        check(session.bank.frame()==frame,'restore bytes')
        session.apply(batch,6)
        check(session.query('north','Q1',rel)['answer'] is None and
              session.query('south','Q1',rel)['answer']=='Q100','atomic batch')
        check(session.undo(7)['active_sha256']==before,'batch undo')
        session.db.execute("CREATE TEMP TRIGGER fail BEFORE INSERT ON history "
                           "BEGIN SELECT RAISE(ABORT,'test rollback'); END")
        try:
            session.apply(batch,8)
        except sqlite3.IntegrityError:
            pass
        else:
            raise ValueError('transaction failure not observed')
        check(session.status()['revision']==8 and session.bank.frame()==frame,'transaction rollback')
        with session.db:
            session.db.execute('UPDATE history SET raw=zeroblob(length(raw)) WHERE seq=0')
        reject(session.status)
    other=tmp/'empty.db'
    initialize(other,dict(namespaces=['only'],facts=[]))
    with Session(other) as empty:
        check(empty.query('only','Q1',['P1'])['status']=='unresolved','empty bank')
        empty.apply([['add','only','Q1','P1','Q1']],0)
        check(empty.query('only','Q1',['P1']*4)['answer']=='Q1','self cycle')
        empty.undo(1)
        check(empty.status()['keys']==0,'empty restoration')
    # Full occupancy. Same maximal target at every slot to stress the reference columns.
    top=tag(7,MASK)
    keys=[(top-i,65535) for i in range(CAP)]
    rows=rows_from(keys,[top]*CAP)
    full=Bank(rows)
    paths,steps=full.rollout([(s,(p,)*4) for s,p in keys],seed=290732)
    check(all(x==(top,)*4 for x in paths),'saturated capacity')
    names=['a','b','c','d','e','f','g']
    reject(plan,names,rows,[['add','a','Q1','P1','Q2']])
    edits=[['add','a','Q1','P1','Q2'],['delete','g','Q'+str(MASK),'P65535']]
    changed,w=full.patch(plan(names,rows,edits))
    answers,_=changed.rollout([(top,(65535,)),(tag(1,1),(1,))])
    check(answers==[(),(tag(1,2),)],'capacity reuse')
    inverse,_=changed.patch(rows)
    check(inverse.digest==full.digest,'capacity inversion')
    return dict(status='ok',base=base,dense=north['dense'],replace=replace['writes'],
                delete=drop['writes'],insert=add['writes'],exact_rollback=True,stale_rejected=True,
                simultaneous_sessions=True,failed_commit_recovered=True,corruption_rejected=True,
                frame_sha256=sha(frame),capacity=CAP,max_occupancy_sha256=full.digest,
                full_capacity_compact_steps=steps,reuse=w)


if __name__=='__main__':
    with TemporaryDirectory() as temp:
        print(json.dumps(test(Path(temp)),indent=2,sort_keys=True))
