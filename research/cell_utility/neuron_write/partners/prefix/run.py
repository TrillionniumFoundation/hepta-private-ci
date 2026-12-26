"""Frozen Pythia readout under shared text cues and explicitly simulated workspace tags."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
import torch

from ..policy import SIZE,WIDTH,EPOCHS,demand
from ..run import evidence,effects,prompts
from ..measure import summarize
from ...replay import check,snapshot,timed,save
from ...joint.bank import observe
from ...solve import batch,need
from .fit import HERE,args,fit,identity
from .gate import Catalog,conflict,symbolic,INTRO,METHODS


def summarize_all(records):
    out = {}
    for k in METHODS:
        p = summarize(records[k])
        t = p["total"]
        need(t["home"]==t["remote"]==3072 and t["near"]==30720)
        p["pass"] = bool(p["top_fails"]==p["kl_fails"]==0 and t.get("remote_routed",0)*20>=3072*19)
        out[k] = p
    return out


def observe_rows(net,tok,inputs):
    for i in range(0,len(inputs),8):
        group = inputs[i:i+8]
        raw = observe(net,batch(tok,[r[3] for r in group])).original
        need(len(raw)==8 and torch.isfinite(raw).all())
        yield from zip(group,raw,strict=True)


def replay(net,tok,group,examples,table,seed,e,add,seen):
    catalog = Catalog(group,table,seed,e)
    calls = demand(seed,"diffuse",e)
    rows = [(i,j,k,(INTRO if add else "")+t) for i,j,k,t in prompts(group,examples)]
    need(len(rows)==4608)
    labels = torch.full((32*SIZE,),-1)
    registration = Counter()
    for j,c in enumerate(group):
        a,b = divmod(j,WIDTH)
        key = a*32+b
        labels[key] = c.new
        decisions,_ = catalog.route(c.text,a)
        for name,u in decisions.items():
            registration[name] += int(u==key)
    stats = {name:[Counter() for _ in range(SIZE)] for name in METHODS}
    old,suffix,categories = Counter(),defaultdict(Counter),Counter()
    pairs = []
    trace = sha256()
    for (owner,slot,kind,text),raw in observe_rows(net,tok,rows):
        # Caller identity is used for accounting. Only scope policies see the task workspace.
        i = calls[owner,slot] if kind=="remote" else owner
        decisions,found = catalog.route(text,owner)
        old[kind] += int(text in seen)
        j = 32*owner+slot
        original = int(raw.argmax())
        target = int(labels[j])
        chosen = {v for v in decisions.values() if v>=0}
        projection = effects(raw,{v:(1,v) for v in sorted(chosen)},labels,kind)
        trace.update(identity([kind,owner,slot,original,decisions,projection]).encode())
        for peer,(q,tag,stem) in found.items():
            hit = kind!="near" and 32*peer+q==j
            categories[("target_" if hit else "other_")+tag] += 1
            pairs.append(((peer,q,stem),int(hit)))
        normalized = symbolic(catalog,owner,found)
        for name,z in normalized.items():
            suffix[name][kind+"_active"] += int(z>=0)
            if kind!="near":
                suffix[name][kind+"_routed"] += int(z==j)
        for name,value in decisions.items():
            c = stats[name][i]
            c[kind] += 1
            top,kl = projection.get(value,(original,0.))
            if kind=="near":
                c["changed"] += int(top!=original)
                c["kl"] += kl
                c["near_active"] += int(value>=0)
            else:
                c[kind+"_routed"] += int(value==j)
                c[kind+"_wrong_key"] += int(value>=0 and value!=j)
                c[kind+"_hits"] += int(top==target)
                c[kind+"_base"] += int(original==target)
                need(value!=j or top==target)
    return stats,dict(raw_registration=registration,old=old,suffix=suffix,category=categories,
                      conflict=conflict(pairs),trace=trace.hexdigest())

@torch.no_grad()
def run(a,b,r):
    seal,(prior,draw,table,net,tok) = fit(a,b,r)
    need(seal==json.loads((HERE/"sealed.json").read_bytes()))
    examples,seen,original = evidence(a)
    for k in prior:
        seen.add(k.text)
        for texts in examples[k.index]:
            seen.update(texts)
    before = snapshot(net)
    output = {}
    for add,name in ((False,"natural"),(True,"intro")):
        records = defaultdict(list)
        history = []
        for e in range(EPOCHS):
            group = draw[e*384:(e+1)*384]
            state,details = replay(net,tok,group,examples,table,seal["seed"],e,add,seen)
            for key,x in state.items():
                records[key].append(x)
            check(net,before)
            history.append(details)
            print(name,e,details["category"],flush=True)
        output[name] = dict(rows=summarize_all(records),history=history)
    x,y = [v["rows"] for v in output.values()]
    def count(condition,arm,key):
        return condition[arm]["total"][key]
    checks = dict(remote=count(x,"prefix","remote_routed")>count(x,"clause","remote_routed"),
                  natural=count(x,"prefix","changed")<count(x,"clause","changed"),
                  shifted=count(y,"prefix","changed")>=count(y,"clause","changed"))
    return dict(seal=identity(seal),previous=original,views=output,checks=checks,
                hypothesis=all(checks.values()),adoptions=0,network=False,real_sessions=0)


if __name__=="__main__":
    f,m,r,o = args()
    result,clock = timed(lambda:run(f,m,r))
    save(o/"results.json",result)
    save(o/"time.json",clock)
    print(result["checks"])
