"""Bellman decisions using settled training episodes, with a fixed strict two-way comparison."""
from collections import Counter
from itertools import product
import os

from quarter_bare import mapped
from sense_prepare import check


LOCK = "a904f9a91ba1fa085c1f2f072e8ac5afe88497d3e424174644ff4b49fdb915d4"
BIAS = 1088
LIMIT = 1<<32
BAD = (1<<64)-1
LEVELS = tuple(tuple(product(range(2),repeat=i)) for i in range(3,7))


class Machine:
    def __init__(self,folder):
        self.fds = []
        try:
            table = mapped(folder,LOCK,"option",self.fds)
            self.propose = table["option_propose"]
            self.apply = table["option_apply"]
            self.backup = table["option_backup"]
            self.proposals = {}
            self.cases = {}
            for level in LEVELS:
                for key in level:
                    a,b,c,*extra = key
                    q = self.propose(a,b,c,len(extra),sum(extra))
                    check(q in (0,1),"binary proposal")
                    self.proposals[key] = q
            for key in product(range(2),repeat=3):
                value = self.apply(*key)
                check(value in (0,1),"binary decision")
                self.cases[key] = value
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


def estimate(machine,records):
    # Each full, independent historical trial can support both possible final
    # proposals only if its observable d and g are exogenous to our sampling.
    stats = {key:[0,0,0] for level in LEVELS for key in level}
    for labels,g,w in records:
        check(len(labels)==7 and all(v in (0,1) for v in labels),"training clock")
        check(type(w)==int and 0<=w<=LIMIT and type(g)==int and -1088<=g<=960,"observation range")
        if not w:
            continue
        parent = labels[0]*labels[1]
        d = labels[-1]
        benefit = [(BIAS+machine.cases[parent,u,d]*g)*w for u in (0,1)]
        for end in range(3,7):
            s = stats[labels[:end]]
            s[0] += w
            s[1] += benefit[0]
            s[2] += benefit[1]
            check(s[0]<=LIMIT,"prefix weight")
    return stats


def train(machine,stats,price,flex):
    check(type(price)==int and 0<=price<=2*BIAS,"price")
    values = {}
    policy = {}
    for k in range(3,-1,-1):
        for key in LEVELS[k]:
            parent = key[0]*key[1]
            w,zero,one = stats[key]
            if flex:
                q = parent if zero==one else int(one>zero)
            else:
                q = machine.proposals[key]
            stop = (zero,one)[q]
            if k==3:
                val,buy = stop,0
            else:
                l,r = key+(0,),key+(1,)
                check(w==stats[l][0]+stats[r][0],"mass conservation")
                code = machine.backup(stop,values[l],values[r],w,price)
                check(code!=BAD,"Bellman arguments")
                val,buy = divmod(code,2)
            values[key] = val
            policy[key] = q,buy
    return policy,tuple(values[key]-BIAS*stats[key][0] for key in LEVELS[0])


def decide(policy,history):
    check(3<=len(history)<=6 and all(x in (0,1) for x in history),"observed prefix")
    return policy[tuple(history)]


def settle(machine,policy,labels,g,price):
    # The callback deciding to purchase receives no later data.
    key = labels[:3]
    while True:
        proposal,more = decide(policy,key)
        if not more:
            break
        check(len(key)<6,"horizon")
        key += (labels[len(key)],)
    parent = labels[0]*labels[1]
    action = machine.apply(parent,proposal,labels[6])
    check(action in (0,1),"applied")
    k = len(key)-3
    return action*g-k*price,k,proposal,action


def audit(machine,policy,records,price):
    purchases = Counter()
    totals = Counter()
    for labels,g,w in records:
        if not w:
            continue
        v,k,q,a = settle(machine,policy,labels,g,price)
        totals["mass"] += w
        totals["price"] += w*price*k
        totals["reward"] += w*a*g
        totals["net"] += w*v
        totals["changes"] += w*(a!=labels[0]*labels[1])
        totals["right"] += w*(a==int(g>0))
        purchases[k] += w
    return dict(totals,paid=[purchases[j] for j in range(4)])
