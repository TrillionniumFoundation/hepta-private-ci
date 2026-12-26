"""Complete missing disjunctions by branching only at a violated winner set."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

from . import core as c

b,x,m,check=c.b,c.x,c.m,c.check
LIMIT=512


def options(keys):
    out={}
    for group in x.comparisons(keys):
        if len(group)>1:
            index=group[0][0][2]
            check(index not in out)
            out[index]=[np.asarray([(*delta,margin) for delta,margin,*_ in rules],dtype=np.int64)
                        for rules in group]
    return out


def covering(keys,branches,matrix,active,counter):
    counter["nodes"]+=1
    cert=c.witness(matrix,active)
    if cert:
        mask,weights=cert
        return mask,[None,weights]
    vector=c.possible([(d[:-1],d[-1]) for d in matrix],active)
    if vector is None:
        return None,None
    w=np.asarray(vector,dtype=np.int64)
    # A branch passes when any legal action beats every illegal one under the old tie order.
    failed=[]
    for key,choices in branches.items():
        if not any(np.all(a[:,:-1]@w>=a[:,-1]) for a in choices):
            failed.append((len(choices),key))
    if not failed:
        check(x.accepts(vector,keys))
        counter["feasible"]+=1
        return None,vector
    _,key=min(failed)
    choices=branches[key]
    counter["branched"]+=1
    branches={i:v for i,v in branches.items() if i!=key}
    union=0
    proofs=[]
    for block in choices:
        mask,proof=covering(keys,branches,np.vstack([matrix,block]),active,counter)
        if mask is None:
            return None,proof
        union|=mask
        proofs.append(proof)
    check(union and not union&active)
    return union,[key,proofs]


def process(data,mode,prior):
    keys,_,matrix=c.task(data,mode)
    multiple=options(keys)
    cuts={c.terms(fields):[None,proof] for fields,proof in prior["cuts"]}
    upper=[0]*c.N
    for i,w in prior["head"]:
        upper[i]=w
    count=Counter()
    for attempt in range(LIMIT):
        trial=c.cover(cuts)
        if trial.bit_count()>=sum(bool(v) for v in upper):
            break
        mask,proof=covering(keys,multiple,matrix,trial,count)
        if mask is None:
            if proof is not None:
                upper=proof
            break
        check(mask not in cuts and not trial&mask)
        cuts[mask]=proof
        cuts=c.compact(cuts)
    chosen=c.cover(cuts)
    check(x.accepts(upper,keys))
    sparse=[[i,t] for i,t in enumerate(upper) if t]
    check(len(sparse)>=chosen.bit_count())
    return dict(lower=chosen.bit_count(),candidate=list(c.indices(chosen)),head=sparse,groups=len(multiple),
                solved=len(sparse)==chosen.bit_count(),calls=dict(count),iterations=attempt+1,
                cuts=[[list(c.indices(mask)),tree] for mask,tree in cuts.items()])


def run(repo):
    tick=m.a.tick()
    cases=b.groups(repo)
    prior=json.loads((c.HERE/"solve.json").read_bytes())
    prepare=m.a.elapsed(tick)
    start=m.a.tick()
    result={mode:process(cases,mode,prior[mode]) for mode in m.MODES}
    return result,dict(setup=prepare,search=m.a.elapsed(start),total=m.a.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
