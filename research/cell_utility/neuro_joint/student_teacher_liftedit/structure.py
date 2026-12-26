"""A policy recovers all maximal hit counts iff these integer halfspaces hold."""
from collections import Counter
from dataclasses import dataclass

from ..student_teacher_liftfresh import law as l
from prefix import Q,root

a,r,check=l.a,l.a.a,l.check
WIDTH=85
BOUND=8*Q
NAMES=("anchor_4","air_4","retail","pooled_4","air_0")


@dataclass(frozen=True)
class Example:
    state:object
    groups:tuple
    vectors:tuple
    freq:tuple
    count:int

    def allowed(self):
        best=max(self.freq)
        return tuple(i for i,x in enumerate(self.freq) if x==best)


def build():
    examples=[]
    diagnostics={}
    rows={}
    for n in a.BUDGET:
        count=Counter()
        parts=l.split(l.worlds(),"prefix",n)
        for (verb,hints,direction,observed),worlds in parts.items():
            check(direction==-1)
            state=r.State(verb,hints,observed)
            groups=tuple(state.groups())
            vectors=tuple(r.features(state,z) for z in groups)
            check(all(len(x)==WIDTH and max(map(abs,x))<=4 for x in vectors))
            labels=Counter(w.target() for w in worlds)
            freq=tuple(labels[group] for group in groups)
            item=Example(state,groups,vectors,freq,len(worlds))
            examples.append(item)
            count["states"]+=1
            count["available_hits"]+=max(freq)
            if not max(freq):
                count["no_win"]+=1
                continue
            maxima=item.allowed()
            check(len({vectors[i] for i in maxima})==1)
            count["tied"]+=int(len(maxima)>1)
            first=maxima[0]
            for j in range(len(vectors)):
                if j in maxima:
                    continue
                left=tuple(b-c for b,c in zip(vectors[first],vectors[j],strict=True))
                check(any(left))
                # rank uses stable sorting on decreasing integer scores.
                threshold=int(j<first)
                rows[left]=max(rows.get(left,0),threshold)
                count["raw"]+=1
        check(count["available_hits"]==48*sum(l.upper("prefix",n).values()))
        diagnostics[n]=dict(count)
    system=tuple(sorted(rows.items()))
    check(all(0<max(map(abs,x))<=4 for x,y in system))
    return examples,system,dict(counts=diagnostics,unique=len(system),digest=root(system))


def measure(examples,weights):
    check(len(weights)==WIDTH and max(map(abs,weights))<=BOUND)
    hits=Counter()
    reached=Counter()
    outcomes=[]
    for item in examples:
        selected,_,_=r.rank(item.state,weights)
        idx=item.groups.index(selected)
        n=len(item.state.seen)
        hits[n]+=item.freq[idx]
        reached[n]+=item.count
        outcomes.append(idx)
    check(all(reached[n]==l.TOTAL for n in a.BUDGET))
    return dict(hits=dict(hits),predictions=root(outcomes))


def residual(system,base):
    check(len(base)==WIDTH and all(type(z)==int and abs(z)<=BOUND for z in base))
    return tuple((x,y-r.dot(x,base)) for x,y in system)


def validate(system,weights):
    return all(r.dot(x,weights)>=y for x,y in system)


def changed(base,patch):
    return tuple(v+patch.get(i,0) for i,v in enumerate(base))
