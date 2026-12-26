"""Train on interventions in the small-combination slice only."""
from dataclasses import dataclass
import hashlib
import json
from math import prod
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np
import torch

from ...data import require
from ..telecom import corpus
from .simulator import ACTIONS,Local,classes,inventory

MASKS = tuple(range(1<<len(ACTIONS)))
SUBSETS = tuple(tuple(i for i in range(len(ACTIONS)) if m&(1<<i)) for m in MASKS)
SIZES = np.array([len(v) for v in SUBSETS])
BITS = (np.arange(len(MASKS))[:,None]&(1<<np.arange(len(ACTIONS))))>0
HEALTHY = (False,True,True,False,False,True,True,True)
LIMITS = (32,96)


def emit(item):
    print(json.dumps(item,allow_nan=False,sort_keys=True,indent=2))


def sources(repo):
    """Successful public training trials only. Count matching mock operation enums."""
    reports = {}
    roster = None
    for name in ("gpt","claude"):
        keys,archive = corpus.archive(repo,name)
        require(roster is None or keys==roster,"teacher keys")
        roster = keys
        counts = [0]*len(ACTIONS)
        tasks = trials = 0
        for key in keys[:57]:
            used = False
            for trial in range(4):
                e = archive[key,trial]
                if e["reward_info"]["reward"]!=1:
                    continue
                trials += 1
                used = True
                for message in e["messages"]:
                    if message["role"]!="user":
                        continue
                    for call in message.get("tool_calls") or []:
                        for i,(method,params) in enumerate(ACTIONS):
                            if call["name"]==method and call.get("arguments")==params:
                                counts[i] += 1
            tasks += int(used)
        reports[name] = dict(tasks=tasks,trials=trials,counts=counts,total=sum(counts))
        del archive
    return roster,reports


def orders(reports):
    """Integer products avoid changing tie order when comparing equal-size sets."""
    a,b = [[v+1 for v in reports[name]["counts"]] for name in ("gpt","claude")]
    both = [i*sum(b)+j*sum(a) for i,j in zip(a,b)]
    tie = np.random.default_rng(24123102).permutation(len(MASKS))
    def rank(weights):
        return sorted(MASKS,key=lambda m:(m.bit_count(),
                      -prod(weights[i] for i in SUBSETS[m]),int(tie[m])))
    return dict(gpt=rank(a),claude=rank(b),both=rank(both),uniform=rank([1]*len(a)))


def intervene(users):
    data,success = [],[]
    for initial in users:
        data.append(initial.read())
        valid = []
        for actions in SUBSETS:
            session = initial.copy()
            for action in actions:
                session.request(action)
            valid.append(session.available())
        success.append(valid)
    return np.array(data,bool),np.array(success,bool)


def shortest(success,indices):
    """Restrict feedback before selecting a target. No reference trajectories."""
    rank = sorted(indices,key=lambda m:(m.bit_count(),m))
    active = success[:,rank]
    solved = active.any(axis=1)
    minimum = np.array(rank)[active.argmax(axis=1)]
    ties = (active & (SIZES[rank][None,:]==SIZES[minimum][:,None])).sum(axis=1)
    return solved,minimum[solved],int(((ties>1)&solved).sum())


def dictionary(x):
    return np.column_stack((np.zeros(len(x),bool),np.ones(len(x),bool),x,~x))


def encode(row):
    return sum((1<<i) for i,v in enumerate(row) if v)


def hand(row):
    d = [a!=b for a,b in zip(row,HEALTHY)]
    return encode(d[:5]+[d[6],d[7],d[5],d[5]])


@dataclass(repr=False,frozen=True)
class Policy:
    needs_answers: bool
    choose: object


def stump(x,y):
    require(len(x)>0,"empty intervention coverage")
    d = dictionary(x)
    error = (d[:,:,None]!=y[:,None,:]).sum(axis=0)
    best = error.argmin(axis=0)
    def choose(row):
        return encode(dictionary(np.array([row],bool))[0,best])
    stats = dict(solved=len(x),distinct_columns=len(np.unique(d.T,axis=0)),
                 identified=int(((error==0).sum(axis=0)==1).sum()),
                 exact_bits=int((error.min(axis=0)==0).sum()),
                 training_errors=int(error.min(axis=0).sum()))
    return Policy(True,choose),stats,best


