"""Develop a three-step trace without opening the destination archives."""
from pathlib import Path
import sys

import numpy as np

from disc_data import check,js,h,labels,panel,BASES,CUT,FINAL,NAMES,HERE
from disc_rule import Update,paths,generation,INITIAL,CREDIT,STOCK,CHOICES

PLAN="b2965021c23d27ed670cc9747347bbaceaa5a39c"


def pins():
    return {k:h((HERE/k).read_bytes()) for k in ("disc_development.json","disc_data.py","disc_fit.py",
                                               "disc_rule.py","hia_build.json")}


def measure(task,decisions,y):
    check(len(y)==FINAL,"evaluation")
    low=(task.cheap==y).astype(np.int64)
    high=(task.full==y).astype(np.int64)
    hits=low.sum()+decisions@(high-low)
    bills=decisions.sum(axis=1,dtype=np.int64)
    return np.stack((hits,bills,16*hits-bills),axis=1)


def design(api,folder,name):
    rows,col,order,tasks,meta=panel(folder,name)
    actions=[]
    use=[]
    for pair in tasks:
        trial=[paths(api,t) for t in pair]
        actions.append(np.stack([z[0] for z in trial]))
        use.append(np.stack([z[1] for z in trial]))
    acts=np.stack(actions)
    updates=np.stack(use)
    n=len(tasks)
    check(acts.shape==(n,2,len(STOCK)+len(CHOICES),FINAL),"design")
    meta.update(actions=h(acts.tobytes()),updates=h(updates.tobytes()),
                changes=updates.sum(axis=(0,2)).tolist(),candidates=updates.size,
                decisions=acts.size,distances=n*len(BASES)*2*128*256)
    return (rows,col,order,tasks,acts,updates),meta


def observe(inputs,start,end):
    rows,col,order,tasks,acts,_=inputs
    check(0<=start<end<=len(order),"interval")
    totals=[]
    for i in range(start,end):
        y=labels(rows,col,order[i,CUT:])
        totals.append(np.stack([measure(t,m,y) for t,m in zip(tasks[i],acts[i],strict=True)]))
    return np.stack(totals)


def unrolled(parent,prior,scores,units):
    # Independent arithmetic and ordering. This implementation has no mutable
    # proposal object or native library. It reproduces the finite program.
    from fractions import Fraction
    q=4194304
    groups,level,baseline=parent
    options=[(groups^1,level,baseline),(groups^2,level,baseline),(groups^4,level,baseline),
             (groups,max(level-1,0),baseline),(groups,min(level+1,7),baseline),(groups,level,1-baseline)]
    def value(parts):
        a,b,c=parts
        return int(scores[4+a*16+b*2+c])
    left=list(range(6))
    moves=[]
    for _ in range(2):
        chosen=max(left,key=lambda j:prior[j][0])
        moves.append(chosen)
        left.remove(chosen)
    moves.append(min(left,key=lambda j:prior[j][1]))
    moves.sort()
    winner=parent
    state=list(prior)
    gains=[]
    for j in moves:
        if value(options[j])>value(winner):
            winner=options[j]
        diff=value(options[j])-value(parent)
        gains.append(diff)
        target=int(q*(Fraction(1,2)+Fraction(diff,34*units))+Fraction(1,2))
        old,used=prior[j]
        mean=Fraction(target+used*old,used+1)
        lo=int(mean)
        pick=min((lo,lo+1),key=lambda k:(abs(k-mean),abs(k-old)))
        state[j]=pick,used+1
    return tuple(moves),gains,winner,tuple(state)


def develop(folder,libs):
    learner=Update(libs)
    operator=Update(libs)
    parent=INITIAL
    prior=CREDIT
    history=[]
    for name in NAMES[:3]:
        data,meta=design(learner,folder,name)
        scores=observe(data,0,meta["tasks"]).sum(axis=(0,1))
        potential=scores[:,2]
        units=meta["tasks"]*2*FINAL
        step=generation(operator,parent,prior,potential,units)
        flat=unrolled(parent,prior,potential,units)
        check(flat==tuple(step[k] for k in ("ops","gains","rule","credit")),"unrolled equivalence")
        history.append(dict(name=name,meta=meta,step=step,units=units,
                            measures=scores.tolist(),unrolled=True))
        parent,prior=step["rule"],step["credit"]
    return dict(plan=PLAN,files=pins(),local=learner.report(),search=operator.report(),history=history)


if __name__=="__main__":
    sys.stdout.buffer.write(js(develop(*map(Path,sys.argv[1:]))))
