"""Only the chosen teacher's terminal bit reaches a deployed updater."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import permutations,product
from prefix import read,root,split,task_root


TEACHERS = ("gpt","claude","o4")
IDS = (0,1,2)
ORDERS = tuple(permutations(IDS))
FEE = F(1,10)


def check(condition,label):
    if not condition:
        raise ValueError(label)


def data(archive,domain,training):
    keys = None
    grouped = {}
    for teacher in TEACHERS:
        tasks,episodes = read(archive,domain,teacher)
        train,held = split(tasks)
        check(not set(train).intersection(held),"separation")
        selected = train if training else held
        if keys is None:
            keys = selected
            grouped = {k:[] for k in keys}
        check(selected==keys,"same domain keys")
        rows = defaultdict(dict)
        for ep in episodes:
            t = task_root(domain,ep["task_id"])
            if t in grouped:
                rows[t][ep["trial"]] = ep
        for k in keys:
            check(set(rows[k])==set(range(4)),"rounds")
            grouped[k].append(tuple(rows[k][i] for i in range(4)))
    return grouped


def bit(ep):
    return int(ep["reward_info"]["reward"]==1)


def ranking(rate):
    return tuple(sorted(IDS,key=lambda i:(-rate[i],i)))


def prior(training):
    count = 4*len(training)
    positive = [sum(bit(rows[i][t]) for rows in training.values() for t in range(4)) for i in IDS]
    rate = tuple(F(a,count) for a in positive)
    check(sum(rate)>0,"nonzero reference")
    return dict(rows=count,successes=positive,order=ranking(rate),rate=rate,keys=root(sorted(training)))


def choose(rate,order,feedback):
    check(sorted(order)==list(IDS) and len(feedback)==3,"one response per teacher")
    posterior = list(rate)
    for i,z in zip(order,feedback,strict=True):
        posterior[i] = (posterior[i]+z)/2
    return ranking(posterior)[0]


class Learner:
    def __init__(self,rate):
        self.mass = list(rate)
        self.count = [1]*3

    def action(self):
        return ranking(tuple(x/n for x,n in zip(self.mass,self.count,strict=True)))[0]

    def observe(self,i,z):
        check(z in (0,1),"terminal bit")
        self.mass[i] += z
        self.count[i] += 1


def chosen(rate,order,reader):
    return (*order,choose(rate,order,[reader(t,i) for t,i in enumerate(order)]))


def greedy(rate,reader):
    local = Learner(rate)
    order = []
    for t in range(3):
        i = local.action()
        order.append(i)
        local.observe(i,reader(t,i))
    return (*order,local.action())


def single(path):
    return ((tuple(path),F(1)),)


def alternatives(rate,reader):
    order = ranking(rate)
    lead = order[0]
    runs = dict(leader=single((lead,)*4),primary=single(chosen(rate,order,reader)),
                ignore=single((*order,lead)),greedy=single(greedy(rate,reader)))
    runs["mixture"] = tuple(((i,)*4,rate[i]/sum(rate)) for i in IDS)
    pseudo = defaultdict(F)
    for z in product((0,1),repeat=3):
        pseudo[(*order,choose(rate,order,z))] += F(1,8)
    runs["placebo"] = tuple(sorted(pseudo.items()))
    for i,name in enumerate(TEACHERS):
        runs[name] = single((i,)*4)
    for i,perm in enumerate(ORDERS):
        runs["order"+str(i)] = single(chosen(rate,perm,reader))
    return runs


def decisions(tasks,rate):
    def feedback(k,t,i):
        check(0<=t<3,"terminal round sealed")
        return bit(tasks[k][i][t])
    controls = {}
    for k in sorted(tasks):
        controls[k] = alternatives(rate,lambda t,i:feedback(k,t,i))
    global_only = Learner(rate)
    route = {k:[] for k in controls}
    for t in range(3):
        for k in controls:
            i = global_only.action()
            route[k].append(i)
            global_only.observe(i,feedback(k,t,i))
    final = global_only.action()
    for k in controls:
        controls[k]["unkeyed"] = single((*route[k],final))
        for values in controls[k].values():
            check(sum(p for _,p in values)==1 and all(len(s)==4 for s,_ in values),"four calls")
    return controls


def serialize(v):
    if isinstance(v,F):
        return str(v)
    if isinstance(v,(list,tuple)):
        return [serialize(x) for x in v]
    if isinstance(v,dict):
        return {str(k):serialize(x) for k,x in v.items()}
    return v


def freeze(tasks,runs,rate):
    chosen = {}
    for name in next(iter(runs.values())):
        table = [runs[k][name] for k in sorted(runs)]
        final = [sum(w for policy in table for path,w in policy if path[3]==i) for i in IDS]
        check(sum(final)==len(tasks),"routing count")
        chosen[name] = dict(calls=4*len(tasks),fourth=final,decisions=root(serialize(table)))
    return dict(keys=root(sorted(tasks)),tasks=len(tasks),order=ranking(rate),policies=chosen)
