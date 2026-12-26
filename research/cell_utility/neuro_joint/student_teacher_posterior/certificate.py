"""Finite posterior control with a derived bit fee threshold, in exact arithmetic."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from . import population as p

READ = -1
COST = F(1,50)
check = p.check


@dataclass(frozen=True)
class Stats:
    hits:int
    reads:int
    mass:int

    def bits(self,channel):
        upfront,per_read = p.CHANNELS[channel]
        return upfront*self.mass + per_read*self.reads

    def payoff(self,channel,fee):
        return self.hits-COST*self.reads-fee*self.bits(channel)

    def report(self,channel,fee=F(0)):
        return dict(correct=str(F(self.hits,self.mass)),reads=str(F(self.reads,self.mass)),
                    bits=str(F(self.bits(channel),self.mass)),net=str(self.payoff(channel,fee)/self.mass))


def plus(rows):
    h,r,n = zip(*((row.hits,row.reads,row.mass) for row in rows),strict=True)
    return Stats(sum(h),sum(r),sum(n))


def tree(worlds,channel,budget):
    mass = defaultdict(Counter)
    children = defaultdict(set)
    paths = {}
    for world,w in worlds.items():
        path = world.project(channel)[:budget+1]
        paths[world] = path
        for j in range(1,len(path)+1):
            children[path[:j-1]].add(path[:j])
            mass[path[:j]][world.truth] += w
    check(sum(mass[key].total() for key in children[()])==p.TOTAL)
    return paths,mass,children


def solve(data,channel,fee=F(0)):
    _,mass,children = data
    values,policy = {},{}
    for node in sorted(mass,key=len,reverse=True):
        j = len(node)-1
        labels = mass[node]
        # Among ties, choose fewer orders and then the smaller bit mask.
        answer = max(range(1<<j),key=lambda t:(labels[t],-t.bit_count(),-t))
        chosen = Stats(labels[answer],j*labels.total(),labels.total())
        if node in children:
            future = plus(values[k] for k in children[node])
            check(future.mass==chosen.mass)
            if future.payoff(channel,fee)>chosen.payoff(channel,fee):
                answer,chosen = READ,future
        values[node] = chosen
        policy[node] = answer
    expected = plus(values[key] for key in children[()])
    check(expected.mass==p.TOTAL)
    return expected,policy


def independent(rows,channel,budget,fee,actions):
    # Repartition raw latent worlds at each step. Compare stopping after the sunk cost
    # with the independently reconstructed posterior value less ONE new reading cost.
    query,item = p.CHANNELS[channel]
    count = 0
    def recurse(subset,history):
        nonlocal count
        j = len(history)-1
        labels = Counter()
        parts = defaultdict(list)
        for world,w in subset:
            labels[world.truth] += w
            if j<budget:
                token = world.project(channel)[j+1]
                parts[token].append((world,w))
        total = labels.total()
        now = max([0]+[w for mask,w in labels.items() if not mask>>j])
        value = F(now,total)
        action = actions[history]
        count += 1
        if parts:
            next_values = []
            for key,part in parts.items():
                posterior = recurse(part,(*history,key))
                next_values.append(sum(w for _,w in part)*posterior)
            continuation = sum(next_values)/total-COST-item*fee
            if continuation>value:
                check(action==READ)
                return continuation
        check(0<=action<1<<j and labels[action]==now)
        return value
    roots = defaultdict(list)
    for world,w in rows.items():
        roots[world.project(channel)[0]].append((world,w))
    reward = sum(sum(w for _,w in members)*recurse(members,(key,)) for key,members in roots.items())
    check(count==len(actions))
    return reward/p.TOTAL-query*fee


def replay(rows,data,channel,budget,fee,actions):
    groups = defaultdict(Counter)
    for world,w in rows.items():
        path = data[0][world]
        for j in range(budget+1):
            pick = actions[path[:j+1]]
            if pick!=READ:
                check(0<=pick<1<<j)
                groups[world.kind].update(hits=int(pick==world.truth)*w,reads=j*w,mass=w)
                break
        else:
            raise AssertionError("continued past cap")
    by_kind = {k:Stats(**counts) for k,counts in groups.items()}
    aggregate = plus(by_kind.values())
    check(aggregate.mass==p.TOTAL)
    check(by_kind["blind"].hits*2<=by_kind["blind"].mass)
    check(independent(rows,channel,budget,fee,actions)==aggregate.payoff(channel,fee)/p.TOTAL)
    return aggregate,{k:result.report(channel,fee) for k,result in by_kind.items()}


def threshold(rows,data,channel,budget,baseline):
    fee = F(0)
    path = []
    while True:
        optimum,actions = solve(data,channel,fee)
        residual = optimum.payoff(channel,fee)-baseline
        check(residual>=0)
        count = optimum.bits(channel)
        path.append(dict(fee=str(fee),**optimum.report(channel,fee)))
        if not residual:
            check(replay(rows,data,channel,budget,fee,actions)[0]==optimum)
            return dict(fixed=path[min(1,len(path)-1)]["fee"],reoptimized=str(fee),steps=path)
        check(count>0)
        fee += residual/count


def evaluate(rows,budget):
    outputs = {}
    for channel in p.CHANNELS:
        data = tree(rows,channel,budget)
        stats,actions = solve(data,channel)
        actual,kinds = replay(rows,data,channel,budget,F(0),actions)
        check(stats==actual)
        info = dict(**stats.report(channel),groups=kinds,nodes=len(actions),
                    digest=p.g.root(sorted(actions.items())))
        if channel=="base":
            baseline = stats.payoff(channel,F(0))
        else:
            info["price"] = threshold(rows,data,channel,budget,baseline)
        outputs[channel] = info
    base,query,item,both = [F(outputs[k]["net"]) for k in p.CHANNELS]
    check(base<=min(query,item) and max(query,item)<=both)
    return outputs
