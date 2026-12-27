"""Balanced one-neighbor graph selected by development counts before any test scoring."""
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import sys
import numpy as np

from massive_cell import (PEERS,SOURCES,demonstrations,features,infer,linear,respond,train)
from massive_data import (FRONT,N,PANEL,TOTAL,ROOT,checked,dataset,unpack)
from massive_panel import body,require
from massive_score import buckets,metrics,paired

EPIN = "b30d5b174d2169069f22d1a361f2d703cc574cfd1b2f81d992b992592ee0f9e1"
NODES = tuple(range(4))
GRAPHS = tuple(g for g in permutations(NODES) if all(j!=v for j,v in enumerate(g)))
RING = (1,2,3,0)
STAGES = (1,4,8,16,32,64,96,128,160,178)


def e5(path=ROOT,split=True):
    root = Path(path)
    record = checked(root/"massive_e.json",EPIN)
    require(record["panel"]==PANEL and record["key"]=="e","features")
    x = unpack(root,"massive_e_features",record["streams"]["features"],(TOTAL,63),"i1",split)
    require(np.max(np.abs(x.astype(int)))<=124,"range")
    return x


def view(task):
    # Route was fixed in the design. Source id only indexes the new-language experiment.
    old = task.peer<4
    ids = np.asarray([int(r[1]) for r in task.examples])
    return np.where(old,task.peer,ids%4)


def topology(dev):
    require(dev.shape==(4,4) and dev.dtype.kind in "iu" and (dev>=0).all() and
            len(GRAPHS)==9,"selection")
    def rank(g):
        good = [int(dev[i,j]) for i,j in enumerate(g)]
        return (-sum(good),-min(good),g)
    return min(GRAPHS,key=rank)


def free_choice(dev):
    return tuple(max((j for j in NODES if i!=j),key=lambda j:dev[i,j]) for i in NODES)


def trim(task,demo,stage):
    # Stage counts requests received locally, including those with no accepted actions.
    require(1<=stage<=178,"stage")
    subset = np.zeros(N,dtype=bool)
    for i in NODES:
        subset[np.flatnonzero(task.peer[:N]==i)[:stage]] = True
    return subset&(demo.supporters!=0)


def at_stage(task,x,demo,stage):
    fit = trim(task,demo,stage)
    dev = np.zeros((4,4),dtype=int)
    memory = {}
    counts = []
    for i in NODES:
        choosing = (task.peer[N:FRONT]==i)
        for j in NODES:
            mask = PEERS[i]|PEERS[j]
            if mask not in memory:
                ix = np.flatnonzero(fit&((demo.peers&mask)!=0))
                w = linear(x[ix],demo.actions[ix],60)
                memory[mask] = respond(x[N:FRONT]@w,task.owner)
            dev[i,j] = ((memory[mask]==task.action[N:FRONT])&choosing).sum()
        counts.append(int((fit&(task.peer[:N]==i)).sum()))
    graph = topology(dev)
    return [stage,counts,dev.tolist(),list(graph),list(free_choice(dev))]


def policies(task,x,labels):
    pred = {}
    coverage = {}
    for mask in range(1,16):
        fit,y = labels.admit(mask,7)
        w = linear(x[fit],y,60)
        pred[mask] = respond(x@w,task.owner)
        coverage[mask] = (len(fit),set(y.tolist()))
    return pred,coverage


def combine(table,assignment,route):
    require(len(assignment)==4 and set(route)==set(NODES),"routes")
    out = np.full(len(route),-1,dtype=int)
    for j,mask in enumerate(assignment):
        ix = route==j
        out[ix] = table[mask][ix]
    require((out>=0).all(),"coverage")
    return out


def paired_new(task,y,v):
    def align(a):
        return a[FRONT:].reshape(232,10)[:,4:]
    return paired(align(task.action),align(y),align(v))


def support(task,membership,supports,pred):
    report = []
    for group in (task.peer<4,task.peer>=4):
        good = absent = wrong_domain = same_domain = excluded = 0
        for i in range(FRONT,TOTAL):
            if not group[i]:
                continue
            known = supports[membership[i]][1]
            missing = sorted(set(range(60))-known)
            y = task.action[i]
            p = pred[i]
            require(p in known or p==missing[0],"zero columns")
            excluded += int(y in missing[1:])
            if y==p:
                good+=1
            elif y not in known:
                absent+=1
            elif task.owner[y]!=task.owner[p]:
                wrong_domain+=1
            else:
                same_domain+=1
        total = good+absent+wrong_domain+same_domain
        require(good<=total-excluded,"bound")
        report.append([total,good,absent,wrong_domain,same_domain,total-excluded])
    return report


