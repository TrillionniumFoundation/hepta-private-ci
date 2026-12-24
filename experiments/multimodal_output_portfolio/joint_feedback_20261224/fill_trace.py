"""Construct private integer plans for independent replay. Input media are never exported."""
import json
import numpy as np
from fill_opt import Fill,tasks,C,require,account
from stop_price import digest,write
from debit import UNIT


def run(panel,receipt,cache,prior,models,freeze,trace,out):
    tr=json.loads(receipt.read_bytes())
    ev=json.loads(prior.read_bytes())
    data=json.loads(freeze.read_bytes())
    require(digest(receipt)==data['source'] and digest(panel)==tr['training'] and
            digest(cache)==ev['cache'],'bound inputs')
    blocks=[]
    totals=[]
    worst=0.
    counters=dict(full=0,early=0,settled=0,changed=0,swapped_invalid=0)
    for file in (panel,cache):
        n=0
        with np.load(file,allow_pickle=False) as d:
            for name,(view,eta,risk,mode) in tasks():
                path=models/(name+'.npy')
                require(digest(path)==data['models'][name]['file'],'weight')
                x=np.load(path,allow_pickle=False)
                t=Fill(d['q'],d['w'],d[view],view,eta,risk,mode)
                a,b=t.extract(x)
                first=np.floor((t.proposal@x)*UNIT).astype(np.int64)
                part=first//(2-t.confirm[:,None])
                require(np.array_equal(part,np.floor(a*UNIT)),'floor timing')
                late=np.floor(b*UNIT).astype(np.int64)
                other=np.stack([t.late[k,1-j]@x*p for k,j,p in
                       zip(t.last,t.confirm,t.charge,strict=True)])
                swapped=np.floor(other*UNIT).astype(np.int64)
                cost=C.astype(int)
                balance=(16-t.charge)*UNIT-(part+late)@cost
                bad=((part+swapped).max(1)>UNIT)|((part+swapped)@cost>(16-t.charge)*UNIT)
                require(np.all(first@cost<=15*UNIT) and (part+late).max()<=UNIT and
                        balance.min()>=0,'admission')
                _,u=account(t,a,b)
                _,v=account(t,part/UNIT,late/UNIT)
                worst=max(worst,float(abs(u-v).max()))
                blocks.append(np.column_stack([t.confirm,t.charge,first,part,late,swapped,balance]))
                n+=len(a)
                counters['full']+=int(t.confirm.sum())
                counters['early']+=int((t.charge==0).sum())
                counters['settled']+=len(a)
                counters['changed']+=int(np.any(late!=swapped,axis=1).sum())
                counters['swapped_invalid']+=int(bad.sum())
        totals.append(n)
    with trace.open('xb') as f:
        np.concatenate(blocks).astype('<u4').tofile(f)
    write(out,dict(freeze=digest(freeze),training=totals[0],evaluation=totals[1],
          trace=digest(trace),error=worst,**counters))
