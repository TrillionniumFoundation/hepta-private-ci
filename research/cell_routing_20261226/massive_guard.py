"""Support-preserving menu routing. Each withdrawal recomputes both the fit and action support."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np

from massive_cell import demonstrations,respond
from massive_data import FRONT,N,ROOT,checked,dataset,unpack
from massive_match import THIRD,calibration,select,third
from massive_match_fit import NEURAL,TYPES,scoring
from massive_panel import LANG,body,digest,order,require
from massive_prior import SECOND,direct,matrix,measure,panels
from massive_step import difference

FOURTH = "415c2709d141cde15dc4fd17b740a7de41514c7ba9c023462970dfe125fa5edb"
BLOCK = "62e9b473a78eda4e995ad08569e2c9ac267c901d10c32a2475ffaf07921113b6"


def fourth(task):
    previous = third(task)
    record = checked(ROOT/"massive_f.json",FOURTH)
    desc = record["fourth"]
    old = checked(ROOT/"massive_v.json",SECOND)["second"]
    known = {str(k) for k,_ in old["selection"]+previous.description["selection"]}
    known.update(str(row[1]) for row in task.examples)
    ids = [str(k) for k,j in desc["selection"]]
    count = desc["count"]
    require(record["prior"]==SECOND and digest(desc)==BLOCK and count==10*len(ids)
            and len(set(ids))==len(ids) and not known.intersection(ids)
            and sorted(ids,key=order)==ids,"independent ids")
    raw = unpack(ROOT,"massive_f_features",record["streams"]["features"],(count,63),"i1",True)
    require(np.max(abs(raw.astype(int)))<=124 and len(desc["exact"])==len(desc["normalized"])==count,
            "coordinates")
    exact = np.array([v=="1" for v in desc["exact"]])
    earlier = np.array([v=="1" for v in desc["normalized"]])
    require(not (exact&~earlier).any(),"duplicates")
    return replace(previous,description=desc,examples=matrix(raw),language=np.tile(np.arange(10),len(ids)),
                   y=np.repeat([j for k,j in desc["selection"]],10),exact=exact,earlier=earlier)


def support(labels):
    active = np.zeros(60,dtype=bool)
    require(labels.ndim==1 and np.issubdtype(labels.dtype,np.integer)
            and np.all((labels>=0)&(labels<60)),"actions")
    active[labels] = True
    return active


def gate(before,after,live,both=True):
    require(live.shape==(60,) and live.dtype==bool and before.shape==after.shape
            and before.ndim==1 and type(both) is bool and
            all(np.issubdtype(x.dtype,np.integer) and np.all((0<=x)&(x<60))
                for x in (before,after)),"decisions")
    admit = live[before]
    if both:
        admit &= live[after]
    return np.where(admit,after,before)


def propose(owner,query,fits,active):
    raw = {k:respond(scoring(fits[k],query),owner) for k in ("P",*TYPES)}
    initial = raw["P"]
    for k in TYPES:
        raw[k+"_guard"] = gate(initial,raw[k],active)
        raw[k+"_one"] = gate(initial,raw[k],active,False)
    return raw


def impact(data,p,r,active):
    a = gate(p,r,active)
    b = gate(p,r,active,False)
    target = data.y
    covered = active[target]
    require(np.array_equal((p==target)[~covered],(a==target)[~covered]) and
            not np.any((p==target)&(b!=target)&~covered),"protection")
    rows = {}
    for name,mask in [("new",data.language>=4),("seen",data.language<4)]:
        def n(condition):
            return int(np.count_nonzero(mask&condition))
        block = ~active[p]
        reject = ~active[r]
        changed = r!=p
        result = dict(total=n(np.ones_like(mask)),diff=n(changed),unsupported_first=n(block),
                      unsupported_second=n(reject),blocked=n(changed&(block|reject)),
                      one_blocked=n(changed&block),supported=n(covered))
        for tag,decision in [("raw",r),("guard",a),("one",b)]:
            delta = (decision==target).astype(int)-(p==target)
            result[tag] = [n((delta==1)&covered),n((delta==-1)&covered),
                           n((delta==1)&~covered),n((delta==-1)&~covered)]
        rows[name] = result
    return rows


def withdrawal(task,data,demo):
    p = respond(data.examples@data.p,task.owner)
    full = support(demo.admit(15,7)[1])
    witnesses = {}
    decisions = {}
    for who in range(8):
        if who:
            idx,y = demo.admit(15,who)
        else:
            idx = y = np.array([],dtype=np.int64)
        fit = direct(data.x[idx],y,data.p,"shift",64,2)
        present = support(y)
        r = respond(data.examples@fit,task.owner)
        fresh = gate(p,r,present)
        stale = gate(p,r,full)
        absent = ~present[data.y]
        require(np.array_equal((fresh==data.y)[absent],(p==data.y)[absent]),"exit")
        def key(v):
            return dict(digest=sha256(v.astype(np.uint8).tobytes()).hexdigest(),
                        language=(v==data.y).reshape(-1,10).sum(axis=0).tolist())
        a = stale==data.y
        b = p==data.y
        witnesses[str(who)] = dict(size=len(y),support=np.flatnonzero(present).tolist(),
                                   stale_wrong=int(np.sum(~a&b&absent)),stale_right=int(np.sum(a&~b&absent)),
                                   changes=int(np.sum(stale!=fresh)),direct=key(r),guarded=key(fresh))
        decisions[who] = fresh
    edges = []
    for u,q in decisions.items():
        for bit in (1,2,4):
            if u&bit:
                continue
            v = u|bit
            z = decisions[v]
            diff = (z==data.y).astype(int)-(q==data.y)
            vals = diff.reshape(-1,10)
            edges.append([u,v,int((z!=q).sum()),int((diff>0).sum()),int((diff<0).sum()),
                          int(vals[:,:4].sum()),int(vals[:,4:].sum())])
    return dict(witnesses=witnesses,edges=edges)


def evaluate(cohort=fourth):
    task,bank = dataset()
    demo = demonstrations(task,bank)["center"]
    data = cohort(task)
    args = calibration(task,data,demo)
    reports,fits,_ = select(args)
    require([reports[k]["chosen"] for k in TYPES]==[[64,2],[64,2],[64,16],[64,16]],"old choices")
    active = support(args[1])
    dev = propose(task.owner,args[3],fits,active)
    def count(v):
        hits = (v==args[4]).reshape(-1,4).sum(axis=0)
        return [int(hits.sum()),int(hits.min()),hits.tolist()]
    score = {k:count(v) for k,v in dev.items()}
    other = max(NEURAL,key=lambda k:score[k+"_guard"][:2])
    pred = propose(task.owner,data.examples,fits,active)
    groups = panels(data,demo)
    results = measure(task,data,groups,pred,"R_guard")
    primary = results["R_guard"]["score"]
    def diff(k,name):
        return primary[name][1]-results[k]["score"][name][1]
    delta = [diff("R",n) for n in ("new","seen")]+[diff("P","new")]
    impact_rows = {k:impact(data,pred["P"],pred[k],active) for k in TYPES}
    pairs = {k:difference(data,pred["R_guard"],pred[k]) for k in ("P","R","B","B_guard","L_guard")}
    candidates = withdrawal(task,data,demo)
    witness = candidates["witnesses"]["7"]
    for k,r in [("R","direct"),("R_guard","guarded")]:
        require(witness[r]["digest"]==results[k]["actions"],"primary decisions")
    report = dict(sample=digest(data.description),langs=LANG,selected=other,dev=score,
                  counts={k:int(v.sum()) for k,v in groups.items()},results=results,impact=impact_rows,
                  gain=delta,passed=min(delta[:2])>=0 and delta[2]>0,changes=digest(pairs),exit=digest(candidates))
    return report,pairs,candidates


if __name__=="__main__":
    for tag,result in zip(("guard","guard_pairs","guard_exit"),evaluate(),strict=True):
        data = body(result)+b"\n"
        name = "massive_"+tag+".json"
        with (Path(sys.argv[1])/name).open("xb") as f:
            f.write(data)
        print(name,len(data),sha256(data).hexdigest(),flush=True)
