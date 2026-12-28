"""Pathwise budgets. Legality and online decisions precede every call to reveal()."""
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from struct import pack
import sys

from massive_panel import body,digest,require
from risk_input import ORDER,PANELS,POLICY,REJECT,ROOM,inputs,sequence

INPUT=dict(zip(PANELS,(
    "44404f9a6fe77dfd93884959b6d7531b71a2fbfb2d50fcd925976d55db77d575",
    "e75337c1516f04c0367953563b8642c7b0cf7896787be85abde00cdf0fac0d2b",
    "e57dc7a431a9c2e8f0cfe7cc240f5cebc9561c3c2c195c26c70b2c72be248587"),strict=True))
CONFIG=tuple((n,g) for n in ROOM for g in range(3))
COLUMNS=("ceiling",*(f"{n if n is not None else 'free'}_{POLICY[g]}" for n,g in CONFIG))


def charge(a,y):
    if a==REJECT:
        return None
    if y<0:
        return 3 if y==-1 else 2
    return int(a!=y)


def credit(ref,spent):
    left,right=ref
    return (left[1]-spent[1],right[1]-spent[1],
            left[2]-spent[2],left[3]-spent[3])


def legal(row,coins,room):
    if room is None:
        return row.pool
    if not row.old:
        return row.pool if min(coins)+room>=1 else ()
    a,b=coins[:2]
    return tuple(x for x in row.pool
                 if (x==row.a or a+room>=1) and (x==row.b or b+room>=1))


def report(base):
    return [max(a,b) if i==0 else min(a,b) for i,(a,b) in enumerate(zip(*base,strict=True))]


def passed(t,r):
    return t[0]>r[0] and all(a<=b for a,b in zip(t[1:4],r[1:],strict=True))


class Controller:
    def __init__(self):
        self.base=[[0]*4 for _ in range(2)]
        self.totals=[[0]*5 for _ in COLUMNS]
        self.pending=None
        self.log=sha256()

    def offer(self,r):
        require(self.pending is None,"unresolved prediction")
        admissible=[legal(r,credit(self.base,self.totals[0]),0)]
        actions=[]
        for (room,gate),spent in zip(CONFIG,self.totals[1:],strict=True):
            choices=legal(r,credit(self.base,spent),room)
            admissible.append(choices)
            actions.append(next((x for x in r.requests(gate) if x in choices),REJECT))
        masks=[sum(1<<x for x in candidates) for candidates in admissible]
        self.log.update(pack("<I10H9b",r.index,*masks,*actions))
        self.pending=r,admissible[0],actions

    def reveal(self,y):
        require(self.pending is not None,"no live offer")
        r,allowed,actions=self.pending
        self.pending=None
        # Only the offline bound may pick the answer after reveal.
        possible=y if y in allowed else REJECT
        self.log.update(pack("<bb",y,possible))
        if r.old:
            self.base[0][charge(r.a,y)]+=1
            self.base[1][charge(r.b,y)]+=1
        for x,row in zip((possible,*actions),self.totals,strict=True):
            if x!=REJECT:
                row[charge(x,y)]+=1
            row[4]=max(row[4],-min(credit(self.base,row)))

    def finish(self,reference,unrestricted):
        require(self.pending is None and report(self.base)==reference,"base")
        opt=self.totals[0]
        require(opt[0]<=unrestricted and opt[1:]==[0]*4,"ceiling")
        for (room,gate),t in zip(CONFIG,self.totals[1:],strict=True):
            require(t[0]<=(opt[0] if room==0 else unrestricted),"payoff")
            if room is not None:
                require(t[4]<=room,"budget")
        return self.totals,self.log.hexdigest()


def expectation(rows,truth):
    # Uniform random total order. Remove the current item from every witness set.
    sets=[set() for _ in range(4)]
    for j,(r,y) in enumerate(zip(rows,truth,strict=True)):
        if r.old:
            if y>=0:
                if y!=r.a:
                    sets[0].add(j)
                if y!=r.b:
                    sets[1].add(j)
            else:
                sets[2 if y==-2 else 3].add(j)
    sizes=tuple(map(len,sets))
    total=Fraction(0)
    for j,(r,y) in enumerate(zip(rows,truth,strict=True)):
        if y not in r.pool:
            continue
        required=[k for k,x in enumerate((r.a,r.b)) if x!=y] if r.old else range(4)
        p=Fraction(1)
        for size in range(1,len(required)+1):
            for subset in combinations(required,size):
                candidates=set().union(*(sets[k] for k in subset))
                candidates.discard(j)
                p+=Fraction((-1)**size,len(candidates)+1)
        require(0<=p<=1,"probability")
        total+=p
    return dict(counts=sizes,expected=[total.numerator,total.denominator])


def group(panel,rows,y,history):
    ref=history["reference"]
    best=sum(target in row.pool for target,row in zip(y,rows,strict=True))
    outcomes=[]
    traces=[]
    for seed in ORDER:
        c=Controller()
        for i in sequence(panel,rows,seed):
            c.offer(rows[i])
            c.reveal(y[i])
        counts,trace=c.finish(ref,best)
        outcomes.append(counts)
        traces.append(trace)
    for j,frozen in enumerate(("common_vote","separate_vote"),1):
        require(outcomes[0][j][:4]==history["results"][frozen]["total"],"frozen policy")
    return dict(n=len(rows),reference=ref,unrestricted=best,permutation=expectation(rows,y),
                stats=outcomes,traces=traces)


def summary(services):
    table={}
    for col,name in enumerate(COLUMNS):
        values=[]
        for j in range(len(ORDER)):
            counts=[d["stats"][j][col] for d in services]
            good=sum(passed(t,d["reference"]) for t,d in zip(counts,services,strict=True))
            values.append([sum(t[k] for t in counts) for k in range(4)]+[max(t[4] for t in counts),good])
        table[name]=values
    return dict(full_wins=sum(d["unrestricted"]>d["reference"][0] for d in services),
                full=sum(d["unrestricted"] for d in services),
                minimum_total=sum(d["reference"][0]+1 for d in services),by_order=table)


def run(*args):
    out={}
    for panel,groups,labels,paper in inputs(*args):
        require(digest(groups)==INPUT[panel],"offered actions")
        results=[group(panel,*x) for x in zip(groups,labels,paper["services"],strict=True)]
        out[panel]=dict(groups=results,summary=summary(results))
    return dict(input=INPUT,orders=ORDER,policies=COLUMNS,panels=out)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
