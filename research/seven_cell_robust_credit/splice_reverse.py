"""Independent backward recursion, timing support and tail calculation for interval vs Q46."""
from collections import Counter
from fractions import Fraction as F
from functools import cache
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from scale_audit import check
from splice_train import PIN,S,acquire,encode,pin


def values(law):
    # Directly minimize the piecewise linear loss over breakpoints by its
    # left and right slopes, then compute the hinge using all positive atoms.
    check(min(law.values())>0 and sum(law.values())==1)
    loss = Counter()
    for (r,n),w in law.items():
        loss[-r] += w
    mass = F()
    for x in sorted(loss):
        mass += loss[x]
        if mass>F(19,20):
            eta = x
            break
    hinge = sum((x-eta)*w for x,w in loss.items() if x>eta)
    risk = eta+20*hinge
    mean = -sum(x*w for x,w in loss.items())
    calls = sum(n*w for (_,n),w in law.items())
    return dict(mean=mean,calls=calls,risk=risk,J=mean-risk/4-calls/100,eta=eta,hinge=hinge)


def sorted_rows(dist):
    return [dict(reward=str(r),calls=n,mass=str(p)) for (r,n),p in sorted(dist.items())]


def backward(obj,graph,model,legal,argmax,gate):
    actions = {}
    history = Counter()
    @cache
    def visit(i):
        state = obj["states"][i]
        mask = obj["masks"][i]
        check(list(legal(obj["public"],state))==mask)
        pred = model.predict(obj["public"],state)
        q = argmax(pred,mask)
        # Closed interval endpoints, with floor and ceiling expressed using
        # integer arithmetic on the exact representation of the Actor word.
        num,den = float(pred["bank"][7]).as_integer_ratio()
        low,rem = divmod(num*S,den)
        l,h = max(0,low-3),min(S,low+int(bool(rem))+3)
        b = gate(q,l,h)
        check(0<=b<=5 and mask[b])
        check(b==q or (min(b,q)>=4 and b+q==9))
        check(F(l,S)<=graph["posterior"][i]<=F(h,S))
        actions[i] = b
        history["actors"] += 1
        if b==0:
            return {(F(),1):F(1)}
        law = Counter()
        if b>=4:
            p = graph["posterior"][i]
            w = p if b==5 else 1-p
            check(w>=F(1,2))
            history["edits"] += int(b!=q)
            if b!=q:
                history["min_edge_units"] = min(history.get("min_edge_units",S),max(l-S//2,S//2-h))
            for r,z in ((1,w),(-1,1-w)):
                if z:
                    law[F(r),1] += z
        else:
            for weight,j,cost in graph["edges"][i][b]:
                if weight:
                    check(j>i)
                    for (reward,steps),p in visit(j).items():
                        law[reward-cost,steps+1] += weight*p
        check(sum(law.values())==1)
        return dict(law)
    law = visit(0)
    visit.cache_clear()
    return law,actions,history


def audit(root,image,opened):
    lab = Path(__file__).parent
    measured = (lab/"splice_train.json").read_bytes()
    check(pin(measured)=="e941097bcfd79c53df968e29bdce7fc57093441d1f3d3d4f70a3bc34db424ee2")
    reference = json.loads(measured)
    check(pin((lab/"splice_train.py").read_bytes())==reference["source"])
    comp,_,policy,legal,argmax,weights,refs,_,_,world,check_end = acquire(root)
    gate = mapped(image,PIN,"terminal",opened)["choose_side"]
    metrics = reference["measures"]
    keys = ("E6","Q46","B17","interval")
    pool = {k:Counter() for k in keys}
    pmfs,choices = sha256(),sha256()
    stats = Counter()
    floors = []
    for i in reversed(range(128)):
        y = f"{i:04d}"
        obj,g,_ = world(y)
        result,actions,work = backward(obj,g,policy(weights["Q46"]),legal,argmax,gate)
        if "min_edge_units" in work:
            floors.append(work.pop("min_edge_units"))
        stats.update(work)
        e,q,b = [comp.decode_pmf(refs[name][y][key]) for name,key in
                 (("Q46","parent"),("Q46","candidate"),("B17","candidate"))]
        check(e==comp.decode_pmf(refs["B17"][y]["parent"]))
        check((q==e or b==e) and result==(q if q!=e else b))
        stats["q_only" if q!=e else "b_only" if b!=e else "unchanged"] += 1
        for k,v in zip(keys,(e,q,b,result),strict=True):
            pool[k].update(v)
        pmfs.update(encode([y,sorted_rows(result)]))
        choices.update(encode([y,sorted(actions.items())]))
        stats["worlds"] += 1
    v = {k:values({atom:p/128 for atom,p in dist.items()}) for k,dist in pool.items()}
    for k,m in v.items():
        check({x:float(z) for x,z in m.items()}==metrics[k]["metrics"])
        check(pin(encode({x:str(z) for x,z in m.items()}))==metrics[k]["exact_metrics"])
    check(len({u["eta"] for u in v.values()})==1)
    for k in ("mean","risk","calls","J","hinge"):
        check(v["interval"][k]+v["E6"][k]==v["B17"][k]+v["Q46"][k])
    return dict(verified=stats,eta=str(v["E6"]["eta"]),min_flipped_gap_units=min(floors),
                inputs=check_end(),backward_pmf=pmfs.hexdigest(),backward_actions=choices.hexdigest(),
                pooled_additivity=True,source=pin(Path(__file__).read_bytes()))


if __name__=="__main__":
    fds = []
    try:
        print(json.dumps(audit(*map(Path,sys.argv[1:]),fds),sort_keys=True,indent=2))
    finally:
        while fds:
            os.close(fds.pop())
