"""Frozen offline observation streams and repository-balanced proper scores."""
from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
S = BASE/'causal_stem_20261229'
R = BASE/'causal_risk_20261229'
T = BASE/'causal_temporal_20261229'
H = BASE/'causal_prospect_20261229'
COLD = .1
FIXED = {
    HERE/'PLAN_ZH.md':'03990527998c84c4b7338175cc6feebe622246188c09d9844659650f78b771c8',
    H/'history.json':'1caf7b9f54ba95d4e3218bdb7f0574743c0031b030735b5633f6e2bde6777bdb',
    R/'public_panel.json':'d211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771',
    S/'panel.json':'7c0ae6e688fb8c6c6e0f258856f81be133d2a1045df0f790734fb13f1aab3cfb',
    S/'reserve.json':'7485af544dd0b5331cf08178624f88e2f456eb0409d4e092b5ad37b20811a8ec',
    R/'policy.py':'91b1fe5bebb18408c0eb9ee2bd18f3a68b042856f2aacb3d772ea079c1b084ea',
    T/'temporal.py':'a802a3476e2c34d62529e1e27825a93bc03b0a5ee80b5f8f5128f1252e44778d',
    S/'stem.py':'4b022b2287d34e19db6cb57604ebe4563e519f546c6a117ecd7b2c0e23de2239',
    S/'native.py':'982e6ba4809b5c7b908f020c7384f3180d95baa466fb6c7a8d3c74f65b4ad448',
    S/'q24_renewal.hepta':'3c31f98105b538d1b6f680d5f2fb0926b4abca0cb984250a503898bf736ff63f',
    S/'results/0.1B/weights.npz':'41a03b8bef369ba16e43e6dad44727caeef4a1c9032c6af6cbe34ba7c789b58c',
    S/'results/0.1B/ci_prior.npz':'a523b3946806f71a338d9253b2134ff52ece8c529a7f90d4bb717009ee0d0b3c',
}


