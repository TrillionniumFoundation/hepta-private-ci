"""Independent lower bounds by interval contraction, without elimination or numerical LP."""
from collections import Counter,defaultdict
from itertools import combinations
import json
from pathlib import Path
import sys

from ..student_teacher_liftfresh import public as p
from prefix import Q,root

l,a,check=p.l,p.a,p.check
r=a.a
HERE=Path(__file__).parent
BOUND=8*Q


def constraints():
    """Independently tabulate counts by visible state and regenerate strict tie rules."""
    matrix={}
    outcomes=defaultdict(Counter)
    for w in l.worlds():
        verb,hints,_,rows=w.projection()
        for n in a.BUDGET:
            state=r.State(verb,hints,rows[:n])
            outcomes[state][w.target()]+=1
    for state,labels in outcomes.items():
        offered=list(state.groups())
        chosen=max(offered,key=lambda subset:labels[subset])
        if labels[chosen]==0:
            continue
        target=r.features(state,chosen)
        for other in offered:
            rival=r.features(state,other)
            if labels[chosen]==labels[other]:
                check(target==rival)
                continue
            precedes=(len(other),other)<(len(chosen),chosen)
            delta=tuple(x-y for x,y in zip(target,rival,strict=True))
            matrix[delta]=max(matrix.get(delta,0),int(precedes))
    return sorted(matrix.items())


def exclude(rows,lo,hi,proof):
    """All rows use >=. Repeatedly intersect the box with necessary coordinate intervals."""
    proof["boxes"]+=1
    for _ in range(32):
        previous=lo[:],hi[:]
        for x,y in rows:
            upper=[k*u if k>0 else k*v for k,u,v in zip(x,hi,lo,strict=True)]
            total=sum(upper)
            if total<y:
                proof["empty"]+=1
                return
            for j,k in enumerate(x):
                gap=y-total+upper[j]
                if k>0:
                    lo[j]=max(lo[j],-((-gap)//k))
                elif k<0:
                    hi[j]=min(hi[j],gap//k)
        if any(b<a for a,b in zip(lo,hi,strict=True)):
            proof["disjoint"]+=1
            return
        if previous==(lo,hi):
            break
    if lo==hi:
        check(any(sum(k*v for k,v in zip(x,lo,strict=True))<y for x,y in rows))
        proof["empty"]+=1
        return
    j=max(range(len(lo)),key=lambda i:hi[i]-lo[i])
    mid=(lo[j]+hi[j])//2
    left,right=hi[:],lo[:]
    left[j],right[j]=mid,mid+1
    proof["branch"]+=1
    exclude(rows,lo[:],left,proof)
    exclude(rows,right,hi[:],proof)


def impossible(system,base,size,radius):
    residual=[(x,y-sum(k*w for k,w in zip(x,base,strict=True))) for x,y in system]
    residual.sort(key=lambda xy:-xy[1])
    active=[j for j in range(85) if any(x[j] for x,_ in system)]
    check(0<=size<=len(active))
    proof=Counter()
    # Any smaller support can be extended with zero deltas. Zero columns can be discarded.
    for indices in combinations(active,size):
        proof["supports"]+=1
        lo=[max(-BOUND-base[j],-radius) for j in indices]
        hi=[min(BOUND-base[j],radius) for j in indices]
        rows=[(tuple(x[j] for j in indices),y) for x,y in residual]
        exclude(rows,lo,hi,proof)
    check(proof["empty"]+proof["disjoint"]==proof["supports"]+proof["branch"])
    return dict(proof)


def verify(system,base,edit):
    check(root(base)==edit["before"])
    changed=list(base)
    patch=dict(edit["delta"])
    check(len(patch)==len(edit["delta"]) and all(patch.values()))
    for j,d in patch.items():
        check(type(j)==type(d)==int and 0<=j<85)
        changed[j]+=d
    check(root(changed)==edit["after"] and max(map(abs,changed))<=BOUND)
    check(all(sum(k*w for k,w in zip(x,changed,strict=True))>=y for x,y in system))
    size=len(patch)
    radius=max(map(abs,patch.values()))
    check((size,radius)==(edit["search"]["nonzero"],edit["search"]["radius"]))
    return dict(size=impossible(system,base,size-1,2*BOUND),
                radius=impossible(system,base,size,radius-1))


def run(repo):
    start=a.tick()
    heads,*_=p.build(repo)
    receipt=json.loads((HERE/"selection.json").read_bytes())
    system=constraints()
    check(root(system)==receipt["proof"]["digest"])
    setup=a.elapsed(start)
    timing={}
    result={}
    for name,edit in receipt["edits"].items():
        step=a.tick()
        result[name]=verify(system,heads[name],edit)
        timing[name]=a.elapsed(step)
    return result,dict(setup=setup,checks=timing,total=a.elapsed(start))


if __name__=="__main__":
    p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
