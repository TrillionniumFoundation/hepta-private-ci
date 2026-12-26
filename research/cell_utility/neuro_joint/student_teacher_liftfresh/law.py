"""Eight equal user intents over all 24 preload orders and one fair bit."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import permutations, product
from math import comb

from ..student_teacher_lift import act as a
from prefix import root

g,check=a.g,a.check
KINDS=("id","pair","unique","dated","route","hidden","correction","either")
PUBLIC=("id","pair","correction","either")
AMBIGUOUS=("hidden","either")
MODES=("prefix","scope")
TOTAL=384
OLD=47


@dataclass(frozen=True)
class World:
    kind:str
    order:str
    bit:int

    def projection(self):
        """The original feature bridge. Scope is optional and omitted by default."""
        check(self.kind in KINDS and sorted(self.order)==list("ABCD") and self.bit in (0,1))
        marked="A" if self.kind=="id" else "AB" if self.kind in PUBLIC else ""
        roster=sorted(self.order,key=lambda z:z not in marked)
        hints=tuple(z in marked for z in roster)
        verb="cancel also" if self.kind in ("pair","route") else "cancel"
        route="C" if self.kind=="unique" else "" if self.kind in PUBLIC else "AB"
        rows=tuple(g.host.Visible(z in marked,False,False,2*int(z in route),int(z in route),
                                  int(self.kind=="dated" and z=="A")) for z in roster)
        scope=roster.index("AB"[self.bit]) if self.kind=="correction" else -1
        return verb,hints,scope,rows

    def target(self):
        if self.kind in ("pair","route"):
            wanted="AB"
        elif self.kind in (*AMBIGUOUS,"correction"):
            wanted="AB"[self.bit]
        else:
            wanted="C" if self.kind=="unique" else "A"
        marked="A" if self.kind=="id" else "AB" if self.kind in PUBLIC else ""
        roster=sorted(self.order,key=lambda z:z not in marked)
        return tuple(j for j,z in enumerate(roster) if z in wanted)


def worlds():
    return [World(kind,"".join(order),bit) for kind,order,bit in
            product(KINDS,permutations("ABCD"),(0,1))]


def key(mode,verb,mentions,scope,observations):
    check(mode in MODES)
    return (verb,mentions,scope if mode=="scope" else -1,tuple(observations))


def observe(world,mode,count):
    verb,hints,scope,rows=world.projection()
    return key(mode,verb,hints,scope,rows[:count])


def play(mode,table,verb,hints,scope,take):
    seen=[]
    while True:
        action=table[key(mode,verb,hints,scope,seen)]
        if action is not None:
            check(all(j<len(seen) for j in action))
            return action
        seen.append(take(len(seen)))


@dataclass(frozen=True)
class Value:
    hits:int
    reads:int

    def rank(self,cost):
        return (50*self.hits-cost*self.reads,self.hits,-self.reads)


def combine(items):
    values=list(items)
    return Value(sum(v.hits for v in values),sum(v.reads for v in values))


def split(items,mode,depth):
    groups=defaultdict(list)
    for world in items:
        groups[observe(world,mode,depth)].append(world)
    return groups


def optimal(mode,budget,cost):
    """Bellman recursion, integer units of 1/50. One roster is charged at the root."""
    check(cost in (0,1) and budget in a.BUDGET)
    table={}
    def visit(items,depth):
        values=[]
        for prefix,group in split(items,mode,depth).items():
            check(prefix not in table)
            counts=Counter(w.target() for w in group if max(w.target())<depth)
            chosen=() if not counts else min(counts,key=lambda x:(-counts[x],len(x),x))
            best=Value(counts[chosen],0)
            if depth<budget:
                future=visit(group,depth+1)
                forward=Value(future.hits,future.reads+len(group))
                if forward.rank(cost)>best.rank(cost):
                    chosen,best=None,forward
            table[prefix]=chosen
            values.append(best)
        return combine(values)
    initial=worlds()
    result=visit(initial,0)
    check(len(initial)==TOTAL)
    return table,Value(result.hits,result.reads+TOTAL)


def upper(mode,budget):
    """Combinatorial hit ceilings under uniform shuffling. Costs excluded."""
    check(mode in MODES and budget in a.BUDGET)
    n=budget
    single=Q(n,4)
    both=Q(comb(n,2),6)
    # Failure at hidden requires neither of the two possible bookings in the prefix.
    blind=(1-Q(comb(2,n),comb(4,n)))/2
    correction=Q(min(n,2) if mode=="scope" else 1,2)
    return dict(id=Q(1),pair=Q(int(n>=2)),unique=single,dated=single,route=both,
                hidden=blind,correction=correction,either=Q(1,2))


def run_world(world,mode,table,budget):
    verb,hints,scope,rows=world.projection()
    used=[]
    def take(j):
        check(j==len(used)<budget)
        used.append(j)
        return rows[j]
    selected=play(mode,table,verb,hints,scope,take)
    return a.Outcome(selected,tuple(used),1,budget)


def certify():
    artifacts={}
    policies={}
    for mode,n in product(MODES,a.BUDGET):
        bounds=upper(mode,n)
        for fee in (0,1):
            table,opt=optimal(mode,n,fee)
            observed=Counter()
            reads=0
            for w in worlds():
                out=run_world(w,mode,table,n)
                observed[w.kind]+=int(out.selected==w.target())
                reads+=1+len(out.used)
            check(opt==Value(sum(observed.values()),reads))
            check(all(Q(observed[k],48)<=v for k,v in bounds.items()))
            if not fee:
                check(all(Q(observed[k],48)==v for k,v in bounds.items()))
            else:
                policies[mode,n]=table
            digest=root(sorted((repr(k),v) for k,v in table.items()))
            artifacts[f"{mode}/{n}/{fee}"]=dict(hits=opt.hits,reads=opt.reads,maxima={k:str(v)
                for k,v in bounds.items()},net=str(Q(50*opt.hits-fee*opt.reads,50*TOTAL)),
                hits_by_class=dict(observed),nodes=len(table),digest=digest)
    return policies,artifacts