def neural(x,y):
    torch.manual_seed(24123100)
    model = torch.nn.Sequential(torch.nn.Linear(8,24,dtype=torch.float64),torch.nn.Tanh(),
                                torch.nn.Linear(24,9,dtype=torch.float64))
    optimizer = torch.optim.Adam(model.parameters(),lr=.02)
    a = 2*torch.as_tensor(x,dtype=torch.float64)-1
    b = torch.as_tensor(y,dtype=torch.float64)
    for _ in range(600):
        optimizer.zero_grad(set_to_none=True)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(model(a),b)
        loss.backward()
        optimizer.step()
    model.eval()
    @torch.no_grad()
    def choose(row):
        v = 2*torch.tensor(row,dtype=torch.float64)-1
        return encode((model(v)>=0).tolist())
    return Policy(True,choose),[p.detach().numpy() for p in model.parameters()]


def cost(n,indices):
    return dict(diagnostics=n*5,executions=n*sum(m.bit_count() for m in indices),
                checks=n*len(indices))


def train(x,success,reports):
    solved,masks,ties = shortest(success,MASKS)
    a,b = x[solved],BITS[masks]
    digest = hashlib.sha256()
    def record(array):
        digest.update(np.ascontiguousarray(array).tobytes())
    # Pin the fitted components without storing individual examples or coefficients.
    def nearest(row):
        delta = (a!=np.array(row,bool)).sum(axis=1)
        return int(masks[delta.argmin()])
    record(a)
    record(masks)
    fixed = min(MASKS,key=lambda m:(-int(success[:,m].sum()),m.bit_count(),m))
    record(np.array([fixed]))
    models = dict(near=Policy(True,nearest),hand=Policy(True,hand),
                  fixed=Policy(False,lambda _:fixed),all=Policy(False,lambda _:511),
                  none=Policy(False,lambda _:0))
    models["stump"],quality,selection = stump(a,b)
    record(selection)
    for name,labels in (("net",b),("permuted",np.random.default_rng(24123101).permutation(b))):
        models[name],layers = neural(a,labels)
        for weights in layers:
            record(weights)
    limited = {}
    ranked = orders(reports)
    for cap in LIMITS:
        costs = []
        for source,order in ranked.items():
            name = source+str(cap)
            trials = order[:cap]
            hits,labels,multi = shortest(success,trials)
            models[name],stats,coeff = stump(x[hits],BITS[labels])
            record(coeff)
            require(not np.any(hits & ~solved),"restricted success subset")
            full = masks[hits[solved]]
            stats.update(ties=multi,cost=cost(len(x),trials),
                         longer_than_full=int((SIZES[labels]>SIZES[full]).sum()))
            limited[name] = stats
            costs.append(stats["cost"])
        require(all(item==costs[0] for item in costs),"matched exploration")
    fitted = {}
    for name,model in models.items():
        guesses = np.array([model.choose(tuple(row) if model.needs_answers else None) for row in x])
        fitted[name] = dict(pass_count=int(success[np.arange(len(x)),guesses].sum()),
                            shortest_match=int((guesses[solved]==masks).sum()))
    return models,dict(digest=digest.hexdigest(),unsolved=int((~solved).sum()),ties=ties,
                       unique_answers=len(np.unique(x,axis=0)),quality=quality,
                       actual=cost(len(x),MASKS),limited=limited,training=fitted)


def prepare(repo):
    torch.set_num_threads(1)
    start = clock()
    roster,reports = sources(repo)
    cases,counts = inventory(repo,roster)
    lib = classes(repo)
    users = [Local(lib,r) for r in cases.pop("train")]
    times = dict(input_ns=clock()-start)
    start = clock()
    x,success = intervene(users)
    times["intervene_ns"] = clock()-start
    start = clock()
    policies,summary = train(x,success,reports)
    times["learning_ns"] = clock()-start
    return dict(inventory=counts,sources=reports,summary=summary),times,(lib,cases,policies)


if __name__=="__main__":
    result,times,_ = prepare(Path(sys.argv[1]))
    print(json.dumps(times,sort_keys=True),file=sys.stderr)
    emit(result)
