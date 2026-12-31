"""Recompute every additional WikiSQL SUM accepted by the cross-source structure veto."""
from r3q_veto import Head,Table,build,lift,lower,wiki,VoteVM
from r3q_replay import lines
from r2q_frame import project,db
from rq_xcalc import stage,record
from rq_sql import execute
from rq_judge import compare
from sheet_split import sha,check,write,canonical
import gzip,json,hashlib
from pathlib import Path
from collections import Counter
def replay(train,ta,dev,da,pin):
    b=(train.dest/'r3q_veto.json').read_bytes()
    check(sha(b)==pin,'ledger')
    ledger=json.loads(b)
    check(ledger['train']==ta and ledger['dev']==da,'seals')
    vm=VoteVM(train.deps);head=Head(vm)
    one=wiki(train,ta,head);two=wiki(dev,da,head)
    accept,weights=build(one,two,vm)
    check(weights==ledger['ledger'],'recreated interference field')
    digest=hashlib.sha256();flags=[];items=[];size=0
    stats=dict(batches=0,formulas=0);truth={};c=Counter()
    for a,seal in ((train,ta),(dev,da)):
        path,m=lines(a,seal)
        t,q,refs=project(a.data,a.split,True)
        check(sha(canonical([t,q]))==m['source'],'ordering')
        source=Table(t);conn,d=db(a.data,a.split)
        with gzip.open(path,'rb')as f,gzip.open(a.out/'private_predictions.jsonl.gz','rb')as parent:
            for i,((k,text),z,line,old)in enumerate(zip(q,refs,f,parent,strict=True)):
                r=json.loads(line)
                if not r or json.loads(old)['gate']is not None:continue
                p=r['pinned']['retained'];source.register(k)
                options,keys=head.target(source,k,text,lift(p))
                if not keys or not accept('structure',keys['structure']):continue
                q1=lower(options[0]);ty=t[k]['types']
                gold=[z['sel'],z['agg'],z['conds']]
                target=execute(conn,k,ty,gold,True)
                check(not compare(conn,k,ty,p,gold,target)[3],'prior retention')
                plan=stage(conn,k,ty,q1)
                c[a.split]+=1
                if plan is None:
                    c['declined']+=1;continue
                position=len(truth)
                truth[position]=compare(conn,k,ty,q1,gold,target)[3]
                items.append(dict(position=position,item=plan,admitted=False,target=execute(conn,k,ty,q1,True)))
                size+=len(plan['index'])+1
                if size>=5200:
                    record(items,stats,digest,a.pack,flags);items=[];size=0
        conn.close()
        check(c[a.split]==ledger['stats'][a.split]['structure']['accepted'],'count')
    if items:record(items,stats,digest,train.pack,flags)
    for index,strict,near,undo,empty,n in flags:
        c.update(joint=truth[index],exact_joint=truth[index]*strict,nonempty_joint=truth[index]*near*int(n>0))
    check(len(flags)+c['declined']==c['train']+c['dev'],'coverage')
    out=dict(source=pin,stats=stats,reference=c,script=sha(Path(__file__).read_bytes()),flags=digest.hexdigest())
    print(write(train.dest/'r3q_bridge_office.json',out),out)
