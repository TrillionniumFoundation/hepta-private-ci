"""Exact finite-state optimum with fixed dispatches and unknown current readiness."""
from bisect import bisect_left,bisect_right
from datetime import timedelta
from functools import lru_cache
from prefix import root
from ..direct_repeated.study import check,IDS,bit
from ..direct_tick_fold.codec import size


CAP = 100000


class Flow:
    def __init__(self,tasks,dates,actions,prior,anchor,keyed,lag,allowance=5):
        self.actions = actions
        self.n = len(dates)
        self.prior,self.anchor,self.keyed = prior,anchor,keyed
        self.left,self.issued,self.returns,self.send = [],[],[[] for i in IDS],[]
        self.byseq = {}
        issued = [0]*3
        clock = [r[0] for r in dates]
        remaining = allowance
        for j,(k,t,i,*_) in enumerate(actions):
            check((k,t)==dates[j][1:3],"releases")
            self.issued.append(tuple(issued))
            self.left.append(remaining)
            remaining -= int(i!=anchor)
            check(remaining>=0,"cap")
            subscribe = remaining>0
            self.send.append(subscribe)
            if subscribe:
                issued[i] += 1
                if lag is not None:
                    due = bisect_left(clock,dates[j][4][i]+timedelta(seconds=lag),lo=j+1)
                    z = bit(tasks[k][i][t])
                    self.returns[i].append((due,j,z))
                    self.byseq[j] = (due,z)
        self.issued.append(tuple(issued))
        for values in self.returns:
            values.sort()
        self.arrived = [tuple(bisect_right(v,(j,self.n,2)) for v in self.returns)
                        for j in range(self.n+1)]

    def weight(self,j,s):
        return 1+int(self.keyed and self.actions[j][0]==self.actions[s][0])


def moves(flow):
    @lru_cache(None)
    def limits(j,i,h,poll):
        returned = flow.returns[i][:h]
        units = 1+sum(flow.weight(j,r) for _,r,z in returned)
        mass = flow.prior[i]+sum(flow.weight(j,r)*z for _,r,z in returned)
        if poll:
            return mass/units,mass/units
        total = 1+sum(flow.weight(j,s) for s in range(j) if flow.send[s] and flow.actions[s][2]==i)
        return mass/total,(mass+total-units)/total

    @lru_cache(None)
    def valid(j,h,mask):
        i = flow.actions[j][2]
        if not flow.left[j]:
            return i==flow.anchor
        u = limits(j,i,h[i],mask>>i&1)[0]
        return all(k==i or (u,-i)>(limits(j,k,h[k],mask>>k&1)[1],-k) for k in IDS)

    def next_moves(j,state):
        previous,known = state
        pending = [m-x for m,x in zip(flow.issued[j],known,strict=True)]
        i = flow.actions[j][2]
        for mask in range(8):
            if any(mask>>k&1 and not pending[k] for k in IDS):
                continue
            new = tuple(flow.arrived[j][k] if mask>>k&1 else known[k] for k in IDS)
            if not valid(j,new,mask):
                continue
            cost = 0
            indices = list(previous)
            for k in IDS:
                if mask>>k&1:
                    cost += 2+int(j-indices[k]>=70)+size(pending[k],new[k]-known[k])
                    indices[k] = j
            cost += 1+int(j-indices[i]>=70)
            indices[i] = j
            yield (tuple(indices),new),mask,cost
    return next_moves


def terminal(flow,state):
    count = 33
    for i in IDS:
        n = flow.issued[-1][i]-state[1][i]
        if n:
            count += 2+size(n,flow.arrived[-1][i]-state[1][i])
    return count


def sweep(flow,budget=CAP):
    choices = moves(flow)
    active = {((-1,)*3,(0,)*3):[(0,0,b""),(0,0,b"")]}
    sizes = [1]
    transitions = 0
    for j in range(flow.n):
        following = {}
        for state,records in active.items():
            for target,mask,cost in choices(j,state):
                transitions += 1
                token = bytes([mask])
                slot = following.setdefault(target,[None,None])
                for idx,(a,b,path) in enumerate(records):
                    candidate = ((a+mask.bit_count(),b+cost,path+token) if idx==0
                                 else (a+cost,b+mask.bit_count(),path+token))
                    if slot[idx] is None or candidate<slot[idx]:
                        slot[idx] = candidate
                if len(following)>budget:
                    return None,dict(open_after=j,peak=len(following),transitions=transitions)
        check(bool(following),"dispatch feasibility")
        active = following
        sizes.append(len(active))
    few = min((records[0][0],records[0][1]+terminal(flow,state),records[0][2])
              for state,records in active.items())
    cheap = min((records[1][0]+terminal(flow,state),records[1][1],records[1][2])
                for state,records in active.items())
    return dict(few=few,cheap=(cheap[1],cheap[0],cheap[2])),dict(
        open_after=None,peak=max(sizes),sizes=root(sizes),transitions=transitions)
