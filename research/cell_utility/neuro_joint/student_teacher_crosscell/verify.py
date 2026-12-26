"""Cold independent replay. Delete the held-out owner before constructing any design matrix."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import train as z

u=z.u
r=u.m.r
check=u.check


def cold(rows,cache):
    gram=rows[:,:85].T@rows[:,:85]
    rhs=rows[:,:85].T@rows[:,85]
    key=(gram.tobytes(),rhs.tobytes())
    if key not in cache:
        exact=u.oracle.exact.solve((gram+4*np.eye(85,dtype=np.int64)).tolist(),rhs.tolist())
        cache[key]=tuple(round(v) for v in exact)
    return cache[key]


def compare(trace,weights):
    state=trace.steps[-1]
    choices=tuple(state.groups())
    pred=[]
    for mask in range(8):
        if not mask:
            head=weights[0]
        else:
            head=[sum(weights[j][k] for j in (1,2,3) if mask&(1<<(j-1))) for k in range(85)]
        group,_,_=r.rank(state,head)
        pred.append(choices.index(group))
    votes=[int(choices[k]==trace.target) for k in pred]
    code=int(any(state.mentions))+2*int(r.policy.flags(state.text)[2])
    return pred,votes,code


def inspect(episodes,domains,record,cache):
    labels={}
    rows=[]
    owners=[]
    nodes=[]
    slots=[]
    for i,(ep,dom) in enumerate(zip(episodes,domains,strict=True)):
        owner=labels.setdefault((dom,ep.owner),len(labels))
        slots.append(owner)
        for state in ep.steps:
            for group in state.groups():
                rows.append([*r.features(state,group),int(ep.target==group)])
                owners.append(owner)
                nodes.append(i%3)
    check(len(labels)==24 and len(episodes)==72 and sum(len(ep.steps) for ep in episodes)==187 and len(rows)==617)
    owners=np.array(owners)
    nodes=np.array(nodes)
    rows=np.array(rows,dtype=np.int64)
    table=[]
    archive=[]
    for dropped in [*range(24),-1]:
        good=owners!=dropped
        models=[cold(rows[good],cache)]
        for node in range(3):
            models.append(cold(rows[good&(nodes==node)],cache))
        table.append(models)
        if dropped!=-1:
            local=rows[~good]
            gram=local[:,:85].T@local[:,:85]
            rhs=local[:,:85].T@local[:,85]
            archive.append(np.r_[gram[np.triu_indices(85)],rhs])
    check(np.array(table[-1]).tolist()==record["full"])
    check(sha256(np.array(table,dtype="<i4").tobytes()).hexdigest()==record["fold_digest"])
    check(sha256(np.array(archive,dtype="<i4").tobytes()).hexdigest()==record["archive_digest"])
    votes=[bytearray() for _ in range(3)]
    tally=np.zeros((4,9),np.int64)
    for i,ep in enumerate(episodes):
        selected,hits,code=compare(ep,table[slots[i]])
        votes[i%3].extend(selected)
        tally[code]+=np.array([1,*hits])
    check([sha256(row).hexdigest() for row in votes]==record["votes"])
    check(tally.tolist()==record["heldout"])
    def gate(total):
        return max(range(8),key=lambda i:(total[i+1],int(i==0),i.bit_count(),-i))
    check([gate(row) for row in tally]==record["route"])
    check(gate(tally.sum(axis=0))==record["flat"])
    return dict(validations=len(episodes),rows=len(rows),models=100,
        local=[sum(i%3==n for i in range(len(episodes))) for n in range(3)])


def run(repo):
    stamp=u.now()
    raw=(u.HERE/"models.json").read_bytes()
    item=json.loads(raw)
    check(item["files"]==z.files())
    t=u.s.t.s.t
    cases,_=t.slices(t.material(repo))
    labels=("paired_1_0","paired_2_0","paired_4_0","paired_7_0","paired_7_1","paired_7_2")
    tracker={}
    result={}
    costs=dict(prepare=u.elapsed(stamp))
    for key,tag in zip(u.CONFIG,labels,strict=True):
        tick=u.now()
        batch=cases[tag]
        records=[*batch["retail"],*batch["air"]]
        check(all(ep.source==u.badges(key)[i%3] for i,ep in enumerate(records)))
        result[key]=inspect(records,["retail"]*66+["air"]*6,item["models"][key],tracker)
        costs[key]=u.elapsed(tick)
    costs["total"]=u.elapsed(stamp)
    return dict(models=sha256(raw).hexdigest(),systems=len(tracker),verified=result),costs


if __name__=="__main__":
    check(len(sys.argv)==3)
    u.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
