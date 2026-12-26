"""Frozen calibration design for all remaining GRID recordings."""

import os

import numpy as np

import check_prices as check
import confirm_repeat as repeat
import fit_policy as fp
import grade_joint as grade
import guard
import holdout as h
import hull
import last_capture as last
import menu
import study as s


HISTORY="6d5afaf8b57c7f08c5e2a1bf3c8f15ee50869fcb1e5193fb43b40218757e99b1"
SCHEDULE="8f2346b44a7937ab1569edd44f58f0ddcf0af282714ea9264920c380558e9198"
LOCK=last.OUT/"policies.json"
SEEDS=fp.PARENTS
KINDS=("S","D")
FLAT=("flat_S","flat_D")
BOOT=815321
SAMPLE=815327


def context():
    if (s.sha(last.SCHEDULE)!=SCHEDULE or last.choice()!=h.read(last.SCHEDULE)
        or s.sha(grade.REPORT)!=guard.ESTIMATE or s.sha(repeat.REPORT)!=HISTORY):
        raise ValueError("calibration inputs")
    fifth=h.read(grade.REPORT)
    sixth=h.read(repeat.REPORT)
    _,lock=repeat.verify(sixth["plans"])
    if fifth["source"]!=s.sha(grade.__file__) or sixth["source"]!=s.sha(repeat.__file__):
        raise ValueError("versions")
    pins=dict(fifth=guard.ESTIMATE,sixth=HISTORY,schedule=SCHEDULE,sample=SAMPLE,boot=BOOT,
              design=s.sha(last.PLAN),source=s.sha(__file__),people=list(last.PEOPLE),
              model=lock["pins"]["models"],thresholds=lock["dev"]["thresholds"],
              packages={m.__name__:s.sha(m.__file__) for m in (
                  grade,check,fp,hull,menu,repeat,guard,last
              )})
    return pins,lock


def history(seed):
    fifth=h.read(grade.REPORT)
    sixth=h.read(repeat.REPORT)
    left,one=grade.load(seed,*(fifth[k] for k in ("pricing","support","admission")))
    right,two=repeat.load(seed,sixth["plans"],sixth["admission"])
    if one!=fifth["references"][seed] or two!=sixth["references"][seed] or one["model"]!=two["model"]:
        raise ValueError("history")
    keys=["quality"]
    if seed=="reference":
        keys+=["actor","root","signal","disagree","band"]
    y={k:np.concatenate((left[k],right[k])) for k in keys}
    if len(y["quality"])!=6100:
        raise ArithmeticError("request count")
    return y


def groups(base):
    actors=base["actor"]
    if not np.array_equal(actors[::2],actors[1::2]):
        raise ValueError("recording pair")
    rng=np.random.default_rng(SAMPLE)
    all_ids=[np.flatnonzero(actors[::2]==n) for n in last.PEOPLE]
    if min(map(len,all_ids))!=234 or sum(map(len,all_ids))!=3050:
        raise ArithmeticError("speaker counts")
    rows=[rng.permutation(idx)[:234] for idx in all_ids]
    result={"all":np.arange(len(actors))}
    for k,n in enumerate(last.PEOPLE):
        subset=np.concatenate([row for j,row in enumerate(rows) if j!=k])
        ids=(2*subset[:,None]+np.arange(2)).ravel()
        if (len(np.unique(ids))!=5148 or n in actors[ids]
            or not np.all(np.unique(actors[ids],return_counts=True)[1]==468)):
            raise ArithmeticError("matched deletion")
        result[str(k)]=ids
    return result


def view(data,ids):
    return {key:v[ids] for key,v in data.items()}


def linear(base,arm):
    # Sum 2^-52 integer terminal utilities, exact over the 64 outcome tickets.
    sums=check.moments(base,arm)
    _,_,v=menu.delivered(base["quality"][:,:,:4],arm["quality"][:,:,:4])
    out={k:[] for k in FLAT}
    for b in range(4):
        use=base["root"]==b
        _,_,parts=hull.fold(base["signal"][use],base["disagree"][use],
                            base["band"][use],v[use],prior=False)
        for name,mode in zip(FLAT,KINDS,strict=True):
            actions=[]
            diagnostics=[]
            for t,part in enumerate(parts):
                value=lambda tree:sum(check.vector(sums,b,t,tree,False))
                rules=list(check.programs(mode))
                best=max(rules,key=value)
                optimum=value(best)
                selected,vector=hull.lmo(part,mode,(1,1,1,1))
                if optimum!=sum(vector) or value(selected)!=optimum:
                    raise ArithmeticError("linear optimization")
                actions.append(list(best))
                diagnostics.append(dict(checked=len(rules),ties=sum(value(q)==optimum for q in rules)))
            out[name].append(dict(mode=mode,support=[dict(tickets=hull.TOTAL,actions=actions)],
                                  audit=diagnostics))
    return out


def reduced(policies):
    return {m:[dict(mode=r["mode"],support=[dict(tickets=j["tickets"],actions=j["actions"])
                                           for j in r["support"]]) for r in plans]
            for m,plans in policies.items()}


def fit():
    if (last.OUT/"graded").exists():
        raise ValueError("already graded")
    meta,_=context()
    base=history("reference")
    design=groups(base)
    stamps=h.stamp(design)
    rows={}
    for seed in SEEDS:
        arm=history(seed)
        delete={}
        for name,ids in design.items():
            a,b=view(base,ids),view(arm,ids)
            p=fp.train_group(a,b,KINDS,prior=False)
            directions=check.check_model(a,b,p,prior=False)
            examined=sum(v["checked"] for m in KINDS for v in directions[m])
            if examined!=16*(23+83):
                raise ArithmeticError("menu")
            record=dict(policies=reduced(p),directions=directions,checked=examined,
                        n=len(ids),proof=s.digest(p))
            if name=="all":
                shared=record
                shared["linear"]=linear(a,b)
            else:
                delete[name]=record
        rows[seed]=dict(shared=shared,delete=delete)
        print(seed,len(delete),flush=True)
    pins,_=context()
    if pins!=meta:
        raise ValueError("changed input")
    print(h.save(LOCK,dict(inputs=meta,subsets=stamps,rows=rows)),flush=True)


def sealed(version):
    pins,lock=context()
    bundle=h.read(LOCK)
    if s.sha(LOCK)!=version or bundle["inputs"]!=pins or set(bundle["rows"])!=set(SEEDS):
        raise ValueError("pricing")
    return {k:v["shared"]["policies"] for k,v in bundle["rows"].items()},lock


if __name__=="__main__":
    os.umask(0o077)
    fit()
