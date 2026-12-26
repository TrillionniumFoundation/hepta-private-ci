"""Population integration under the published simulator. Do not load any sampled action data."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import exact as e

act,u,check=e.act,e.u,e.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","exact.py","law.py","test_law.py")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def grouped(table,total,weights,priors,arms):
    matrix=[]
    mass=[]
    controls=[]
    digest=sha256()
    for k,(values,simple) in sorted(table.items()):
        digest.update(k)
        digest.update(np.array(values+[simple],dtype="<i8").tobytes())
        matrix.append(np.frombuffer(k,dtype="u1").reshape(7,85))
        mass.append(values)
        controls.append(simple)
    x=np.array(matrix,np.int64)
    charges=np.array(mass,np.int64)
    check(int(charges.sum())==total["weight"])
    labels=np.arange(len(x))
    sig=np.array([u.signature(item) for item in x])
    votes=np.stack([act.policy.predict(item,weights,priors,rule,0)
                    for item,rule in zip(x,controls,strict=True)])
    scores=charges[labels[:,None],votes].sum(axis=0)
    scores[-1]=total["grammar"]
    profiles=np.zeros((len(u.CONFIG),4,8),np.int64)
    chosen=(arms.reshape(-1,85)@x.transpose(0,2,1)).argmax(axis=2).reshape(len(x),len(u.CONFIG),8)
    gains=charges[labels[:,None,None],chosen]
    any_path=gains.max(axis=2).sum(axis=0)
    for j in range(4):
        profiles[:,j]=gains[sig==j].sum(axis=0)
    for i,name in enumerate(u.CONFIG):
        for method,idx in [("pool",0),("equal",7),("local0",1),("local1",2),("local2",4)]:
           check(profiles[i,:,idx].sum()==scores[act.METHODS.index(name+"/"+method)])
    matrix_top=charges[:,:7].max(axis=1).sum()
    check(scores.max()<=total["grammar"]<=total["weight"]-int(charges[:,7].sum()))
    check((any_path<=matrix_top).all() and matrix_top<=total["grammar"])
    return dict(digest=digest.hexdigest(),unique=len(x),mass=total["weight"],scores=scores.tolist(),
              free_route=any_path.tolist(),free_choice=int(matrix_top),profiles=profiles.tolist(),
              blocked=int(charges[:,7].sum()),conflict=int(charges[np.count_nonzero(charges[:,:7],axis=1)>1].sum()))


def analyze(data):
    cube=np.array(data["profiles"])
    full=np.max(cube,axis=2).sum(axis=1)
    fixed=cube.sum(axis=1).max(axis=1)
    gated=np.array([data["scores"][act.METHODS.index(name+"/routed")] for name in u.CONFIG])
    check((fixed<=full).all() and (gated<=full).all() and (full<=data["free_route"]).all())
    control_indices=[act.METHODS.index(name+"/routed") for name in u.CONFIG[:3]]
    mixed=int(gated[3:].sum())
    delta=[mixed-3*data["scores"][j] for j in control_indices]
    for control in ("pool","equal"):
        delta.append(mixed-sum(data["scores"][act.METHODS.index(name+"/"+control)]
                               for name in u.CONFIG[3:]))
    return dict(best_fixed=fixed.tolist(),best_conditional=full.tolist(),frozen=gated.tolist(),
        missed=(full-gated).tolist(),primary_numerators=delta,primary_denominator=3*data["mass"])


def mix(first,second,overlap):
    from math import lcm
    common=lcm(first["mass"],second["mass"])
    a=common//first["mass"]
    b=common//second["mass"]
    x=np.array(first["profiles"])*a
    y=np.array(second["profiles"])*b
    shared=(x+y).max(axis=2).sum(axis=1)
    split=(x.max(axis=2)+y.max(axis=2)).sum(axis=1)
    check((shared<=split).all() and not overlap)
    return dict(mass=common*2,common=shared.tolist(),named=split.tolist(),gain=(split-shared).tolist(),
                shared_matrix=first["free_choice"]*a+second["free_choice"]*b,intersection=overlap)


def run():
    stamp=u.now()
    weights,rules=act.setup()
    data=json.loads((u.HERE/"models.json").read_bytes())
    arms=np.stack([u.heads(np.array(data["models"][label]["full"],np.int64)) for label in u.CONFIG])
    times=dict(setup=u.elapsed(stamp))
    results={}
    signatures={}
    for name,generator,total in zip(e.src.SERVICES,(e.appointments,e.library),
            (24*6*12*8*60,6**5*10*60*8*60),strict=True):
        now=u.now()
        tables,meta=e.integrate(generator)
        check(meta["weight"]==total)
        rows=[]
        for j,t in enumerate(tables):
            group=grouped(t,meta,weights,rules,arms)
            group.update(analyze(group))
            rows.append(group)
            signatures[name,j]=set(t)
        results[name]=dict(meta=meta,variants=rows)
        times[name]=u.elapsed(now)
    joint=[]
    for k in range(2):
        a,b=e.src.SERVICES
        joint.append(mix(results[a]["variants"][k],results[b]["variants"][k],
                      len(signatures[a,k]&signatures[b,k])))
    times["total"]=u.elapsed(stamp)
    return dict(files=files(),teacher=act.files(),results=results,joint=joint,recipes=u.CONFIG,
        methods=act.METHODS),times


if __name__=="__main__":
    check(len(sys.argv)==2)
    u.m.p.emit(*run(),Path(sys.argv[1]))
