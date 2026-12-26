"""One integer set head for two public domain laws, using only markers and projected rows."""
from collections import Counter,defaultdict
from dataclasses import dataclass,replace
from itertools import product
from pathlib import Path
import sys

from ..student_teacher_linebound import law as lines
from ..student_teacher_liftfresh import law as air
from prefix import Q,root

a,r,check,p=lines.a,lines.a.a,lines.check,lines.p
DOMAINS=("air","line")
MODES=("prefix","scope")
WIDTH=85
LIMIT=8*Q
NONE=(0,)*WIDTH
RAY={9:-1,15:-3,20:2,40:2,55:2,60:2}
HERE=Path(__file__).parent


def weights(terms):
    return tuple(terms.get(i,0) for i in range(WIDTH))


def proposed(mode):
    terms={14:1,41:1,56:1,60:1}
    if mode=="scope":
        terms[20]=1
    return weights(terms)


def minimal(mode):
    terms=list(proposed(mode))
    if mode=="scope":
        terms[20]=0
        terms[21]=1
    return tuple(terms)


def state(verb,hints,direction,rows,n,mode):
    visible=rows[:n]
    if mode=="scope" and direction>=0:
        check(sum(hints)==2 and direction in (0,1))
        # Preserve the hash order and roster. Only the excluded row loses its mention flag.
        visible=tuple(replace(row,mentioned=False) if j==1-direction else row
                      for j,row in enumerate(visible))
    return r.State(verb,hints,visible)


@dataclass(frozen=True)
class Case:
    domain:str
    mode:str
    state:object
    groups:tuple
    features:tuple
    counts:tuple
    mass:int

    def winners(self):
        high=max(self.counts)
        return tuple(i for i,hits in enumerate(self.counts) if hits==high)

    def gap(self,left,right):
        return tuple(v-u for v,u in zip(self.features[left],self.features[right],strict=True))

    def label(self):
        return f"{self.domain}/{self.mode}/{len(self.state.seen)}"


def examples(env,literal=False):
    telecom=lines.universe(env[3])
    result={}
    for domain,mode in product(DOMAINS,MODES):
        if literal and domain=="air":
            continue
        groups=defaultdict(Counter)
        def record(text,marks,direction,rows,truth,mass):
            for n in a.BUDGET:
                visible=state(text,marks,direction,rows,n,mode)
                groups[visible][truth]+=mass
        if domain=="air":
            for world in air.worlds():
                record(*world.projection(),world.target(),1)
        else:
            for (ob,target),mass in telecom.items():
                record("" if literal else ob.tags,ob.markers,ob.direction,ob.visible,target,mass)
        for s,labels in groups.items():
            choices=tuple(s.groups())
            x=tuple(r.features(s,k) for k in choices)
            freq=tuple(labels[z] for z in choices)
            result[domain,mode,s]=Case(domain,mode,s,choices,x,freq,sum(labels.values()))
    return tuple(result.values())


def evaluate(data,w,original=False):
    scores=Counter()
    decisions=[]
    for c in data:
        if original:
            guess,_,_=r.rank(c.state,w)
            j=c.groups.index(guess)
        else:
            j=max(range(len(c.groups)),key=lambda i:r.dot(c.features[i],w))
        scores[c.label()]+=c.counts[j]
        decisions.append(j)
    return dict(hits=dict(scores),digest=root(decisions))


def limits(data,literal=False):
    tally=Counter()
    mass=Counter()
    for c in data:
        tally[c.label()]+=max(c.counts)
        mass[c.label()]+=c.mass
    if not literal:
        for key,v in tally.items():
            domain,mode,b=key.split("/")
            n=int(b)
            if domain=="air":
                check(mass[key]==air.TOTAL and v==48*sum(air.upper(mode,n).values()))
            else:
                check(mass[key]==lines.TOTAL and v==lines.TOTAL*lines.ceilings(n,mode=="scope"))
    return dict(tally)


def force(c):
    """Two-slot comparisons with a uniquely determined winning feature vector."""
    if len(c.state.seen)!=2 or not max(c.counts):
        return None
    best=c.winners()
    if len({c.features[i] for i in best})>1:
        return None
    return best[0]


def witnesses(data,mode):
    """Opposed winner inequalities whose sum needs at least one nonzero coefficient."""
    candidates=[c for c in data if c.mode==mode and force(c) is not None]
    buckets={"plural":{14,15},"status":set(range(40,45)),
             "full_title":set(range(45,60)),"option":set(range(60,65))}
    if mode=="scope":
        buckets["mention"]=set(range(20,25))
    terms={}
    for left,right in product(candidates,repeat=2):
        i,j=force(left),force(right)
        if i==j or j in left.winners() or i in right.winners():
            continue
        x=left.gap(i,j)
        y=right.gap(j,i)
        coeff=tuple(v+w for v,w in zip(x,y,strict=True))
        nonzero={k for k,v in enumerate(coeff) if v}
        check(nonzero)
        for name,indices in buckets.items():
            if nonzero<=indices and name not in terms:
                terms[name]=dict(left=candidates.index(left),right=candidates.index(right),
                    left_group=i,right_group=j,features=[[k,coeff[k]] for k in sorted(nonzero)])
    check(set(terms)==set(buckets))
    check(len(set.union(*buckets.values()))==sum(map(len,buckets.values())))
    return dict(required=len(buckets),terms=terms,
                cases=[dict(domain=c.domain,text=c.state.text,marks=c.state.mentions,
                            visible=[list(vars(z).values()) for z in c.state.seen],counts=c.counts)
                       for c in candidates])


def check_ray(data):
    direction=weights(RAY)
    count=Counter()
    for c in data:
        if not max(c.counts):
            continue
        best=c.winners()
        v=[r.dot(x,direction) for x in c.features]
        check(len({v[i] for i in best})==1)
        for j,z in enumerate(v):
            if j not in best:
                slack=v[best[0]]-z
                check(slack>=1)
                count[slack]+=1
    return dict(count)


def run(repo):
    start=a.tick()
    env=lines.u.environment(repo)
    data=examples(env)
    literal=examples(env,True)
    cap=limits(data)
    report={}
    for mode in MODES:
        items=[z for z in data if z.mode==mode]
        w=minimal(mode)
        stats=evaluate(items,w,True)
        check(stats==evaluate(items,w))
        cert=witnesses(items,mode)
        check(sum(bool(v) for v in w)==cert["required"])
        check(stats["hits"]==limits(items))
        forced=[c for c in literal if c.mode==mode]
        initial=proposed(mode)
        first_try=evaluate(items,initial,True)
        wrong=[c for c in items if evaluate([c],initial)["hits"][c.label()]!=max(c.counts)]
        if mode=="scope":
            check(len(wrong)>0 and all(c.domain=="air" for c in wrong))
        else:
            check(not wrong)
        proposal=dict(hits=first_try["hits"],failures=[dict(case=c.label(),marks=c.state.mentions,
                seen=[list(vars(z).values()) for z in c.state.seen],labels=c.counts,
                scores=[r.dot(x,initial) for x in c.features]) for c in wrong])
        report[mode]=dict(**stats,initial=proposal,proof=cert,weights=[i for i,t in enumerate(w) if t],
            literal=evaluate(forced,w,True),literal_cap=limits(forced,True))
    return dict(cases=len(data),joint=cap,ray=check_ray(data),solutions=report),dict(total=a.elapsed(start))


if __name__=="__main__":
    p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
