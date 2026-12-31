"""Negative transfer stress test and a shared, source-blind interference veto."""
from collections import Counter,defaultdict
from r3q_spider_scope import Scope,WEIGHTS
from r3q_spider_io import Source,PRIMARY,SPLITS
from r3q_spider_judge import parse,Unsupported,run,same
from r3q_return import Table,lift,lower
from r3q_replay import lines
from r3q_audit import session
from r2q_vote import VoteVM
from rq_sql import execute
from rq_judge import compare
from sheet_split import sha,canonical,check,write
from pathlib import Path
import json,gzip,numpy as np,hashlib
ARMS=('signal','operator','structure','star')
class Head(Scope):
    def margin(self,z):
        score=super().margin(z)
        self.trace.append((score,z))
        return score
    def target(self,db,k,text,p):
        self.trace=[]
        qs=self.revise(db,k,text,p);q=qs[0]
        if q==p:return qs,None
        high=max(self.trace)
        check(sum(v==high[0]for v,z in self.trace)==1,'unique correction')
        m=sum(1<<i for i,label in enumerate(WEIGHTS)if label in high[1])
        # No table, database, schema or example ID. Compare the effect of typed star.
        op=m*6+p[2]
        shape=op*32+min(3,len(p[3]))*8+int(any(r for c,r,v in p[3]))*4+int(q[1]==p[1])*2+int(any(type(v)is str for c,r,v in p[3]))
        return qs,dict(signal=m,operator=op,structure=shape,star=2*shape+int(p[1]==0))
def wiki(a,seal,head):
    path,m=lines(a,seal)
    old,t,q,groups,view,refs,conn,pin=session(a)
    check(view==m,'data')
    db=Table(t);observed=[]
    with gzip.open(path,'rb')as f,gzip.open(old,'rb')as prev:
        for (k,text),(_,clean),z,row,record in zip(q,groups,refs,f,prev,strict=True):
            if not clean or json.loads(record)['gate']is not None:continue
            p=json.loads(row)['pinned']['retained']
            db.register(k)
            opts,keys=head.target(db,k,text,lift(p))
            if not keys:continue
            gold=[z['sel'],z['agg'],z['conds']];ty=t[k]['types']
            value=execute(conn,k,ty,gold,True)
            hit=lambda r:bool(compare(conn,k,ty,r,gold,value)[3])
            observed.append((keys,hit(p),hit(lower(opts[0]))))
    conn.close()
    rec=json.loads((a.dest/a.split/'r3q_return.json').read_bytes())
    check(rec['seal']==seal and rec['stats']['m34']['changed']==len(observed),'paired candidate')
    return observed
def build(train,dev,vm):
    # The only feedback needed is whether the prior action was already correct.
    weights={name:set()for name in ARMS}
    results={}
    for name in ARMS:
        stages=[];mask=set()
        for data in (train,dev):
            mask.update(keys[name]for keys,right,_ in data if right)
            stages.append(len(mask))
        weights[name]=mask
        indices=np.array([6*k+4 for k in sorted(mask)],dtype='<u8')
        field=np.zeros(len(indices),dtype='<f4');original=sha(field.tobytes())
        field[:]=-32
        post=sha(indices.tobytes()+field.tobytes())
        field[:]+=32
        check(original==sha(field.tobytes()),'rollback')
        results[name]=dict(rows=stages,changed=post,base=original)
    def allows(name,k):
        i=vm('address',k,4)
        check(i==6*k+4,'address')
        val=32 if k in weights[name]else 64
        check(vm('vote',0,val)==val,'signed veto')
        return val==64
    return allows,results
def pair(row,before,after,allow):
    row.update(candidates=1,accepted=allow,gain=allow and after and not before,
               harm=allow and before and not after)
def inspect(train,ta,dev,da,scope):
    vm=VoteVM(train.deps);head=Head(vm)
    a=wiki(train,ta,head);b=wiki(dev,da,head)
    allows,ledger=build(a,b,vm)
    summaries=defaultdict(lambda:defaultdict(Counter))
    for split,data in (('train',a),('dev',b)):
        for keys,right,new in data:
            for name in ARMS:pair(summaries[split][name],right,new,allows(name,keys[name]))
    check(not any(c['harm']for r in summaries.values()for c in r.values()),'source protection')
    raw=(train.dest/'spider'/'r3q_spider_scope.json').read_bytes()
    check(sha(raw)==scope,'forecast')
    source=Source(train.corpus)
    digest=hashlib.sha256();changes=defaultdict(list)
    with gzip.open(train.dest/'spider'/'private_spider.gz','rb')as f:
        for split in SPLITS:
            for idx,(k,text)in enumerate(source.project(split)):
                p=json.loads(next(f))['typed']
                opts,keys=head.target(source,k,text,p)
                digest.update(canonical([p]+opts))
                if keys:
                    bits={name:allows(name,keys[name])for name in ARMS}
                    changes[split].append((idx,k,p,opts[0],bits))
    check(digest.hexdigest()==json.loads(raw)['forecasts'],'proposal digest')
    for split,batch in changes.items():
        code=PRIMARY if split==PRIMARY else split.split('/')[1]
        rows=source.rows(split)
        for i,k,p,q,bits in batch:
            try:gold=parse(rows[i]['sql'],source.schema[k])
            except Unsupported:
                for name in ARMS:summaries[code][name]['out_of_scope_accepted']+=bits[name]
                continue
            truth=run(source,k,gold)
            hit=lambda z:bool(same(z,gold)and truth is not None and run(source,k,z)==truth)
            before=hit(p);after=hit(q)
            for name in ARMS:pair(summaries[code][name],before,after,bits[name])
    source.close()
    rec=dict(train=ta,dev=da,scope=scope,script=sha(Path(__file__).read_bytes()),ledger=ledger,
             vm=vm.details(),stats=summaries)
    print(write(train.dest/'r3q_veto.json',rec),dict(summaries))
