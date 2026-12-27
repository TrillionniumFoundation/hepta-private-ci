"""Enumerate all four-cell masks. Decide on development inputs before scoring any test rows."""
from itertools import product
import sys
import numpy as np

from massive_cell import PEERS,respond
from massive_data import ROOT,N,FRONT
from massive_graph import combine
from massive_growth import center,moments,predicted,problem
from massive_panel import body,digest,require

PRICES = (0,1,2,4,8,16)
LIMITS = (0,1,3)


def bank(task,demo,x,p):
    records = {}
    for mask in range(1,16):
        ids,y = demo.admit(mask,7)
        records[mask] = (center(*moments(x[ids],y),p),y)
    return records


def groups(task,owner,x,p,models):
    return {mask:predicted(x,p,w,y,owner)[1] for mask,(w,y) in models.items()}


def table(task,dev):
    rows = []
    for j,b in enumerate(PEERS):
        valid = task.peer[N:FRONT]==j
        rows.append({m:int(((pred==task.action[N:FRONT])&valid).sum()) for m,pred in dev.items() if b&m})
    return rows


def select(rows):
    best = {k:{} for k in LIMITS}
    counts = {}
    digest_rows = []
    for links in product(*(sorted(r) for r in rows)):
        costs = [m.bit_count()-1 for m in links]
        k = sum(costs)
        hits = [r[m] for m,r in zip(links,rows,strict=True)]
        record = [-sum(hits),-min(hits),links,hits]
        counts[k] = counts.get(k,0)+1
        digest_rows.append([links,hits])
        for limit in LIMITS:
            if max(costs)<=limit:
                prev = best[limit].get(k,record)
                best[limit][k] = min(prev,record)
    require(sum(counts.values())==4096 and list(sorted(best[3]))==list(range(13)),"graph coverage")
    prices = {}
    for limit,options in best.items():
        choices = {}
        for fee in PRICES:
            def rank(k):
                return (options[k][0]+k*fee,k,*options[k][1:3])
            choices[str(fee)] = min(options,key=rank)
        prices[str(limit)] = choices
    return best,prices,counts,digest(digest_rows)


def hits(data,actions):
    rows = (actions==data.y).reshape(-1,10)
    return [int(rows[:,:4].sum()),int(rows[:,4:].sum())]


def deploy(data,pred,graph):
    ids = np.repeat([i for i,j in data.description["selection"]],10)
    route = np.where(data.language<4,data.language,ids%4)
    out = combine(pred,graph,route)
    points = hits(data,out)
    peers = []
    removed = []
    for i,b in enumerate(PEERS):
        peers.append(hits(data,np.where(route==i,out,-1)))
        # Remove a site's outgoing contributions; it keeps its own local service.
        after = [mask if i==j else mask&~b for j,mask in enumerate(graph)]
        new = combine(pred,after,route)
        removed.append([a-z for a,z in zip(hits(data,new),points,strict=True)])
    require([sum(v) for v in zip(*peers,strict=True)]==points,"users")
    return dict(scores=points,peers=peers,withdraw_delta=removed,actions=digest(out.tolist()))


def evaluate(blocks=None):
    task,demo,x,p,tests,_ = problem(blocks)
    models = bank(task,demo,x,p)
    v = next(iter(tests.values()))
    dev = groups(task,task.owner,v.x[N:FRONT],p,models)
    development = table(task,dev)
    selected,prices,counts,d = select(development)
    offers = {k:groups(task,task.owner,data.examples,p,models) for k,data in tests.items()}
    result = {}
    for limit,row in selected.items():
        schedule = {}
        for k,(neg,low,links,by_peer) in sorted(row.items()):
            score = {key:deploy(data,offers[key],links) for key,data in tests.items()}
            schedule[str(k)] = dict(graph=links,dev=-neg,floor=-low,hits=by_peer,panels=score)
        result[str(limit)] = schedule
    return dict(development=development,counts=counts,all_graphs=d,choices=prices,schedule=result)


if __name__=="__main__":
    if len(sys.argv)==1:
        report = evaluate()
    else:
        require(sys.argv[1:]==["fourth"],"arguments")
        from massive_guard import fourth
        report = evaluate(lambda t:dict(f=fourth(t)))
    sys.stdout.buffer.write(body(report)+b"\n")
