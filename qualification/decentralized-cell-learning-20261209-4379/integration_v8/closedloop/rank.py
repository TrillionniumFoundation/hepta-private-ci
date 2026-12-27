"""Candidate ranking on categorical pre-decision observations, with fixed Q24 coefficients."""
from collections import Counter,defaultdict
from hashlib import sha256
from typing import NamedTuple
import os,json
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from retail_world import *

Q=2**24
LAMBDA=0.01


class Example(NamedTuple):
    features:tuple
    kinds:tuple
    label:int


def describe(s):
    acts=s.choices()
    # Positional features use presentation order, not identifying strings.
    pending=set(a.kind for a in acts if not s.seen(a) and s.required(a))
    flags=tuple(k in pending for k in ('user','order','product'))
    full=Counter(a.kind for a in acts)
    prior=Counter()
    fresh=Counter()
    vectors=[]
    for a in acts:
        kind=a.kind
        seen=s.seen(a)
        wanted=s.required(a)
        idx=prior[kind]
        current=[
            (kind,'constant'),
            (kind,'after',s.last),
            (kind,'seen',seen),
            (kind,'relevant',wanted),
            (kind,'remaining',flags),
            (kind,'size',min(4,full[kind])),
            (kind,'position',min(4,idx)),
            (kind,'tail',idx==full[kind]-1),
            (kind,'first_unseen_relevant',not seen and wanted and fresh[kind]==0)]
        prior[kind]+=1
        if not seen and wanted:fresh[kind]+=1
        vectors.append(tuple(current))
    return acts,tuple(vectors)


def observation(s,a):
    actions,x=describe(s)
    return Example(x,tuple(b.kind for b in actions),actions.index(a))


def reference(s):
    # A hand-written dependency traversal, intentionally exposed as a control.
    if s.orders is None:return Choice('user','current')
    for oid in s.orders:
        if oid not in s.lines:return Choice('order',oid)
    for pid in s.discovered:
        if pid in s.needed and pid not in s.products:return Choice('product',pid)
    return Choice('finish','')


def demonstrate(tools,data,uid,target):
    s=State(target)
    view=project(data,uid,False)
    rows=[]
    trace=[]
    for _ in range(BUDGET+1):
        a=reference(s)
        trace.append(a)
        rows.append(observation(s,a))
        if a.kind=='finish':
            correct,bound,_=truth(data,uid,target)
            check(s.complete() and s.answer()==correct and len(trace)==bound+1,'reference mismatch')
            return rows,trace
        s.take(a,issue(tools,view,s,a))
    raise ValueError('training demonstration exceeded budget')


class Rank:
    def __init__(self,groups,lean=False):
        # Normalization by source, then by decision, then by alternatives.
        keys=sorted({k for rows in groups for r in rows for v in r.features for k in v
                     if not lean or k[1] not in ('remaining','first_unseen_relevant','relevant')})
        self.index={k:i for i,k in enumerate(keys)}
        G=np.eye(len(keys))*LAMBDA
        H=np.zeros(len(keys))
        self.margin_pairs=0
        for rows in groups:
            for r in rows:
                encoded=np.zeros((len(r.features),len(keys)))
                for j,x in enumerate(r.features):
                    encoded[j,[self.index[k] for k in x if k in self.index]]=1
                diff=encoded[r.label]-encoded
                coeff=1/(len(groups)*len(rows)*(len(diff)-1))
                G+=coeff*diff.T@diff
                H+=coeff*diff.sum(0)
                self.margin_pairs+=len(diff)-1
        v=np.linalg.solve(G,H)
        self.q=np.rint(v*Q).astype(np.int64)
        check(max(abs(self.q))<=8*Q,'coefficient range')
        self.weights={k:int(self.q[i]) for k,i in self.index.items()}
        self.info=dict(features=len(keys),margin_pairs=self.margin_pairs,
                       max_normal_residual=float(abs(G@v-H).max()),
                       head_sha256=sha256(json.dumps([[k,self.weights[k]] for k in keys],
                                                separators=(',',':')).encode()).hexdigest())
    def scores(self,x):
        return [sum(self.weights.get(k,0) for k in v) for v in x]
    def choose(self,s,mask=False):
        actions,x=describe(s)
        scores=self.scores(x)
        if mask:
            allowed=s.pending() or [Choice('finish','')]
            indices=[i for i,a in enumerate(actions) if a in allowed]
        else:indices=range(len(actions))
        best=max(indices,key=scores.__getitem__)
        return actions[best]


def frozen_models(archive,examples):
    return {'archive':Rank([archive]),'reference_fit':Rank([examples]),
            'equal_mix':Rank([archive,examples]),'reference_lean':Rank([examples],lean=True)}


def diagnostic(model,examples):
    totals=Counter()
    for row in examples:
        totals['samples']+=1
        scores=model.scores(row.features)
        best=scores.index(max(scores))
        truth=row.kinds[row.label]
        same=[i for i,k in enumerate(row.kinds) if k==truth]
        totals['ties']+=scores.count(max(scores))>1
        totals['class_correct']+=row.kinds[best]==truth
        totals['binding_correct']+=best==row.label
        if len(same)>1:
            totals['multiple_bindings']+=1
            totals['pointer_if_class_known']+=max(same,key=scores.__getitem__)==row.label
        if truth!='finish':
            totals['read_samples']+=1
            totals['read_exact']+=best==row.label
    return dict(totals)
