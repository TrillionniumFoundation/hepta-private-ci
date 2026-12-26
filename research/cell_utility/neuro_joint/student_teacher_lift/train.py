"""Approved teaching trajectories only. Freeze 85-dimensional transfer and ablation heads."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

from . import gateway as g
from moments import solve,quantize
from prefix import Q,root,task_root

b=g.base
a=b.a
HERE,check=g.HERE,g.check
BUDGETS=(0,1,2,4,8,9)
WIDTH=85
FILES=("PLAN.md","__init__.py","gateway.py","train.py","test_gateway.py","test_train.py",
       "../../student/retail.py","../../student/search/host.py","../../student/search/policy.py",
       "../../prefix.py","../../inputs.json","../../moments.py","../student_teacher_objective/train.py",
       "../student_teacher_objective/lock.json","../student_teacher_objective/ranker.py",
       "../student_teacher_objective/gateway.py","../student_origins/visible.py")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def training(repo,env):
    episodes,allowed,_,owners=g.inventory(repo,env[1])
    totals=Counter()
    rows=[]
    for j,name in enumerate(g.SOURCES):
        for ep in episodes[name]:
            key=task_root("airline",ep["task_id"])
            if key not in allowed:
                continue
            assignment=allowed[key]
            check(not assignment.truth)
            slot=owners.index(assignment.owner)
            totals["authorized"]+=1
            if ep["reward_info"]["reward"]!=1:
                totals["failed"]+=1
                continue
            messages=ep["messages"]
            cut,reason=g.cut(messages,assignment.owner)
            if cut is None:
                totals[reason]+=1
                continue
            calls=[c for msg in messages[cut.index:] if msg["role"]=="assistant"
                   for c in msg.get("tool_calls") or ()]
            target=g.references(calls)
            active=g.Session(*env,assignment.owner,cut.text)
            totals["profile_reads"]+=1
            if not target or not target<=set(active.handles):
                totals["missing_or_outside"]+=1
                active.finish(())
                continue
            state=[]
            visible=[]
            for pos in range(min(a.MAX,len(active.handles))):
                visible.append(active.take(pos))
                state.append(a.State(g.tags(cut.text),active.mentions,tuple(visible)))
            _,used=active.finish(())
            totals["detail_reads"]+=len(used)
            totals["observed_account"]+=int(cut.profile)
            totals["episodes"]+=1
            label=tuple(i for i,k in enumerate(active.handles) if k in target)
            totals["not_covered"]+=int(max(label)>=len(used))
            rows.append(((slot,key,j,ep["trial"]),b.Record(j,slot,tuple(state),label)))
    check(len(rows)==len(set(order for order,row in rows)))
    return [row for order,row in sorted(rows,key=lambda x:x[0])],dict(totals)


def zero():
    return np.zeros((WIDTH,WIDTH),np.int64),np.zeros(WIDTH,np.int64)


def moments(rows):
    if not rows:
        return zero()
    x,y=a.moments([pair for ep in rows for pair in b.pairs(ep)])
    check(x.shape==(WIDTH,WIDTH) and y.shape==(WIDTH,) and len(rows)<10000)
    check(np.array_equal(x,x.T) and max(int(x.max()),int(y.max()))<2**40)
    return x,y


def step(first,second,mult=1):
    return tuple(x+mult*y for x,y in zip(first,second,strict=True))


def same(x,y):
    return all(np.array_equal(u,v) for u,v in zip(x,y,strict=True))


def head(stats,prior=None):
    gram,rhs=stats
    target=rhs.astype(np.float64)
    if prior is not None:
        target+=4*np.array(prior)/Q
    return tuple(quantize(solve(gram,target[:,None]))[0])


def details(rows):
    return dict(lessons=len(rows),sources=[sum(ep.source==j for ep in rows) for j in range(3)],
                accounts=len({ep.owner for ep in rows}),pairs=sum(len(b.pairs(ep)) for ep in rows),
                details=sum(len(ep.steps) for ep in rows))


def fit(source,air):
    ref=json.loads((b.HERE/"lock.json").read_bytes())
    check(all(sha256((b.HERE/k).read_bytes()).hexdigest()==v for k,v in ref["files"].items()))
    fixed={}
    for mask in (1,2,4,7):
        demo=[ep for ep in source if mask&(1<<ep.source)]
        model,note=b.fit(demo)
        check(note==ref["models"][f"mask_{mask}"])
        key="retail" if mask==7 else "retail_"+g.SOURCES[mask.bit_length()-1]
        fixed[key]=model["set"]
    source_stats=moments(source)
    prior=fixed["retail"]
    check(prior==head(source_stats) and head(zero(),prior)==prior and len(source)==275)
    order=sorted(range(len(source)),key=lambda i:root([g.SALT,"prior",i]))
    ordered=[source[i] for i in order]
    contributions=[moments([ep for ep in air if ep.owner==i]) for i in range(9)]
    running=zero()
    prefix={}
    for k in range(10):
        if k:
            running=step(running,contributions[k-1])
        cold=[ep for ep in air if ep.owner<k]
        check(same(running,moments(cold)))
        if k not in BUDGETS:
            continue
        n=len(cold)
        check(n<=len(ordered))
        target=cold[:n//2]
        old=ordered[:n-len(target)]
        heads=dict(air=head(running),anchor=head(running,prior),pooled=head(step(running,source_stats)),
                   retail_equal=head(moments(ordered[:n])),
                   balanced=head(step(moments(target),moments(old))))
        prefix[k]=dict(air=details(cold),retail_equal=details(ordered[:n]),
                       balanced=dict(air=details(target),retail=details(old)))
        for key,x in heads.items():
            fixed[f"{key}_{k}"]=x
    for i,stats in enumerate(contributions):
        removed=step(running,stats,-1)
        refit=moments([ep for ep in air if ep.owner!=i])
        check(same(removed,refit) and head(removed,prior)==head(refit,prior))
    for part in reversed(contributions):
        running=step(running,part,-1)
    check(same(running,zero()) and head(running,prior)==prior)
    return fixed,dict(fit=prefix,prior=details(source),withdrawals=9,updates=9)


def build(repo):
    env=g.environment(repo)
    sign=sha256(env[1].model_dump_json().encode()).digest()
    _,source,counts=b.material(repo)
    air,census=training(repo,env)
    heads,report=fit(source,air)
    check(sha256(env[1].model_dump_json().encode()).digest()==sign)
    receipt=dict(files=identity(),inputs=g.PINS_A,heads={k:root(v) for k,v in heads.items()},
                 reports=report,census=census,serial_bytes=WIDTH*4,moment_bytes=(WIDTH*(WIDTH+1)//2+WIDTH)*8,
                 unit=Q,teachers=g.SOURCES)
    return receipt,heads,env


if __name__=="__main__":
    result,_,_=build(Path(sys.argv[1]))
    print(json.dumps(result,indent=2,sort_keys=True))
