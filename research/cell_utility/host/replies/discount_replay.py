"""Two local modes on the same fixed public replies. Do not export text or tables."""
from pathlib import Path
from secrets import token_bytes
from time import perf_counter_ns as clock
import json
import math
import sys
import numpy as np

from generation.data import require
from generation.discount.probability import levels,build,evaluate
from generation.peers.study import half
from generation.teachers.fit import HERE,DOMAINS,SOURCES,collect,fit,pack
from . import Answers,LEARN_ANSWER,SCORE_ANSWER
from .replay import OPT,matching


def verify(h,table):
    if h._index is None:
        return matching(h,table)
    expected=levels(table)
    for j,(keys,values) in expected.items():
        state=h._index
        require(state.counts[j]==dict(zip(keys.tolist(),values.tolist(),strict=True)),'layer')
        starts,ix,widths=np.unique(keys>>9,return_index=True,return_counts=True)
        sums=np.add.reduceat(values,ix)
        for stored,v in ((state.totals[j],sums),(state.widths[j],widths)):
            require(stored==dict(zip(starts.tolist(),v.tolist(),strict=True)),'summary')
    return dict(unique=len(table[0]),mass=int(table[1].sum()))


def check(h,owner,key,table,groups):
    ids,p=pack(groups)
    q,idx=np.unique(ids,return_inverse=True)
    probs=half(table,q) if h._index is None else evaluate(build(levels(table)),q,.75)[0]
    losses=-np.log2(probs[idx.ravel()])
    reference=np.add.reduceat(losses,np.cumsum(p.size)-p.size)/p.size
    measured=[]
    start=clock()
    for text in p.strings:
        receipt=h.observe(owner,token_bytes(32),lambda:text.decode(),score=key,**OPT)
        require(receipt.version_after==receipt.version_read and receipt.outcome=='observed','read only')
        measured.append(receipt.bits_per_symbol)
    elapsed=clock()-start
    error=float(np.abs(reference-measured).max())
    require(error<1e-10,'per reply loss')
    return dict(targets=len(ids),answers=len(measured),bits=float(np.average(measured,weights=p.size)),
                error=error),elapsed


def run(repo,d,method):
    (pool,part,_,_),manifest=fit(repo,d)
    require(manifest==json.loads((HERE/'profile.json').read_bytes())[d],'teacher identity')
    h=Answers(estimator=method)
    owners=[token_bytes(32) for _ in range(2)]
    def grants(kind):
        return [h.grant(x,kind,approved=True,ttl_seconds=1800) for x in owners]
    learn=grants(LEARN_ANSWER)
    read=grants(SCORE_ANSWER)
    wall=[]
    count=0
    loss=0.
    stats={}
    timing={}
    for j,s in enumerate(SOURCES[:2]):
        for group in collect(repo,d,s,True).content:
            for payload in group:
                start=clock()
                r=h.observe(owners[j],token_bytes(32),lambda:payload.decode(),learn=learn[j],score=read[j],**OPT)
                wall.append(clock()-start)
                require(r.outcome=='learned' and r.version_after==r.version_read+1,'write')
                n=len(payload)+1
                count+=n
                loss+=n*r.bits_per_symbol
        stats['after_'+s]=verify(h,pool if j else part[0])
    stats['online']=dict(targets=count,answers=len(wall),bits=loss/count)
    timing['learn_score_quantile_ns']=[int(v) for v in np.quantile(wall,[.5,.95,.99,1.])]
    timing['learn_score_ns']=sum(wall)
    for s in SOURCES:
        groups=collect(repo,d,s,False).content
        stats[s],timing[s]=check(h,owners[1],read[1],pool,groups)
    before=clock()
    require(h.withdraw(owners[0])==2,'remove')
    timing['remove']=clock()-before
    stats['remaining']=verify(h,part[1])
    stats['remaining_o4'],timing['remaining_o4']=check(h,owners[1],read[1],part[1],groups)
    require(h.withdraw(owners[1])==2 and not h._tables and len(h._seen)==len(wall),'remove all')
    if h._index is not None:
        for stack in (h._index.counts,h._index.totals,h._index.widths):
            require(not any(stack),'residue')
    ticket=h.grant(owners[1],SCORE_ANSWER,approved=True,ttl_seconds=60)
    empty=h.observe(owners[1],token_bytes(32),lambda:'reset',score=ticket,**OPT)
    require(abs(empty.bits_per_symbol-math.log2(257))<1e-12,'uniform')
    stats['reset_bits']=empty.bits_per_symbol
    return stats,timing


if __name__=='__main__':
    out,times={},{}
    for domain in DOMAINS:
        for mode in ('mixture','continuation'):
            name=domain+'_'+mode
            print(name,file=sys.stderr,flush=True)
            out[name],times[name]=run(Path(sys.argv[1]),domain,mode)
    print(json.dumps(dict(panels=out,wall_ns=times),allow_nan=False,sort_keys=True,indent=2))