def graph_mask(graph):
    return tuple(PEERS[i]|PEERS[j] for i,j in enumerate(graph))


def score_graphs(task,x,demo):
    path = [at_stage(task,x,demo,k) for k in STAGES]
    dev = np.array(path[-1][2])
    selected = tuple(path[-1][3])
    free = tuple(path[-1][4])
    pred,coverage = policies(task,x,demo)
    groups = view(task)
    masks = buckets(task)
    configs = dict(local=PEERS,all=(15,)*4,selected=graph_mask(selected),
                   fixed=graph_mask(RING),free=graph_mask(free))
    configs.update({"g"+"".join(map(str,g)):graph_mask(g) for g in GRAPHS})
    outputs = {name:combine(pred,bits,groups) for name,bits in configs.items()}
    table = {}
    for name,action in outputs.items():
        values = metrics(task,action,masks)
        assigned = np.take(configs[name],groups)
        table[name] = dict(mask=configs[name],measure=values,
                           proof=support(task,assigned,coverage,action),
                           paired=paired_new(task,outputs["selected"],action))
    for g in GRAPHS:
        row = table["g"+"".join(map(str,g))]["measure"]["dev"]
        require([a[1] for a in row]==[dev[i,j] for i,j in enumerate(g)],"development")
    def pool(key,p):
        return table[key]["measure"]["pooled"][p][1]
    delta = [pool("selected",p)-pool("fixed",p) for p in ("seen","new")]
    local = [table["selected"]["measure"]["test"][j][1]-table["local"]["measure"]["test"][j][1]
             for j in NODES]
    full = []
    for mask in sorted(pred):
        a = pred[mask]
        hit = a==task.action
        counts = [[int((hit&masks[p]&(groups==j)).sum()) for j in NODES] for p in ("seen","new")]
        full.append([mask,coverage[mask][0],len(coverage[mask][1]),counts,
                     sha256(a[FRONT:].astype(np.uint8).tobytes()).hexdigest()])
    report = dict(stages=path,selected=selected,fixed=RING,free=free,table=table,full=full,
                  assignments=np.bincount(groups[masks["new"]],minlength=4).tolist(),
                  gain=delta,vs_local=local,passed=min(delta)>0 and min(local)>=0)
    return report,outputs


def effect(task,bank,spaces):
    demos = demonstrations(task,bank)
    cases = {}
    actions = {}
    for base,x in spaces.items():
        for label in ("center","oracle"):
            samples = demos[label]
            requests = [(15,7)]
            if label=="center":
                requests += [(p,7) for p in PEERS]+[(15,s) for s in SOURCES]
            for p,s in requests:
                fit,y = samples.admit(p,s)
                for rule in (("ridge","separate","bp") if (p,s)==(15,7) else ("ridge",)):
                    key = "_".join(map(str,(base,label,p,s,rule)))
                    require(len(y)>0,"demo coverage")
                    model = train(x,fit,y,rule,task.owner)
                    actions[key] = infer(model,x,task.owner)
                    cases[key] = dict(count=len(y),stats=metrics(task,actions[key],buckets(task)))
    main = actions["e_center_15_7_ridge"]
    for k,v in cases.items():
        v["new"] = paired_new(task,main,actions[k])
    return cases


def run():
    task,bank = dataset()
    x = dict(m=features(bank,"m"),e=np.column_stack([e5().astype(float)/31,np.ones(TOTAL)]))
    demos = demonstrations(task,bank)["center"]
    results = {"circuit_effect.json":effect(task,bank,x)}
    for key,space in x.items():
        doc,out = score_graphs(task,space,demos)
        results["circuit_"+key+".json"] = doc
    return results


if __name__=="__main__":
    directory = Path(sys.argv[1])
    directory.mkdir()
    for filename,result in run().items():
        data = body(result)+b"\n"
        (directory/filename).write_bytes(data)
        print(filename,len(data),sha256(data).hexdigest())
