"""Project all telecom roles and plan assignments, marginalizing irrelevant numeric aliases."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import permutations,product
from math import comb
from pathlib import Path
import sys

from ..student_teacher_lines import act as act
from prefix import root

u,t,a,check,p=act.u,act.t,act.a,act.check,act.p
TOTAL=24*60*8*12
MODES=("canonical","literal","canonical_scope","literal_scope","class")
HERE=Path(__file__).parent


@dataclass(frozen=True)
class Observation:
    tags:str
    markers:tuple
    direction:int
    syntactic_class:str
    visible:tuple

    def prefix(self,mode,n):
        check(mode in MODES)
        return Observation("" if mode.startswith("literal") else self.tags,self.markers,
            self.direction if mode.endswith("_scope") or mode=="class" else -1,
            self.syntactic_class if mode=="class" else "",self.visible[:n])


def alternatives(kind):
    if kind in ("pair","correction"):
        return ["".join(row) for row in permutations("ABCD",2)]
    if kind in ("status","joint"):
        return list("AC")
    if kind=="plan":
        return ["A"]
    return list("ABCD")


def trial(order,assignment,kind,role):
    mentioned=role if kind in ("pair","id","correction") else ""
    roster=sorted(order,key=lambda z:z not in mentioned)
    markers=tuple(z in mentioned for z in roster)
    group="AB" if role[0] in "AB" else "CD"
    target={"pair":role,"status":group,"plan":"AC"}.get(kind,role[0])
    status=("cancel" if group=="AB" else "return") if kind in ("status","joint","hidden") else ""
    tag="also" if kind in ("pair","status","plan") else ""
    tags=" ".join(k for k in (status,tag) if k)
    direction=roster.index(role[0]) if kind=="correction" else -1
    positions=tuple(i for i,z in enumerate(roster) if z in target)
    def project(z):
        title=assignment[z] if kind in ("plan","joint") else 0
        return u.g.host.Visible(z in mentioned,z in "AB",z in "CD",title,int(title==2),
                               int(kind=="alias" and z==role))
    rows=tuple(project(z) for z in roster)
    return Observation(tags,markers,direction,kind,rows),positions


def universe(catalog):
    # For a mentioned plan, only the two overlap counts affect the device.
    shape=Counter((len(primary&second),len(primary&third))
                  for primary,second,third in permutations(catalog.values(),3))
    check(sum(shape.values())==60 and all(max(pair)<=1 for pair in shape))
    rows=Counter()
    for (left,right),reps in shape.items():
        assignment=dict(A=2,B=left,C=2,D=right)
        for order,kind in product(permutations("ABCD"),u.KINDS):
            options=alternatives(kind)
            check(12%len(options)==0)
            for role in options:
                rows[trial(order,assignment,kind,role)]+=reps*(12//len(options))
    check(sum(rows.values())==TOTAL)
    for k in u.KINDS:
        check(sum(n for (obs,_),n in rows.items() if obs.syntactic_class==k)==TOTAL//8)
    return rows


def match_dry(env,rows):
    available={ob for ob,_ in rows}
    count=Counter()
    for j in range(16):
        q,meta=u.generate(u.DRY,j,env)
        handles,marks,seen,tags=act.projected(q,q.canonical)
        polarity=u.correction(q.canonical,handles)
        ob=Observation(tags,marks,-1 if polarity is None else polarity,meta.kind,seen)
        check(ob in available)
        keys,flags,other,word=act.projected(q,q.literal)
        check((keys,flags,other,word)==(handles,marks,seen,""))
        if meta.kind=="hidden":
            check(sum(1 for x,z in rows if x==ob)==2)
        count[meta.kind]+=1
    return dict(count)


def prefixes(universe,mode):
    parts=[]
    for n in range(4):
        groups=defaultdict(Counter)
        for (ob,target),reps in universe.items():
            groups[ob.prefix(mode,n)][target]+=reps
        parts.append(groups)
        check(sum(sum(v.values()) for v in groups.values())==TOTAL)
    return parts


def choose(labels,n):
    allowed=[z for z in labels if max(z)<n]
    return min(allowed,key=lambda z:(-labels[z],len(z),z)) if allowed else ()


def ceilings(b,scope):
    single=Q(b,4)
    double=Q(comb(b,2),6)
    blind=(1-Q(comb(2,b),comb(4,b)))/2
    correction=Q(min(2,b) if scope else 1,2)
    return (1+int(b>=2)+2*single+2*double+blind+correction)/8


def optimize(parts,mode,budget,fee):
    # A result contains hit mass, additional detail mass, and the action at this prefix.
    levels=[{} for _ in range(budget+1)]
    for n in range(budget,-1,-1):
        forward=defaultdict(Counter)
        if n<budget:
            for child,(hits,cost,_) in levels[n+1].items():
                prior=child.prefix(mode,n)
                mass=sum(parts[n+1][child].values())
                forward[prior].update(hits=hits,reads=cost+mass)
        for state,labels in parts[n].items():
            choice=choose(labels,n)
            now=labels[choice]
            best=now,0,choice
            if n<budget:
                later=forward[state]
                check(later["reads"]>=sum(labels.values()))
                if (50*later["hits"]-fee*later["reads"],later["hits"])>(50*now,now):
                    best=later["hits"],later["reads"],None
            levels[n][state]=best
    hits=sum(v[0] for v in levels[0].values())
    reads=sum(v[1] for v in levels[0].values())
    ceiling=ceilings(budget,mode.endswith("_scope") or mode=="class")
    check(Q(hits,TOTAL)<=ceiling)
    if fee==0 and mode=="class":
        check(Q(hits,TOTAL)==ceiling)
    return levels,dict(hits=hits,details=reads,profiles=TOTAL,ceiling=str(ceiling),
                rate=str(Q(hits,TOTAL)),net=str(Q(50*hits-fee*(reads+TOTAL),50*TOTAL)))


def replay(universe,mode,levels,stats):
    tally=Counter()
    states=Counter()
    for (obs,target),weight in universe.items():
        for n,level in enumerate(levels):
            decision=level[obs.prefix(mode,n)][2]
            if decision is not None:
                correct=int(decision==target)*weight
                tally.update(hits=correct,details=n*weight,stopped=weight)
                states[obs.syntactic_class]+=correct
                break
    check(tally["stopped"]==TOTAL)
    check(all(tally[k]==stats[k] for k in ("hits","details")))
    return dict(states)


def solve(rows):
    results={}
    for mode in MODES:
        parts=prefixes(rows,mode)
        for n in a.BUDGET:
            for fee in (0,1):
                tables,stats=optimize(parts,mode,n,fee)
                by_class=replay(rows,mode,tables,stats)
                digest=root(sorted((repr(k),v[2]) for table in tables for k,v in table.items()))
                results[f"{mode}/{n}/{fee}"]=dict(**stats,by_class=by_class,
                    nodes=[len(v) for v in tables],policy=digest)
    return results


def run(repo):
    now=a.tick()
    env=u.environment(repo)
    rows=universe(env[3])
    checked=match_dry(env,rows)
    build=a.elapsed(now)
    start=a.tick()
    result=solve(rows)
    return dict(compressed=len(rows),mass=TOTAL,dry=checked,limits=result),dict(
        prepare=build,solve=a.elapsed(start),total=a.elapsed(now))


if __name__=="__main__":
    p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
