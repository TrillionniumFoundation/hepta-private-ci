"""Only after coefficient freeze. All domain states come from public synthetic laws."""
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np

from . import audit as a
from ..student_teacher_jointhead import minimum as m

s,check=a.s,a.check
FIELDS=("tested","changed_heads","switched","decision_mass","gain","loss","old_tie","one_grid","max_grid")
VECTORS=("minimum","maximum","initial","second","third","restored")


def scores(x,q):
    check(x.shape[1:]==(7,m.WIDTH) and q.shape[1:]==(m.WIDTH,))
    check(0<=x.min()<=x.max()<=4 and abs(q).max()<=m.LIMIT)
    check(4*m.WIDTH*m.LIMIT<2**62)
    return (x.reshape(-1,m.WIDTH)@q.astype(np.int64).T).T.reshape(len(q),len(x),7)


def outcomes(cases,targets,proposals):
    x=np.asarray([item.features for item in cases],dtype=np.int64)
    wins=np.asarray([item.counts for item in cases],dtype=np.int64)
    mass=np.asarray([item.mass for item in cases],dtype=np.int64)
    check(0<=wins.min() and (wins.sum(axis=1)<=mass).all())
    check(len(targets)*sum(map(int,mass))<2**62)
    slots=np.arange(len(x))
    exact=scores(x,targets)
    primary=exact.argmax(axis=2)
    hits=wins[slots,primary].sum(axis=1)
    best=m.minimal(cases[0].mode)
    values=m.evaluate(cases,best,True)
    control=sum(values["hits"].values())
    for j in (0,72,144,216,432):
        measured=m.evaluate(cases,targets[j].tolist(),True)
        check(sum(measured["hits"].values())==int(hits[j]))
    check(np.array_equal(primary,primary[::-1]) and np.array_equal(primary[0],primary[216]))
    regions=defaultdict(list)

    def compare(before,after,sl):
        changes=before!=after
        if not len(before):
            return [0]*len(FIELDS)
        effect=wins[slots,after]-wins[slots,before]
        previous=np.take_along_axis(sl,before[:,:,None],axis=2).squeeze(-1)
        alt=np.take_along_axis(sl,after[:,:,None],axis=2).squeeze(-1)
        check((previous>=alt).all())
        required=(previous-alt+(after>before))[changes]
        check(not len(required) or min(required)>0)
        parts=(len(before),changes.any(axis=1).sum(),changes.sum(),(mass*changes).sum(),
               np.maximum(0,effect).sum(),np.maximum(0,-effect).sum(),((previous==alt)&changes).sum(),
               (required==1).sum(),required.max(initial=0))
        return list(map(int,parts))

    natural=compare(primary[:-1],primary[1:],exact[:-1])
    check(natural[4]==natural[5])
    for i in range(6):
        sl=slice(i*72,(i+1)*72)
        nxt=slice(i*72+1,(i+1)*72+1)
        regions["segments"].append(compare(primary[sl],primary[nxt],exact[sl]))
    eligible=[]
    offsets={}
    invalid={}
    for name,q,codes,ids in proposals:
        valid=~np.isin(codes,[101,105,106])
        invalid[name]=int((~valid).sum())
        offsets[name]=(len(eligible),len(eligible)+int(valid.sum()),ids[valid])
        eligible.extend(q[valid])
    pool,index=np.unique(np.asarray(eligible,dtype=np.int32),axis=0,return_inverse=True)
    choices=np.concatenate([scores(x,pool[i:i+128]).argmax(axis=2) for i in range(0,len(pool),128)])
    stats={}
    for tag,(begin,end,ids) in offsets.items():
        stats[tag]=compare(primary[ids],choices[index[begin:end]],exact[ids])
    return dict(states=len(cases),mass=int(mass.sum()),structural=control,cap=int(wins.max(axis=1).sum()),
                estimates=[int(v) for v in (hits.min(),hits.max(),hits[0],hits[72],hits[144],hits[216])],
                integral=s.t.root(hits.tolist()),decisions=s.t.root(primary.tolist()),
                transitions=natural,segments=regions["segments"],unscored=invalid,updates=stats)


def run(repo,source,results,reference):
    start=s.clock.now()
    _,records,labels,active,identity=a.archives(source,results,reference)
    estimates=[(name,q,code,active) for name,q,code in a.proposals(records,active)]
    groups=defaultdict(list)
    env=m.lines.u.environment(repo)
    for literal in (False,True):
        for state in m.examples(env,literal):
            if len(state.state.seen)==3:
                name=state.label()[:-2]+("/literal" if literal else "/canonical")
                groups[name].append(state)
    check(len(groups)==6 and sum(len(v) for k,v in groups.items() if k.endswith('/canonical'))==622
          and sum(len(v) for v in groups.values())==850)
    prep=s.clock.timing(start)
    stamp=s.clock.now()
    data={name:outcomes(group,labels,estimates) for name,group in groups.items()}
    check(all(v["structural"]==v["cap"] for k,v in data.items() if k.endswith("/canonical")))
    return dict(numeric=identity,items=FIELDS,scores=VECTORS,panels=data),dict(
                setup=prep,integration=s.clock.timing(stamp),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==6)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
