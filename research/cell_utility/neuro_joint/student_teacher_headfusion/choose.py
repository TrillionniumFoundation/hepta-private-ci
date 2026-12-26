"""Freeze statistics, scores and action digests before computing any task rewards."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import mix as z
from ..student_teacher_jointhead import minimum as m

g,s,c,check=z.g,z.s,z.c,z.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","mix.py","choose.py","test_mix.py",
       "../student_teacher_gramspace/results.json","../student_teacher_gramspace/verify.py",
       "../student_teacher_gramspace/verified.json","../student_teacher_onlinefit/oracle.json",
       "../student_teacher_jointhead/minimum.py")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def project(repo):
    env=m.lines.u.environment(repo)
    telecom=m.lines.universe(env[3])
    features=[]
    panels={}
    for literal in (False,True):
        for domain in m.DOMAINS:
            if literal and domain=="air":
                continue
            for mode in m.MODES:
                # Group only by visible state, discarding all truth and probability fields.
                if domain=="air":
                    examples=(world.projection() for world in m.air.worlds())
                else:
                    examples=(("" if literal else ob.tags,ob.markers,ob.direction,ob.visible)
                              for ob,_ in telecom)
                seen=dict.fromkeys(m.state(*args,3,mode) for args in examples)
                width=len(features)
                for state in seen:
                    check(len(state.seen)==3)
                    features.append([m.r.features(state,k) for k in state.groups()])
                name="/".join((domain,mode,"literal" if literal else "canonical"))
                panels[name]=[width,len(features)]
    x=np.array(features,dtype=np.int64)
    check(len(panels)==6 and x.shape==(850,7,z.N))
    return x,panels


def decide(x,weights):
    distinct,index=np.unique(np.asarray(weights,dtype=np.int64),axis=0,return_inverse=True)
    votes=np.concatenate([z.actions(x,distinct[i:i+128]) for i in range(0,len(distinct),128)])
    return votes[index.reshape(-1)]


def examples(k,workers,slots,edits,model):
    data,where=c.stream(k,workers,slots,edits)
    # Exactly one block. Local head verification covers all four blocks.
    end=k+432
    counts=np.bincount([(who-1)%k for who in slots],minlength=k)
    return data[:end],where[:end],model[0]["q"][:end],counts


def lock(repo,source,archive,reference):
    info,edits,workers,slots,q,groups=g.material(repo,source,archive,reference)
    verified=json.loads((g.HERE/"verified.json").read_bytes())
    check(verified["archive"]==info["archive"] and verified["different"]==0)
    check(np.array_equal(q,groups[1][0]["q"][:433]))
    return edits,workers,slots,q.astype(np.int64),groups


def run(repo,source,archive,reference,output):
    start=s.clock.now()
    identity=files()
    edits,workers,slots,q,groups=lock(repo,source,archive,reference)
    tables=edits.cumsum(axis=0,dtype=np.int64)
    prep=s.clock.timing(start)
    tick=s.clock.now()
    trials={}
    tracking={}
    for k in c.SIZES:
        data,where,heads,counts=examples(k,workers,slots,edits,groups[k])
        fusion,stats=z.train(k,data,where,heads,counts,tables,q)
        trials[k]=(fusion,where,heads)
        tracking[k]=stats
    check(len({v["system"] for v in tracking.values()})==1)
    estimate=s.clock.timing(tick)
    tick=s.clock.now()
    x,panels=project(repo)
    common=decide(x,q)
    with output.open("xb") as f:
        np.save(f,common,allow_pickle=False)
        for k,(fusion,where,heads) in trials.items():
            choice=decide(x,fusion.reshape(-1,z.N)).reshape(433,2,len(x))
            local=decide(x,heads)
            check(np.array_equal(choice,choice[::-1]))
            if k==1:
                check(np.array_equal(common,choice[:,0]) and np.array_equal(local,choice[:,1]))
            for a in (choice,where,local):
                np.save(f,a,allow_pickle=False)
            tracking[k].update(local=z.hasharray(local),route=z.hasharray(where),fused=z.hasharray(choice))
    check(identity==files())
    return dict(files=identity,fields=z.COLUMNS,snapshots=z.MARKS,counterexample=z.indistinguishable(),
                public=z.hasharray(x),common=z.hasharray(common),panels=panels,cohorts=tracking,
                system_checks=len(trials)*len(q),global_q=z.hasharray(q),actions=sha256(output.read_bytes()).hexdigest()),dict(
                prepare=prep,estimate=estimate,decisions=s.clock.timing(tick),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==7)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
