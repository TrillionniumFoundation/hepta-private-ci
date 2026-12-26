"""Build cue lookup maps exclusively from the training split, retaining all unseen classes."""
from collections import Counter

from prefix import DOMAINS,read,root,split,task_root
from stream_owner import require
from ..direct_cut.ceiling import construct,evaluate
from ..direct_cut.flow import flow,verify
from ..direct_cut.run import key
from ..direct_gain.run import TEACHERS,delta,tick
from ..direct_outcome.fit import exposure


SIZES = ("4","8","16","all")
CONTEXTS = ("teacher","global","domain","panel","global_constant","panel_constant","teacher_constant")


def group_key(mode,d,t,bits):
    require(mode in CONTEXTS,"context")
    if mode=="teacher_constant":
        return (t,) if bits is not None else None
    return key(mode,d,t,bits,0)


def training(archive):
    data,roster = {},{}
    for domain in DOMAINS:
        for teacher in TEACHERS:
            tasks,episodes = read(archive,domain,teacher)
            train,held = split(tasks)
            require(len(train)>=16 and set(train).isdisjoint(held),"split")
            index = {(task_root(domain,e["task_id"]),e["trial"]):e for e in episodes}
            keys = dict(train=root(train),first16=root(train[:16]),held=root(held),n=len(train))
            require(keys==roster.setdefault(domain,keys),"roster")
            rows = []
            for source in train:
                block = []
                for j in range(4):
                    ep = index[source,j]
                    bits,_ = exposure(ep["messages"])
                    reward = int(ep["reward_info"]["reward"]==1)
                    block.append((bits,reward))
                rows.append(block)
            data[domain,teacher] = rows
    return data,roster


def records(data,size,mode):
    inputs = []
    counts = Counter()
    for d in DOMAINS:
        for i,t in enumerate(TEACHERS):
            other = TEACHERS[(i+1)%3]
            n = len(data[d,t]) if size=="all" else int(size)
            original,alternate = data[d,t][:n],data[d,other][:n]
            require(len(original)==n==len(alternate),"support")
            counts[d] += n*4
            for a,b in zip(original,alternate,strict=True):
                block = [(group_key(mode,d,t,x),y,z,False) for (x,y),(_,z) in zip(a,b,strict=True)]
                inputs.append((1,block))
    return inputs,dict(counts)


def fingerprint(keys):
    def tag(x):
        if type(x) is tuple:
            return [tag(v) for v in x]
        return x.hex() if type(x) is bytes else x
    return root(sorted(root(tag(k)) for k in keys))


def fit(data,size,mode):
    start = tick()
    rows,counts = records(data,size,mode)
    n,edges,nodes,_ = construct(rows)
    prepared = tick()
    amounts,side = flow(n,edges)
    solved = tick()
    proof = verify(n,edges,amounts,side)
    observed = frozenset(nodes)
    enabled = frozenset(k for k,v in nodes.items() if v in side)
    value,scale,trials,switches = evaluate(rows,enabled)
    capacity = sum(v for (a,_),v in edges.items() if a==0)
    require(capacity-proof["flow"]==value and value>=0,"certificate")
    cost = dict(original_per_domain=counts,paired_trials=trials,logical_labels=2*trials,distinct_outcomes=trials,
                input_bytes=3*trials,original_labels=trials,aggregate_alternates=trials//4)
    result = dict(observed=len(observed),enabled=len(enabled),seen_digest=fingerprint(observed),
                  actions_digest=fingerprint(enabled),scale=scale,units=value,net=value/scale,
                  cost=cost,switches=switches,capacity=capacity,certificate=proof)
    clock = dict(construct=delta(start,prepared),solve=delta(prepared,solved),audit=delta(solved,tick()))
    return result,(observed,enabled),clock


def train_all(archive):
    start = tick()
    data,roster = training(archive)
    loaded = tick()
    tables,locked,times = {},{},{}
    for size in SIZES:
        tables[size],locked[size],times[size] = {},{},{}
        for mode in CONTEXTS:
            info,lookup,clocks = fit(data,size,mode)
            tables[size][mode] = lookup
            locked[size][mode] = info
            times[size][mode] = clocks
    return dict(roster=roster,models=locked),tables,dict(load=delta(start,loaded),tables=times,total=delta(start,tick()))
