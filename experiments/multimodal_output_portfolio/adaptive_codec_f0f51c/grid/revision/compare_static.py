"""An exact post-hoc static comparator. Do not fit or deploy from these prices."""

import argparse
from fractions import Fraction as F
import os
from pathlib import Path

import numpy as np

import assess
import holdout as h
import menu
import policy_lock as policy
import projection as proj


def encode(x):
    return [str(x.numerator),str(x.denominator)]


def groups(base,actual):
    b,z,d=base["root"],base["signal"],base["disagree"]
    selected=np.flatnonzero(b==0)
    counts=np.bincount(z[selected],minlength=4).tolist()
    _,_,u=menu.delivered(
        base["quality"][selected,:,:4],actual["quality"][selected,:,:4]
    )
    # Every outcome utility is a binary64. Sum the original dyadics before
    # multiplying by exact event probabilities. No actor-level data are exported.
    a=[[[F() for _ in menu.EVENTS] for _ in range(2)] for _ in range(4)]
    for row,i in zip(u,selected,strict=True):
        cell=a[z[i]][d[i]&1]
        for j,v in enumerate(row):
            cell[j]+=F.from_float(float(v))
    if not all(counts):
        raise ValueError("empty stratum")

    def expected(bit,rule):
        return [(j,int(n)) for j,n in enumerate(menu.UNITS[bit,rule]) if n]

    def column(rule):
        q=[]
        for k in range(4):
            gain=sum(
                a[k][bit][j]*ticks
                for bit in range(2) for j,ticks in expected(bit,rule)
            )
            q.append(gain/(64*counts[k]))
        return tuple(q)

    prices={j:column(j) for j in (*menu.MENUS["static"],30)}
    if len(prices)!=24 or menu.RULES[30]!=menu.Rule(1,4,1):
        raise ValueError("wrong decision")
    return counts,prices


def analysis(counts,u,total):
    p=tuple(F(k,sum(counts)) for k in counts)
    v=proj.value(p,u[30])
    factor=F(sum(counts),total)
    result={}
    for label,ids in (("conditional_mix",(18,32)),("any_static",menu.MENUS["static"])):
        controls={j:u[j] for j in ids}
        weights,support,turn,edges=proj.optimize(p,controls)
        achieved=proj.value(p,proj.combine(controls,weights))
        delta=v-achieved
        result[label]=dict(
            J=float(achieved),gap=float(delta),contribution=float(delta*factor),
            exact=encode(achieved),difference=encode(delta),mixture={str(k):encode(w) for k,w in weights.items()},
            inactive_zero=[j for j,x in support.items() if x==0 and j not in weights],
            count=len(controls),iterations=turn,affine_steps=edges,
        )
    return dict(
        counts=counts,utilities={str(k):list(map(encode,col)) for k,col in u.items()},
        adaptive=float(v),exact=encode(v),limits=result,total=total,
    )


def run(home,old,out,version):
    plan=policy.approved(home,old,out,version)
    base,_=assess.load(out,"base",version)
    records={}
    for name in ("17HP","71HP"):
        x=plan["heads"][name]["4"]
        for mode,j in (("D",30),("S",5),("E",5)):
            if any(t[0][j]!=plan["counts"][0] for t in x[mode]["histograms"]):
                raise ValueError("unexpected allocation")
        actual,_=assess.load(out,name,version)
        counts,u=groups(base,actual)
        records[name]=analysis(counts,u,len(base["root"]))
    record=dict(
        policies=version,records=records,scope="root zero, cap two, post hoc",
        source=h.rg.sha(Path(__file__)),solver=h.rg.sha(Path(proj.__file__)),
    )
    print(h.save(out/"projection.json",record),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("home","old","out"):
        p.add_argument(field,type=Path)
    p.add_argument("version")
    os.umask(0o077)
    run(**vars(p.parse_args()))
