"""Exhaust every legal contraction and exactly check marginal dimensions over rational rows."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import topology as p
from ..student_teacher_coldmeta import run as old

t,w,check,clock=old.t,old.w,p.check,old.clock
HERE=Path(__file__).parent
CASES=((4,2),(4,18),(8,18),(14,18))
LIMITS=tuple(range(2,15))
RANKS=tuple(range(19))
FILES=("PLAN.md","__init__.py","topology.py","placement.py","test_select.py",
       "../student_teacher_treecert/results.json","../student_teacher_treeroute/results.json",
       "../student_teacher_treecert/wire.py","../student_teacher_coldmeta/results.json")
MOVE=p.N*(2*w.HEADER.size+p.WORD.size)


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def rank(rows):
    pivots={}
    for group in rows:
        v={i:Fraction(1) for i in group}
        while v:
            j=min(v)
            q=v[j]
            if j not in pivots:
                pivots[j]={i:r/q for i,r in v.items()}
                break
            for i,f in pivots[j].items():
                v[i]=v.get(i,0)-q*f
                if not v[i]:
                    del v[i]
    return len(pivots)


def audit(mask):
    old_parent,old_children,old_paths,base=p.route(0)
    parent,kids,paths,groups=p.route(mask)
    omit=p.skipped(mask)
    check(base[:3]==groups[:3])
    added=Counter()
    for i in p.ALL:
        prior={base[j] for j in old_children[i]}
        after={groups[j] for j in kids[i]}
        if i:
            check(set(paths[i])<=set(old_paths[i]))
            check(groups[i]==(frozenset({i}) if i in omit else base[i]))
            expected=next(j for j in (*old_paths[i][1:],0) if j not in omit)
            check(expected==parent[i])
        difference=after-prior
        added["single"]+=sum(len(row)==1 for row in difference)
        added["group"]+=sum(len(row)>1 for row in difference)
        extra=rank(prior|after)-len(prior)
        check(extra==max(0,len(after)-len(prior)))
        added["rank"]+=extra
        added["receivers"]+=int(extra>0)
        added["maximum_increment"]=max(added["maximum_increment"],extra)
    k=len(omit)
    front=sum(old_parent[j] not in omit for j in omit)
    moved=sum(parent[i]!=old_parent[i] for i in p.IDS)
    check(moved==2*k==added["rank"] and added["single"]+added["group"]==2*k+front)
    check(all(len(x)%2==0 for x in kids))
    return dict(**added,moved=moved,fanout=max(map(len,kids)),maximum_depth=max(map(len,paths)))


def select(slots):
    counts=Counter(slots)
    check(len(slots)==72 and set(counts)==set(p.IDS))
    inventory={}
    for mask in p.MASKS:
        meta=audit(mask)
        hops=sum(counts[i]*len(p.route(mask)[2][i]) for i in p.IDS)
        inventory[mask]=dict(**meta,hops=hops)
    chosen={}
    for d in LIMITS:
        for q in RANKS:
            feasible=[k for k,x in inventory.items() if x["rank"]<=q and x["fanout"]<=d]
            winner=min(feasible,key=lambda k:(inventory[k]["hops"],k.bit_count(),k))
            chosen[d,q]=winner
    masks=list(dict.fromkeys(chosen[d,q] for d,q in CASES))
    check(0 not in masks and chosen[14,18]==p.MASKS[-1])
    return inventory,chosen,masks


def controls(slots):
    inventory,chosen,masks=select(slots)
    return dict(slots=t.root(slots),roster_bytes=len(bytes(slots)),plans=t.root(inventory),
                table={str(d):[chosen[d,q] for q in RANKS] for d in LIMITS},limits=CASES,
                distinct=len(set(chosen.values())),physical=masks,
                metering={k:inventory[k] for k in [0,*masks]},move=MOVE)


def run(repo):
    versions=files()
    start=clock.now()
    _,_,slots=t.dataset(repo)
    prior=json.loads((t.prior.HERE/"results.json").read_bytes())
    check(prior["inputs"]["paths"]==t.root(slots))
    material=clock.timing(start)
    stamp=clock.now()
    summary=controls(slots)
    check(versions==files())
    return dict(files=versions,**summary),dict(restore=material,enumeration=clock.timing(stamp),
                                              total=clock.timing(start))


if __name__=="__main__":
    t.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
