"""Use the admitted HIA decision ELF for all answer and reading choices."""
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import zlib

import numpy as np

from native_decision import bind,act,ELF
from window_control import SETS,FEE,GAIN,GROUP,require,schedule
from semantic_eval import baselines,collapse

HISTORIES=tuple((m,s) for subset in SETS for m in [sum(1<<i for i in subset)]
                for s in range(16) if not s&~m)
HERE=Path(__file__).resolve().parent


def solve(p,fn=None,repair=True,*,batch=None):
    n=len(p)
    rows=np.arange(n)
    records=[]
    def rank(a):
        if batch is not None:
            return batch(a)
        if fn is None and batch is None:
            return a.argmin(-1)
        j,r=act(fn,a,repair=repair)
        records.append(r)
        return j
    def answer(a):
        # Ordered groups of four. Always carry the unrounded cost to the next round.
        if fn is None and batch is None:
            return a.argmin(-1)
        c=a.reshape(n,33,4,4)
        def pad(m):
            return np.concatenate([m,np.full((*m.shape[:-1],1),2.)],-1)
        j=rank(pad(c))
        u=np.take_along_axis(c,j[...,None],-1)[...,0]
        h=rank(pad(u))
        return 4*h+np.take_along_axis(j,h[...,None],-1)[...,0]
    pay=p@np.exp(-GAIN)
    require((pay>=0).all() and len(HISTORIES)==33,'probability')
    loss=np.stack([pay[:,GROUP&m==s].sum(1) for m,s in HISTORIES],axis=1)
    choice=answer(loss)
    vals=np.take_along_axis(loss,choice[...,None],axis=-1)[...,0]
    stop={key:vals[:,i]*math.exp(int(key[0].bit_count()<2)/256) for i,key in enumerate(HISTORIES)}
    terminal={key:choice[:,i] for i,key in enumerate(HISTORIES)}
    second=np.zeros((n,4,2),dtype=int)
    initial=[stop[0,0]]
    for i in range(4):
        f=1<<i
        branches=[]
        for b,s in enumerate((0,f)):
            v=[stop[f,s]]
            for j in range(4):
                r=1<<j
                if i==j:
                    v.append(np.full(n,2.))
                else:
                    v.append((stop[f|r,s]+stop[f|r,s|r])*math.exp(FEE[j]/256))
            u=np.stack(v,-1)
            picked=rank(u)
            require((picked!=i+1).all(),"repurchase")
            second[:,i,b]=picked
            branches.append(u[rows,picked])
        initial.append((branches[0]+branches[1])*math.exp((8+FEE[i])/256))
    root=np.stack(initial,-1)
    first=rank(root)
    result=dict(first=first,second=second,decode=terminal,value=root[rows,first]*math.exp(32/256))
    details={k:sum(r[k] for r in records) for k in ('calls','ambiguous','quantization_changes','output_changes')}
    return result,details


def compare(q,ref):
    return dict(answers=sum(int((v!=ref['decode'][k]).sum()) for k,v in q['decode'].items()),
           first=int((q['first']!=ref['first']).sum()),second=int((q['second']!=ref['second']).sum()),
           value_max=float(abs(q['value']-ref['value']).max()),
           final_records=int((collapse(q)!=collapse(ref)).any(-1).sum()))


def run(train,elf):
    fn=bind(elf)
    raw=train.read_bytes()
    manifest=json.loads((HERE/'semantic-inputs.json').read_bytes())['groups']['train']
    require(hashlib.sha256(raw).hexdigest()==manifest['sha'],"training tables")
    h=np.frombuffer(zlib.decompress(raw),dtype='<i4').reshape(manifest['people'],256,16,16)
    t=(h/h.sum((1,2,3),keepdims=True)).mean(0)
    rows=baselines(int(h.sum()),t)
    rows['sparse']=np.eye(256).reshape(256,16,16)
    results={}
    for k,p in rows.items():
        base=schedule(p)
        ref,_=solve(p)
        require(not any(compare(ref,base).values()),"plain reference")
        rounded,rc=solve(p,fn,False)
        repaired,hc=solve(p,fn,True)
        diff=compare(rounded,base)
        exact=compare(repaired,base)
        require(not any(exact.values()) and hc['calls']==len(p)*(33*5+9),"full HIA policy")
        require(diff['value_max']<=math.exp(.25)*(2*4+3)*2**-30+1e-13,"aggregate")
        results[k]=dict(unrepaired=rc,repaired=hc,raw_difference=diff,final_difference=exact)
    p=rows['hierarchy']
    timing={}
    for i in range(10):
        for k in (('host','hia') if i%2==0 else ('hia','host')):
            start=time.perf_counter_ns()
            solve(p,fn if k=='hia' else None)
            dt=(time.perf_counter_ns()-start)/1e6
            timing.setdefault(k,[]).append(dt)
    return dict(elf=ELF,results=results,contexts=len(p),histories=len(HISTORIES),
           timing_ms=timing,median_ms={k:float(np.median(v)) for k,v in timing.items()})


if __name__=='__main__':
    result=run(Path(sys.argv[1]),Path(sys.argv[2]))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
