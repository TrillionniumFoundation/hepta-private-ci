"""All changed SUM candidates through isolated headless Calc, edit, undo."""
import json,gzip,hashlib
from collections import Counter
from pathlib import Path
from r3q_replay import lines
from sheet_split import sha,write,check,canonical
from r2q_frame import frame,db
from rq_xcalc import stage,record
from rq_sql import execute
def office(a,seal,arm='retained'):
    path,view=lines(a,seal)
    t,q,groups,meta=frame(a.data,a.split)
    check(view==meta,'membership')
    conn,pin=db(a.data,a.split)
    results={}
    digest=hashlib.sha256();flags=[]
    stats=dict(batches=0,formulas=0,declined=0,visited=0,attempted=0)
    todo=[];size=0
    with gzip.open(path,'rb')as f:
        for i,((k,_),(group,clean),line)in enumerate(zip(q,groups,f,strict=True)):
            if not clean:continue
            v=json.loads(line)['pinned'];stats['visited']+=1
            pred=v[arm]
            if not pred or pred==v['base']:continue
            check(pred[1]==4,'edited arm')
            stats['attempted']+=1
            job=stage(conn,k,t[k]['types'],pred)
            if job is None:
                stats['declined']+=1
                continue
            target=execute(conn,k,t[k]['types'],pred,True)
            results[i]=pred
            todo.append(dict(position=i,item=job,admitted=False,target=target))
            size+=len(job['index'])+1
            if size>=5200:
                record(todo,stats,digest,a.pack,flags);todo=[];size=0
    if todo:record(todo,stats,digest,a.pack,flags)
    from rq_judge import compare
    from r2q_frame import project
    _,qq,labels=project(a.data,a.split,True)
    check(qq==q,'ordering')
    count=Counter()
    for i,strict,near,undo,empty,n in flags:
        z=labels[i];k=q[i][0];ty=t[k]['types']
        gold=[z['sel'],z['agg'],z['conds']]
        answer=execute(conn,k,ty,gold,True)
        joint=compare(conn,k,ty,results[i],gold,answer)[3]
        count.update(joint=joint,strict_joint=joint*strict,numeric_joint=joint*near,nonempty_joint=joint*near*int(n>0))
    stats['compared_to_reference']=count
    conn.close()
    check(stats['visited']==meta['clean_n']and len(flags)+stats['declined']==stats['attempted'],'coverage')
    rec=dict(arm=arm,split=a.split,seal=seal,database=pin,agreement_bits=digest.hexdigest(),flags=sha(canonical(flags)),stats=stats)
    print(write(a.dest/a.split/'r3q_office.json',rec),stats)
    return rec
