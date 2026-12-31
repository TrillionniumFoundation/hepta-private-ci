"""Diagnostic ceiling. Integer elimination only, no returned maximizing policy."""
from collections import Counter,defaultdict
from itertools import product
from pathlib import Path
from functools import lru_cache
import sys,json,hashlib
import numpy as np
from rq_clock import ClockHead,Bank,reopen
from rq_control import restore
from rq_slots import prepared,columns,compile_query
from rq_frame import frame,parse
from rq_judge import exact
from sheet_split import check,write,sha,canonical
HERE=Path(__file__).resolve().parent
def key(x,role):
    if not any(x):return None,1
    sign=next(v for v in x if v)
    return (role,tuple(sign*v for v in x)),sign
def flip(v,s):
    return 3-v if v and s<0 else v
class Relax:
    def __init__(self,physical):
        self.physical=physical
        self.canonical={}
        self.read=set()
        self.override=None
    def decide(self,x,r,policy):
        k,s=key(x,r)
        if self.override is None:
            v=self.physical.decide(x,r,'clock')
            if k is None:check(v==0,'neutral')
            else:
                self.read.add(k)
                check(self.canonical.setdefault(k,flip(v,s))==flip(v,s),'deterministic odd')
            return v
        if k is None:return 0
        return flip(self.override[k],s)
class AnyRole:
    def __init__(self,agg,ops):self.agg=agg;self.ops=ops
    def run(self,events,mode):return [20*int(i==self.agg)for i in range(6)],self.ops
def structural(pkt,target):
    # Allow each condition and aggregate an arbitrary label per query. Keep column and literal choices.
    w,ty,e,places,tok,(sel,conds,risk),flat=pkt
    if not sel:return False
    desired={col:o for col,o,v in target[2]}
    check(len(desired)==len(target[2]),'unique gold predicate column')
    ops={places[i]:desired.get(col,0)for i,col,v,s in conds}
    for a in range(6):
        pred,_=compile_query(pkt,'main','clock',AnyRole(a,ops))
        if pred is not None and exact(pred)==exact(target):return True
    return False
def trim(keys,factor):
    for i in reversed(range(len(keys))):
        if np.all(factor==np.take(factor,[0],axis=i)):
            factor=np.take(factor,0,axis=i)
            keys=keys[:i]+keys[i+1:]
    return keys,factor
def expand(v,k,union):
    return v.reshape(tuple(3 if z in k else 1 for z in union))
def eliminate(factors):
    # All axes are sorted by canonical role and pulse stream, not by observed labels.
    work={k:a.copy()for k,a in factors.items()}
    digest=hashlib.sha256()
    maximum=updates=0;width=Counter()
    while any(work):
        nb=defaultdict(set)
        for scope in work:
            for i in scope:nb[i].update(scope)
        z=min(nb,key=lambda i:(len(nb[i]),i))
        total=tuple(sorted(nb[z]))
        n=len(total);check(n<=13,'tree width')
        maximum=max(maximum,n);width[n]+=1
        joint=np.zeros((3,)*n,dtype='<i8')
        for scope in [s for s in work if z in s]:
            joint+=expand(work.pop(scope),scope,total)
            updates+=joint.size
        keep=tuple(i for i in total if i!=z)
        value=np.asarray(joint.max(axis=total.index(z)),dtype='<i8')
        digest.update(canonical([n,total.index(z)]));digest.update(value.tobytes())
        work[keep]=work.get(keep,0)+value
    return dict(ceiling=int(work.get((),0)),eliminated=sum(width.values()),scope_size=dict(width),maximum=maximum,
                additions=updates,trace=digest.hexdigest())
def diagnostic(model_dir,folder,session,pin):
    raw=(session/'rq_seal.json').read_bytes()
    check(sha(raw)==pin,'pin')
    auth=json.loads(raw)
    b=(session/'private_predictions.json').read_bytes()
    check(sha(b)==auth['predictions'],'forecasts')
    preds=json.loads(b)
    fold=auth['partition']
    t,q,fr,meta=frame(folder,fold)
    check(meta==auth['data'],'projection')
    tabs,pairs,refs=parse(folder,fold,True)
    check(pairs==q and tabs==t,'alignment')
    rec=json.loads((model_dir/'rq_child.json').read_bytes())
    relax=Relax(Bank(reopen(rec['clock'])))
    head=ClockHead(restore(rec['packets']),relax)
    cache={};counts=Counter();degree=Counter();rawdegree=Counter()
    factors={};protected={};widths=Counter()
    M=meta['clean_n']+1
    tick=hashlib.sha256()
    for (name,text),z,(_,clean),pred in zip(q,refs,fr,preds,strict=True):
        if not clean:continue
        counts['total']+=1
        if name not in cache:cache[name]=columns(t[name])
        pkt=prepared(cache[name],text)
        gold=[z['sel'],z['agg'],z['conds']]
        relax.read.clear();relax.override=None
        original,_=compile_query(pkt,'main','clock',head)
        check(canonical(original)==canonical(pred['clock']),'frozen')
        baseline=int(original is not None and exact(original)==exact(gold))
        counts['original']+=baseline
        anywhere=structural(pkt,gold)
        counts['structural']+=anywhere
        scope=tuple(sorted(relax.read))
        rawdegree[len(scope)]+=1
        check(len(scope)<=9,'query width')
        truth=np.empty((3,)*len(scope),dtype='<i8')
        for row in product(range(3),repeat=len(scope)):
            relax.override=dict(zip(scope,row))
            val,_=compile_query(pkt,'main','clock',head)
            truth[row]=int(val is not None and exact(val)==exact(gold))
        check(int(truth[tuple(relax.canonical[k]for k in scope)])==baseline,'replay')
        scope,truth=trim(scope,truth)
        degree[len(scope)]+=1
        if bool(np.max(truth)):
            check(anywhere,'outer bound')
            counts['local']+=1
        if bool(np.min(truth)):counts['always']+=1
        tick.update(canonical([len(scope),baseline]));tick.update(truth.tobytes())
        factors[scope]=factors.get(scope,0)+truth
        penalty=M*(1-truth)if baseline else 0
        protected[scope]=protected.get(scope,0)+truth-penalty
    for bank in [factors,protected]:
        check(sum(int(v[tuple(relax.canonical[k]for k in scope)])for scope,v in bank.items())==counts['original'],'protected original')
    upper=eliminate(factors)
    pinall=eliminate(protected)
    check(counts['original']<=pinall['ceiling']<=upper['ceiling']<=counts['local']<=counts['structural']<=counts['total'],'nesting')
    used=Counter(k[0]for k in relax.canonical)
    return dict(seal=pin,split=fold,counts=counts,distinct_nonzero_roles=used,untrimmed=rawdegree,
        arity=degree,truth_digest=tick.hexdigest(),maxsum=upper,no_losses=pinall,penalty=M)
