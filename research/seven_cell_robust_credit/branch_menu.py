"""Decision menus on open data. Every account has its own 4,096-point budget."""
from collections import Counter,deque
from branching import Tree
from pending import liability
from sense_prepare import check
from year_clock import quant


def context(mask,step,scale,settled):
    check(mask&3==2,"fixed bits")
    votes = (mask>>2).bit_count()
    group = (0,1,1,2,2,3,3)[votes]
    move = quant(step,scale)
    motion = int(move>0)+int(move>=16)+int(move>=48)
    state = int(settled>=-256)+int(settled>0)
    return group,motion,state


class Guard:
    def __init__(self):
        self.paid = 0
        self.last = deque()
        self.blocks = self.low = 0

    def issue(self,parent,want):
        free = 4096+self.paid-sum(liability(a-b,1024) for a,b in self.last)
        check(free>=0 and len(self.last)<=1,"cash")
        choice = want if free>=liability(want-parent,1024) else parent
        self.blocks += int(want!=choice)
        self.last.append((choice,parent))
        return choice

    def mature(self,g):
        a,b = self.last.popleft()
        self.paid += (a-b)*g
        self.low = min(self.low,self.paid)
        check(self.low>=-4096,"bound")


class Policy:
    def __init__(self,api,indices,price):
        self.keys = indices
        self.t = Tree(api,len(indices),price)
        self.guards = {k:Guard() for k in ("plain","risk","wide","agree")}
        self.queue = deque()
        self.initial = None
        self.report = Counter()

    def path(self,f):
        return tuple(f[j] for j in self.keys)

    def seed(self,f,g):
        check(self.initial is None,"no reseeding")
        self.t.add(self.path(f),g)

    def propose(self,f,parent,span):
        if self.initial is None:
            self.initial = self.t.v[()]
        key = self.path(f)
        last = self.queue[0][0] if self.queue else None
        base = self.t.gap(key)
        x,y = self.t.endpoints(key,last,span)
        risk,prob,left,right = self.t.api.propose(x,y)
        naive = self.t.choose(key,last,1024)[0]
        stable = int(min(x,y)>0) if (min(x,y)>0 or max(x,y)<0) else parent
        wanted = dict(plain=int(base>0),risk=risk,wide=naive,agree=stable)
        actual = {k:self.guards[k].issue(parent,n) for k,n in wanted.items()}
        self.queue.append((key,wanted,actual,min(left,right),prob,parent))
        return actual,wanted,prob

    def settle(self,g):
        key,wanted,actual,bound,prob,parent = self.queue.popleft()
        before = self.t.v[()]
        self.t.add(key,g)
        value = self.t.v[()]-before
        check(value-wanted["risk"]*g<=bound,"dynamic certificate")
        self.report.update(n=1,parent=parent*g,certificate=bound,best=value,mixed=prob*g,
                           ceil_error=(wanted["risk"]-actual["risk"])*g)
        for k,a in actual.items():
            self.guards[k].mature(g)
            self.report[k] += a*g
            self.report[k+"_shadow"] += wanted[k]*g
            self.report[k+"_changed"] += a!=parent

    def finish(self):
        check(not self.queue and self.t.v[()]-self.initial==self.report["best"],"telescoping")
        check(self.report["best"]-self.report["risk"]<=self.report["certificate"]+self.report["ceil_error"],"debit")
        for k,h in self.guards.items():
            check(not h.last and self.report[k]-self.report["parent"]==h.paid,"paid")
            self.report[k+"_vetoes"] = h.blocks
        return self.report