def check(condition,message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def identities():
    for path,digest in FIXED.items():
        check(sha(path)==digest,'frozen input changed '+path.name)
    return {str(path.relative_to(BASE)):digest for path,digest in FIXED.items()}


def stamp(s):
    check(len(s)==20 and s.endswith('Z') and s<'2026-12-29T08:00:00Z','history-only timestamp')
    return int(datetime.fromisoformat(s).timestamp())


@dataclass(frozen=True, slots=True)
class Query:
    k:int
    now:int
    target:int
    truth:int


@dataclass(frozen=True, slots=True)
class Stream:
    repo:str
    workflow:int
    t:tuple
    run:tuple
    y:tuple
    queries:tuple


def make_stream(row,creation):
    if creation:
        records=sorted(row['events'],key=lambda r:(stamp(r['updated_at']),r['run_id']))
        t,run,y=map(tuple,zip(*[(stamp(r['updated_at']),r['run_id'],r['y']) for r in records]))
        q=[]
        for r in sorted(records,key=lambda v:(stamp(v['created_at']),v['run_id'])):
            now=stamp(r['created_at'])
            check(now<=stamp(r['updated_at']),'time travel')
            k=bisect_left(t,now)
            check(r['run_id'] not in run[:k],'self observation')
            q.append(Query(k,now,r['run_id'],r['y']))
    else:
        t,run,y=tuple(map(stamp,row['t'])),tuple(row['run_ids']),tuple(1-i for i in row['y'])
        check(all(a<b for a,b in zip(t,t[1:])),'legacy timestamps')
        q=[Query(k,t[k-1],run[k],y[k]) for k in range(8,len(t))]
    check(len(t)==len(run)==len(y)==len(set(run)) and set(y)<={0,1},'observation schema')
    check(bool(q) and all(0<=v.k<len(run) for v in q),'query schema')
    return Stream(row['repo'],row['workflow'],t,run,y,tuple(q))


def panels():
    def read(path):
        return json.loads(path.read_bytes())
    fresh=[make_stream(row,True) for row in read(H/'history.json')]
    old={e[1] for name in ('panel','reserve') for row in read(S/(name+'.json')) for e in row['events']}
    allrows=read(R/'public_panel.json')
    counts=Counter(i for row in allrows for i in row['run_ids'])
    legacy=[make_stream(row,False) for row in allrows if len(row['y'])>=9
            and all(counts[i]==1 and i not in old for i in row['run_ids'])]
    for batch,n,size in ((fresh,26,530),(legacy,40,3238)):
        check((len(batch),len({r for s in batch for r in s.run}),sum(len(s.run) for s in batch))
              ==(n,size,size),'panel size')
    return fresh,legacy


def ids(rows):
    q=[v for s in rows for v in s.queries]
    d={key:np.array([getattr(v,key) for v in q],np.int64) for key in ('target','truth','k','now')}
    d['flow']=np.repeat(np.arange(len(rows)),[len(s.queries) for s in rows])
    return d


def paired(delta):
    n=len(delta)
    loo=(delta.sum()-delta)/(n-1) if n>1 else None
    return dict(delta=float(delta.mean()),wins=int(sum(delta< -1e-10)),ties=int(sum(abs(delta)<=1e-10)),
                losses=int(sum(delta>1e-10)),drop_one_range=None if loo is None
                else [float(loo.min()),float(loo.max())])


def score(rows,idx,pred,mask):
    flows=idx['flow'][mask]
    flows_by_repo=defaultdict(list)
    for j in np.unique(flows):
        flows_by_repo[rows[j].repo].append(j)
    repos=sorted(flows_by_repo)
    sizes=np.bincount(flows,minlength=len(rows))
    def average(x):
        totals=np.bincount(flows,weights=x,minlength=len(rows))
        return np.array([(totals[f]/sizes[f]).mean() for f in (flows_by_repo[r] for r in repos)])
    y=idx['truth'][mask]
    table,repo_brier={},{}
    for key,p in pred.items():
        check(len(p)==len(mask) and np.all(np.isfinite(p)&(p>=0)&(p<=1)),'p domain '+key)
        selected=p[mask]
        alarm=(6*selected>=1)
        fp=alarm&(y==0)
        fn=~alarm&(y==1)
        sq=(selected-y)**2
        repo_brier[key]=average(sq)
        table[key]=dict(brier=float(repo_brier[key].mean()),event_brier=float(sq.mean()),
            cost5=float(average(fp+5*fn).mean()),false_alarms=int(fp.sum()),misses=int(fn.sum()))
    comparisons=[]
    for clock in ('seconds','hours','ticks'):
        m='spectrum_'+clock
        u='matched_'+clock
        comparisons.extend([(m,u),(m,'unit_'+clock),(m,'uniform_'+clock),(m,'dense'),
            (m,'persist'),(m,'modes4'),('blend_'+m,m),('blend_'+m,'dense'),
            ('blend_'+m,'blend_'+u)])
    for c in ('mean','ewma','jeffreys','prior','dense_ci'):
        comparisons.append(('spectrum_seconds',c))
    return dict(count=len(y),failures=int(y.sum()),flows=int((sizes>0).sum()),repos=repos,
        methods=table,repo_brier={k:v.tolist() for k,v in repo_brier.items()},
        paired_brier={a+'__vs__'+b:paired(repo_brier[a]-repo_brier[b]) for a,b in comparisons})


def summary(rows,idx,pred,primary_repos=None):
    allrows=np.ones(len(idx['k']),bool)
    sections={'all':allrows}
    if primary_repos is None:
        k=idx['k']
        sections.update(cold=k==0,early=(k>=1)&(k<8),mature=k>=8)
        check(all(np.all(v[k==0]==COLD) for v in pred.values()),'cold start')
    else:
        sections['distinct']=np.array([rows[i].repo not in primary_repos for i in idx['flow']])
    return {name:score(rows,idx,pred,mask) for name,mask in sections.items()}
