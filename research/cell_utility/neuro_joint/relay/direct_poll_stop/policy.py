"""Replay the same global prefix up to the first permanent retirement."""
from collections import defaultdict
from functools import lru_cache
from prefix import root
from ..direct_repeated.study import check
from ..direct_queue.replay import calendar,ZERO
from ..direct_poll_curve.sweep import replay,clocks,HOUR
from ..direct_tick_fold.codec import size


OPTIONS = dict(fixed=tuple(range(69)),arrived=tuple(range(69)),
               signed=(0,*(v for k in range(1,35) for v in (k,-k))))
BUDGETS = ("guard","loose")
ANCHOR = 2


@lru_cache(None)
def reserve(n):
    return 2+max(size(n,k) for k in range(n+1)) if n else 0


def fits(paid,rounds,counts):
    q = sum(reserve(n) for n in counts)
    tail = q+max(reserve(n+1)-reserve(n) for n in counts)
    return paid+q+tail<=220 and rounds+sum(n>0 for n in counts)<=96


def drain(counts,lost):
    return sum(2+size(n,0 if lost else n) for n in counts if n)


class Trace:
    def __init__(self,plan,lost):
        high,path,frames,charges = plan
        self.high,self.path = high,path
        n = len(path)
        check(0<n<=68,"session")
        received = defaultdict(list)
        for j,i,replies in frames:
            if j<n:
                received[j].append((i,replies))
        self.started = []
        self.halt = {}
        self.guard = None
        counts = [0]*3
        seen = margin = paid = rounds = changed = 0
        # Every row stores a price both with and without its outgoing subscription.
        for j,i in enumerate(path):
            if self.guard is None and not fits(paid,rounds,counts):
                self.guard = j
            for teacher,replies in received[j]:
                check(counts[teacher]>0 and (not lost or not replies),"pending")
                paid += 2+size(counts[teacher],len(replies))
                rounds += 1
                counts[teacher] -= len(replies)
                if teacher==ANCHOR:
                    seen += len(replies)
                    margin += sum(2*z-1 for s,z in replies)
            pre = drain(counts,lost)
            # The current proposal has not yet been committed at this point.
            self.halt.setdefault(("arrived",seen),j)
            self.halt.setdefault(("signed",margin),j)
            changed += int(i!=ANCHOR)
            if changed<5:
                counts[i] += 1
            self.started.append((paid,rounds,pre,drain(counts,lost),changed))
            if changed==5:
                check(all(v==ANCHOR for v in path[j+1:]),"cap")
                break
        self.end = len(self.started)
        check(paid+33+n==charges[1]-charges[4] and rounds==charges[0],"full-prefix cost")
        self.crossings = {}
        for mode in ("signed","arrived"):
            for k in OPTIONS[mode][1:]:
                self.crossings[mode,k] = min((j for (name,v),j in self.halt.items()
                      if name==mode and (v>=k if k>0 else v<=k)),default=self.end)

    def choose(self,budget,mode,k):
        check(budget in BUDGETS and k in OPTIONS[mode],"configuration")
        if k==0:
            return 0,0,0,0,"never"
        limit = self.end if budget=="loose" or self.guard is None else self.guard
        maximum = min(k,self.end) if mode=="fixed" else self.end
        trigger = self.end if mode=="fixed" else self.crossings[mode,k]
        if trigger<limit:
            paid,rounds,tail,_,_ = self.started[trigger]
            used = self.started[trigger-1][4] if trigger else 0
            answer = trigger,paid+tail,rounds,used,"reply"
        elif maximum<=limit:
            paid,rounds,tail,_,used = self.started[maximum-1]
            answer = maximum,paid+tail,rounds,used,"end" if maximum==self.end else "fixed"
        else:
            check(limit>0,"first dispatch must fit")
            paid,rounds,_,tail,used = self.started[limit-1]
            answer = limit,paid+tail,rounds,used,"guard"
        check(answer[3]<=5 and (budget=="loose" or answer[1]<=220 and answer[2]<=96),"budget")
        return answer

    def route(self,n):
        return self.path[:n]+(ANCHOR,)*(len(self.path)-n)


def one(tasks,times,prior,lag):
    if lag is None:
        # Only pre-decision events affect this projection. Tail labels are not consumed.
        bound = max(now for now,*_ in times)+1
        stub = {"reward_info":{"reward":0}}
        dummy = {k:[[stub]*4]*3 for _,k,_,_ in times}
        p = replay(dummy,times,prior,False,ANCHOR,"upper",bound,bound)
    else:
        p = replay(tasks,times,prior,False,ANCHOR,"upper",lag)
    return Trace(p,lag is None)


def partition(tasks,prior):
    times = clocks(calendar(tasks,ZERO))
    low = 0
    rows = []
    while low<=HOUR:
        trace = one(tasks,times,prior,low)
        rows.append(trace)
        low = trace.high+1
    return rows,one(tasks,times,prior,None)
