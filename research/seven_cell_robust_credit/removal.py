"""One-deletion decision stability and a worst-case reserve for two optional purchases."""
import os
from quarter_bare import mapped
from sense_prepare import check
from tandem import B,BAD,Table,index,path,use

LOCK = "c0220159c3d4a296e327d210a3ceba1a95a74fbf3f82687038c7b49790ee00db"
CREDIT = 4096
LO,HI = -1088,960
N = HI-LO+1
EMPTY = -(1<<58)


class Gates:
    def __init__(self,folder):
        self.fds = []
        try:
            ops = mapped(folder,LOCK,"removal",self.fds)
            self.first = ops["removal_first"]
            self.next = ops["removal_next"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


class Maximum:
    """Prefix maximum with monotone point updates, indices 1..2049."""
    def __init__(self):
        self.nodes = {}

    def put(self,j,x):
        check(1<=j<=N,"tree index")
        while j<=N:
            if self.nodes.get(j,EMPTY)>=x:
                break
            self.nodes[j] = x
            j += j & -j

    def get(self,j):
        best = EMPTY
        j = min(j,N)
        while j>0:
            best = max(best,self.nodes.get(j,EMPTY))
            j -= j & -j
        return best


class Sensitivity:
    def __init__(self):
        self.left = Maximum()
        self.right = Maximum()
        self.tied = 0
        self.now = self.both = EMPTY
        self.down = self.up = 0

    def update(self,c,d,e):
        if d>0:
            self.now = max(self.now,c)
            self.both = max(self.both,c+e)
            self.up = max(self.up,e)
        elif d==0:
            self.tied = max(self.tied,c+e)
        else:
            self.down = max(self.down,-e)
            self.left.put(e-LO+1,c+e)
            self.right.put(HI-e+1,c)

    def threshold(self,row):
        _,n,_,p = row
        a = self.left.get(n-LO)
        b = self.right.get(HI-n+1)
        positive = min(0,p)+max(self.now,self.both-p)
        negative = max(0,n)+max(a-n,b)
        v = max(self.tied,positive,negative)
        check(0<=v<=1920,"one deletion")
        return v


MODES = ("joint","delete","reserve","both")
SAFE = ("reserve","both")
ROBUST = ("delete","both")


class Balance:
    def __init__(self,core,gates):
        self.table = Table(core)
        self.sensitivity = [Sensitivity() for _ in range(8)]
        self.gates = gates
        self.cash = dict.fromkeys(MODES,CREDIT)

    def start(self,a):
        core = self.table.core
        margins,thresholds = [],[]
        for i in (index(a,1,0),index(a,1,1)):
            row = self.table.sums[i]
            value = core.margin(*(x+B for x in row))
            check(value!=BAD,"value input")
            margins.append(value)
            thresholds.append(self.sensitivity[i].threshold(row))
        first = {}
        for key in MODES:
            bound = max(thresholds) if key in ROBUST else 0
            funds = self.cash[key] if key in SAFE else CREDIT
            first[key] = self.gates.first(*margins,bound,funds)
            check(first[key] in (0,1),"first input")
        return first

    def advance(self,first,a,b,c):
        i = index(a,int(b>0),int(c>0))
        _,n,_,p = self.table.sums[i]
        tail = self.sensitivity[i]
        plans = {}
        for key in MODES:
            u = first[key]*int(b>0)
            cash = self.cash[key]+u*c
            can = cash if key in SAFE else CREDIT
            lo,hi = (tail.down,tail.up) if key in ROBUST else (0,0)
            q = self.gates.next(u,n+B,p+B,lo,hi,can)
            check(q in (0,1),"second input")
            plans[key] = u,q,cash
        return plans

    def finish(self,plans,g):
        a,b,c,m,d,e = path(g)
        outcomes = {}
        for key,(u,q,cash) in plans.items():
            v = use(u,q,d)
            self.cash[key] = cash+v*e
            if key in SAFE:
                check(min(cash,self.cash[key])>=0,"solvency")
            outcomes[key] = u,v,u*m+v*e
        self.sensitivity[index(a,b,c)].update(m,d,e)
        self.table.observe(g)
        return outcomes
