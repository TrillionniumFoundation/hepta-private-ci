"""Rebuild and match the whole prefix lock before deriving the two hidden target bits."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import log,sqrt
from pathlib import Path
import sys

from . import act as x
from ..student_teacher_lift import score as s
from prefix import encoded

p,a,l,y,check,HERE=x.p,x.a,x.l,x.y,x.check,x.HERE


def target(row,seed,index):
    """Reconstruct against the simulator's handle order, independently of the finite-law solver."""
    if row.kind in ("pair","route"):
        roles="AB"
        bit=0
    elif row.kind in l.AMBIGUOUS:
        bit=y.draw(seed,index,"latent").randrange(2)
        roles="AB"[bit]
    elif row.kind=="correction":
        bit=row.direction
        roles="AB"[bit]
    else:
        bit=0
        roles="C" if row.kind=="unique" else "A"
    expected={row.by_slot.index(z) for z in roles}
    check(set(l.World(row.kind,row.order,bit).target())==expected)
    return expected


def interval(diff):
    n=diff[1]+diff[0]+diff[-1]
    check(n>0 and n==sum(diff.values()))
    shift=Q(diff[1]-diff[-1],n)
    radius=sqrt(2*log(40)/n)
    lower,upper=max(-1,float(shift)-radius),min(1,float(shift)+radius)
    return dict(wins=diff[1],ties=diff[0],losses=diff[-1],delta=str(shift),accounts=n,
                lower=lower,upper=upper,pass_primary=lower>0)


def evaluate(lock,records,seed):
    n=lock["accounts"]
    methods=lock["methods"]
    check(len(records)==n and len(methods)==len(set(methods))==l.OLD+len(l.MODES))
    check(sha256((seed+"\n").encode()).hexdigest()==lock["seed"])
    counts=Counter()
    totals={budget:{method:Counter() for method in methods} for budget in a.BUDGET}
    shifts={budget:Counter() for budget in a.BUDGET}
    detail={k:{method:Counter() for method in methods} for k in l.KINDS}
    for index,row in enumerate(records):
        counts[row.kind]+=1
        labels=target(row,seed,index)
        direct=row.kind in l.PUBLIC
        decisions=iter(row.decisions)
        check(len(row.decisions)==len(methods)*len(a.BUDGET))
        for b in a.BUDGET:
            values={}
            for method in methods:
                out=p.unpack(next(decisions),b)
                val=s.metrics(out,labels,b,direct,False)
                values[method]=s.units(val)
                totals[b][method].update(val)
                if b==3:
                    detail[row.kind][method].update(val)
            delta=values["anchor_4"]-values["air_4"]
            check(delta in (-50,0,50))
            shifts[b][delta//50]+=1
    for k in ("details","profiles"):
        check(sum(val[k] for bucket in totals.values() for val in bucket.values())==lock[k])
    def pack(bucket):
        return s.pack({k:s.summary(v) for k,v in bucket.items()},s.COLUMNS)
    results={b:pack(v) for b,v in totals.items()}
    details={k:pack(v) for k,v in detail.items() if counts[k]}
    paired={b:[v[1],v[0],v[-1]] for b,v in shifts.items()}
    return dict(primary=interval(shifts[3]),counts=counts,totals=results,by_kind=details,columns=s.COLUMNS,
                paired=paired,pair_order=["wins","ties","losses"])


def run(repo,dry=False):
    start=a.tick()
    row,records,timing=x.run(repo,dry)
    source=(HERE/("dry.json" if dry else "actions.json")).read_bytes()
    check(json.loads(encoded(row))==json.loads(source))
    stamp=a.tick()
    seed=y.DRY if dry else y.parse((HERE/"seed.txt").read_bytes())
    result=evaluate(row,records,seed)
    result.update(lock=sha256(source).hexdigest(),dry=dry)
    timing["score"]=a.elapsed(stamp)
    timing["replay"]=timing.pop("total")
    timing["total"]=a.elapsed(start)
    return result,timing


if __name__=="__main__":
    check(len(sys.argv)==3 or len(sys.argv)==4 and sys.argv[3]=="--dry")
    p.emit(*run(Path(sys.argv[2]),len(sys.argv)==4),Path(sys.argv[1]))
