"""Audit the exposed panel. Recreate protected activations on precisely the original batches."""
from collections import Counter,defaultdict
import json

import torch
from ...context.route import select
from ...directory.routing import FULL
from ...joint.bank import observe
from ...replay import check,save,snapshot,timed
from ...solve import batch,need
from ..policy import demand,MODES,PEERS,SIZE,WIDTH,EPOCHS,Learner,plan
from ..run import evidence,lookups,effects
from ..train import HERE,train,args,identity
from .limit import census,ex_ante
from .scope import NAMES,registry,shortlist,lookup

BUDGET = (EPOCHS-1)*SIZE*(SIZE-1)


def protected(net,tok,cases,rows):
    targets = torch.full((32*SIZE,),-1)
    for i,c in enumerate(cases):
        targets[i//WIDTH*32+i%WIDTH] = c.new
    costs = {}
    for k in range(0,len(rows),8):
        part = rows[k:k+8]
        if not any(row[2]=="near" and row[4] for row in part):
            continue
        raw = observe(net,batch(tok,[row[3] for row in part])).original
        for j,(_,_,kind,text,hits) in enumerate(part):
            if kind=="near" and hits:
                key = select(hits.values())
                want,kl = effects(raw[j],hits,targets,kind)[key]
                costs[k+j] = int(want!=int(raw[j].argmax())),kl
    return costs


def count(result,kind,choice,truth,old,dist):
    if kind=="near":
        result["near"] += 1
        result["fresh"] += int(not old)
        if choice>=0:
            changed,kl = dist
            result["changed"] += changed
            result["kl"] += kl
            if not old:
                result["fresh_changed"] += changed
                result["fresh_kl"] += kl
    else:
        result[kind] += 1
        result[kind+"_routed"] += int(choice==truth)


def simulate(seed,epoch,mode,local,dirs,rows,costs,old,books,oracle,history):
    calls = demand(seed,mode,epoch)
    prior = plan(seed,epoch,"history",history.total,history.last)
    batches = defaultdict(list)
    for q,(owner,slot,kind,text,hits) in enumerate(rows):
        i = calls[owner,slot] if kind=="remote" else owner
        batches[i].append((q,text))
        if epoch and kind=="remote" and select(hits.values())==32*owner+slot:
            oracle.append((epoch,i,owner))
    feedback = []
    for i in range(SIZE):
        source = batches[i]
        need(len(source)==12*WIDTH)
        for code,(idx,delivery) in dirs.items():
            masks,choices = shortlist(i,[s for _,s in source],idx)
            options = {NAMES[code]+"_"+str(k or "all"):v for k,v in choices.items()}
            if code==FULL:
                options["history"] = prior[i]
                options["unrestricted"] = PEERS-{i}
            for name,allowed in options.items():
                result = Counter(edges=len(allowed))
                if i==0:
                    result["directory"] = delivery
                for (q,text),mask in zip(source,masks,strict=True):
                    owner,slot,kind,_,all_hits = rows[q]
                    if epoch==0 and name!="history":
                        continue
                    peers = mask&allowed
                    hits,wires = lookup(local,i,q,text,peers)
                    expected = {p:v for p,v in all_hits.items() if p==i or p in allowed}
                    need(hits==expected)
                    result["queries"] += len(peers)
                    result["bytes"] += wires
                    choice = select(hits.values())
                    truth = 32*owner+slot if kind!="near" else -1
                    if name=="history" and choice>=0 and choice//32!=i:
                        feedback.append((i,choice//32,choice==truth))
                    count(result,kind,choice,truth,text in old,costs.get(q))
                if epoch:
                    books[name][i].update(result)
    history.ingest(prior,feedback)


def summarize(book):
    total = Counter()
    for m in book:
        need(m["near"]==10*WIDTH*(EPOCHS-1) and m["fresh"] and m["remote"]==m["home"]==WIDTH*(EPOCHS-1))
        total.update(m)
    return dict(total=dict(total),all_bytes=total["directory"]+total["bytes"],
                max_kl=max(m["kl"]/m["near"] for m in book),
                max_fresh_kl=max(m["fresh_kl"]/m["fresh"] for m in book),
                min_kept=min(1-m["changed"]/m["near"] for m in book),
                min_fresh_kept=min(1-m["fresh_changed"]/m["fresh"] for m in book))


def reconcile(record,parent,oracle):
    a = census(oracle,BUDGET)
    for name,base in (("history","history"),("unrestricted","all")):
        p,q = Counter(record[name]["total"]),Counter(parent[base]["primary"]["total"])
        need(all(p[k]==q[k] for k in ("edges","remote_routed","home_routed","changed","near")))
        need(abs(p["kl"]-q["kl"])<1e-10)
    need(record["unrestricted"]["total"]["remote_routed"]==a["maximum"])
    for k,item in record.items():
        u = item["total"]
        if u["edges"]<=a["budget"]:
            need(u["remote_routed"]<=a["oracle_with_budget"])
        item["within"] = (u["edges"]<=a["budget"] and u["remote_routed"]>=a["target"]
                          and item["max_kl"]<=.005 and item["min_kept"]>=.95)
    return a


@torch.no_grad()
def run(folder,model,repo):
    lock,(cases,table,net,tok) = train(folder,model,repo)
    parent = json.loads((HERE/"results.json").read_bytes())
    need(lock==json.loads((HERE/"sealed.json").read_bytes()) and identity(lock)==parent["lock"])
    ext,old,sig = evidence(folder)
    need(parent["test_examples"]==sig)
    base = snapshot(net)
    oracle = {m:[] for m in MODES}
    books = {m:defaultdict(lambda:[Counter() for _ in PEERS]) for m in MODES}
    learners = {m:Learner() for m in MODES}
    counts = Counter()
    for epoch in range(EPOCHS):
        part = cases[SIZE*WIDTH*epoch:SIZE*WIDTH*(epoch+1)]
        local,dirs = registry(part,table,epoch)
        rows = list(lookups(part,table,ext))
        need(len(rows)==SIZE*WIDTH*12 and all(len(x[4])<=1 for x in rows))
        counts["queries"] += len(rows)
        counts["projected"] += sum(len(r[4]) for r in rows)
        costs = protected(net,tok,part,rows)
        counts["near_active"] += len(costs)
        for mode in MODES:
            simulate(lock["seed"],epoch,mode,local,dirs,rows,costs,old,books[mode],oracle[mode],learners[mode])
        check(net,base)
        print(epoch,counts,flush=True)
    need(counts["queries"]==parent["stats"]["forwarded"] and counts["projected"]==parent["stats"]["projected"])
    panels = {}
    for mode in MODES:
        record = {name:summarize(v) for name,v in books[mode].items()}
        limits = reconcile(record,parent["results"][mode]["methods"],oracle[mode])
        panels[mode] = dict(limits=limits,protocols=record)
    return dict(results=panels,parent=identity(parent),stats=counts,adoptions=0,
                diffuse_expected_upper=ex_ante(BUDGET//10))


if __name__=="__main__":
    f,m,r,o = args()
    out,time = timed(lambda:run(f,m,r))
    save(o/"results.json",out)
    save(o/"time.json",time)
    print({k:r["limits"]["feasible"] for k,r in out["results"].items()})
