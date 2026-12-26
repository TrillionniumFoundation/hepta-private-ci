"""Paired task-level evaluation of frozen directed contacts. No tool execution."""
from pathlib import Path
from hashlib import sha256
import sys
import numpy as np
from compact import batch,development
from prefix import DOMAINS,load
from learned_fit import HERE,SEEDS,branches,derive,infer,joined,schedule
from learned_local import COUNT,NODES,need,packed


def apply(obs,table):
    raw = bytes.fromhex(table)
    tab = np.frombuffer(raw,dtype=np.uint8).reshape(4,COUNT)
    need((tab<4).all(),"destination")
    return tab[obs["node"],obs["keys"]].astype(np.int64)


def edges(node,dest):
    raw = np.bincount(node*4+dest,minlength=16).reshape(4,4)
    np.fill_diagonal(raw,0)
    return raw


def outcomes(obs,route):
    return obs["choices"][np.arange(len(route)),route],(obs["node"]!=route).astype(np.int64)


def policies(lock,obs,uniform):
    node = obs["node"]
    zero = np.zeros(len(node),dtype=np.int64)
    routes = {k:apply(obs,joined(lock["primary"],k)) for k in ("safe","context","fixed")}
    routes["all_development"] = apply(obs,lock["all_development"])
    routes["uniform"] = uniform
    options = {k:outcomes(obs,v) for k,v in routes.items()}
    options.update(local=(obs["own"],zero),pooled=(obs["joint"],zero),
                   ensemble=(obs["ensemble"],zero+3))
    return routes,options


def changes(primary):
    rows = []
    for endpoint in primary:
        i = endpoint["node"]
        before = bytes([i])*COUNT
        links = set()
        for g,stage in endpoint["curve"]:
            after = bytes.fromhex(stage)
            now = set(after)-{i}
            rows.append(dict(group=g,node=i,born=sorted(now-links),died=sorted(links-now),
                             switches=sum(a!=b for a,b in zip(before,after,strict=True)),
                             delegated=sum(a!=i for a in after)))
            before,links = after,now
        need(before.hex()==endpoint["tables"]["safe"],"end of stream")
    return sorted(rows,key=lambda r:r["group"])


def summarize(correct,requests,data):
    pos = np.array([sl.start for sl in data.blocks()])
    complete = np.logical_and.reduceat(correct,pos)
    def one(mask):
        matches = int(correct[mask].sum())
        cost = int(requests[mask].sum())
        return dict(positions=int(mask.sum()),matches=matches,requests=cost,
                    net100=100*matches-cost,episodes=int(mask[pos].sum()),
                    exact=int(complete[mask[pos]].sum()))
    return dict(all=one(np.ones(len(correct),dtype=bool)),
                teachers=[one(data.teacher==i) for i in NODES])


def uncertainty(rows):
    groups = len(rows)
    repeated = np.random.default_rng(SEEDS[0]).integers(0,groups,(2000,groups))
    def column(k):
        return np.array([v[k] for v in rows],dtype=np.int64)
    count = column("positions")
    results = {}
    for k in ("local","pooled"):
        gain = column("safe")-column(k)
        denom = count[repeated].sum(axis=1)
        samples = gain[repeated].sum(axis=1)
        # A net100 unit per position is one percentage point. Report millionths of a point.
        endpoints = np.sort(1_000_000*samples//denom)[[49,999,1949]]
        results[k] = dict(net100=int(gain.sum()),interval_micro_pp=endpoints.tolist(),
                          wins=int((samples>0).sum()),ties=int((samples==0).sum()),
                          gains=int((gain>0).sum()),losses=int((gain<0).sum()))
    return results


def score(domain,train,dev,data):
    lock,_ = derive(domain,train,dev)
    raw = (HERE/("learned_dev_"+domain+".json")).read_bytes()
    need(raw==packed(lock)+b"\n","frozen")
    need(set(data.teacher)==set(NODES) and
         not set(data.group)&(set(train.group)|set(dev.group)),"task overlap")
    obs = infer(data.x,data.group,branches(train)[0])
    routes,opts = policies(lock,obs,schedule(data,domain,SEEDS[0]))
    # The diagnostic oracle sees labels. It asks once only where a correct alternative exists.
    correct = {k:y==data.y for k,(y,_) in opts.items()}
    spent = {k:q for k,(_,q) in opts.items()}
    correct["oracle"] = (obs["choices"]==data.y[:,None]).any(axis=1)
    spent["oracle"] = (correct["oracle"]&~correct["local"]).astype(np.int64)
    totals = {k:summarize(v,spent[k],data) for k,v in correct.items()}
    grouped = []
    for group in np.unique(data.group):
        ids = data.group==group
        net = {k:int(100*v[ids].sum()-spent[k][ids].sum()) for k,v in correct.items()}
        grouped.append(dict(group=int(group),positions=int(ids.sum()),**net))
    draws = uncertainty(grouped)
    passed = all(v["net100"]>0 and v["interval_micro_pp"][0]>0 for v in draws.values())
    versions = []
    usage = []
    for seed,table in zip(SEEDS,lock["versions"],strict=True):
        route = apply(obs,table)
        pred,req = outcomes(obs,route)
        graph = edges(obs["node"],route)
        usage.append(graph>0)
        gain = 100*((pred==data.y).astype(np.int64)-correct["local"])-req
        shifts = np.zeros((4,4),np.int64)
        np.add.at(shifts,(obs["node"],route),gain)
        need((np.diag(shifts)==0).all(),"self cost")
        versions.append(dict(seed=seed,active=int((graph>0).sum()),graph=graph.tolist(),
                             edge_net100=shifts.tolist(),
                             new_routes=int((route!=routes["safe"]).sum()),
                             new_actions=int((pred!=opts["safe"][0]).sum()),
                             **summarize(pred==data.y,req,data)["all"]))
    need(not versions[0]["new_routes"] and versions[0]["net100"]==totals["safe"]["all"]["net100"],
         "primary table")
    graphs = {k:edges(obs["node"],route).tolist() for k,route in routes.items()}
    links = []
    for i in NODES:
        for j in NODES:
            if i!=j:
                m = (obs["node"]==i)&(routes["safe"]==j)
                links.append(dict(node=i,to=j,requests=int(m.sum()),
                                  gained=int((m&~correct["local"]&correct["safe"]).sum()),
                                  lost=int((m&correct["local"]&~correct["safe"]).sum())))
    return dict(domain=domain,lock=sha256(raw).hexdigest(),totals=totals,graphs=graphs,
                draws=draws,clear=passed,tasks=grouped,seeds=versions,
                usage=np.sum(usage,axis=0).tolist(),distinct_graphs=len({v.tobytes() for v in usage}),
                changes=changes(lock["primary"]),links=links)


if __name__=="__main__":
    folder = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(mode=0o700)
    for d in DOMAINS:
        cols,t,b = development(folder,d)
        result = score(d,t,b,batch(load(folder,d,("score",)),cols))
        (out/("learned_"+d+".json")).write_bytes(packed(result)+b"\n")
