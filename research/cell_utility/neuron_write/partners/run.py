"""Reuse the actual frozen forward and projected answers across counterfactual routing policies."""
from collections import Counter
from hashlib import sha256
import json
import torch
from ..context.boundary import Clause
from ..context.route import EMPTY
from ..directory.routing import FULL,Directory,encode,entry
from ..joint.bank import observe
from ..replay import check,save,snapshot,timed
from ..scope.evaluate import held
from ..scope.registry import MANIFEST,readback
from ..solve import batch,need
from ..ceil.direct import intervene
from .policy import SIZE,WIDTH,PEERS,EPOCHS,MODES,METHODS,Learner,plan,demand,diagnostics
from .measure import score,report
from .train import HERE,train,fetch,args,identity


def evidence(folder):
    old,sig = held(folder)
    prior = readback(folder,"registry",MANIFEST)["cases"]
    seen = {s for pair in old.values() for texts in pair for s in texts}
    seen.update(q["prompt"].replace("{}",q["subject"]) for q in (r["requested_rewrite"] for r in prior))
    new = fetch(folder,["case_id","paraphrase_prompts","neighborhood_prompts"])
    return {x["case_id"]:(x["paraphrase_prompts"],x["neighborhood_prompts"]) for x in new},seen,sig


def prompts(cases,ext):
    for k,item in enumerate(cases):
        a,b = ext[item.index]
        need(len(a)==2 and len(b)==10)
        for kind,text in [("home",a[0]),("remote",a[1])]+[("near",p) for p in b]:
            need(isinstance(text,str) and text.strip())
            yield k//WIDTH,k%WIDTH,kind,text


def lookups(cases,table,ext):
    gates = [Clause(cases[k:k+WIDTH],table) for k in range(0,len(cases),WIDTH)]
    directory = Directory(FULL,[encode(FULL,i,1,g) for i,g in enumerate(gates)])
    scope = dict.fromkeys(PEERS,1)
    for owner,slot,kind,text in prompts(cases,ext):
        peers = directory.peers(owner,text,scope)|{owner}
        hits = {i:z for i in sorted(peers) if (z:=entry(gates[i],i,text))!=EMPTY}
        yield owner,slot,kind,text,hits


def effects(raw,hits,targets,kind):
    result = {}
    for _,key in hits.values():
        want = int(targets[key])
        need(want>=0)
        out = intervene(raw[None],torch.tensor([key]),targets,True)[0]
        top,indices = out.topk(2)
        need(int(indices[0])==want and float(top[0])-float(top[1])>=1.)
        kl = 0.
        if kind=="near":
            a,b = raw.double().log_softmax(0),out.double().log_softmax(0)
            kl = float((a.exp()*(a-b)).sum())
            need(kl>=-1e-12)
            kl = max(0.,kl)
        result[key] = (want,kl)
    return result


def simulate(rows,seed,epoch,mode,state,panels):
    # Both learners commit their own decisions before the current demand or any feedback.
    scopes = {k:plan(seed,epoch,k,state[k].total,state[k].last) for k in state}
    calls = demand(seed,mode,epoch)
    scopes.update(diagnostics(calls,scopes["history"]))
    for method,scope in scopes.items():
        result,feedback = score(rows,calls,scope)
        panels[method].append(result)
        if method in state:
            state[method].ingest(scope,feedback)
    return {k:[sorted(peers) for peers in v] for k,v in scopes.items()}


@torch.no_grad()
def run(folder,model,repo):
    lock,(chosen,table,net,tok) = train(folder,model,repo)
    need(lock==json.loads((HERE/"sealed.json").read_bytes()))
    base = snapshot(net)
    ext,old,sig = evidence(folder)
    state = {m:{k:Learner() for k in METHODS[:-2]} for m in MODES}
    panels = {m:{k:[] for k in METHODS} for m in MODES}
    stats,dups,unique = Counter(),Counter(),set()
    digest = sha256()
    schedules = []
    width = WIDTH*SIZE
    for e in range(EPOCHS):
        cases = chosen[e*width:(e+1)*width]
        targets = torch.full((32*SIZE,),-1)
        for i,c in enumerate(cases):
            targets[i//WIDTH*32+i%WIDTH] = c.new
        lookup = list(lookups(cases,table,ext))
        need(len(lookup)==12*width)
        rows = []
        for start in range(0,len(lookup),8):
            part = lookup[start:start+8]
            raw = observe(net,batch(tok,[x[3] for x in part])).original
            need(torch.isfinite(raw).all())
            for (owner,slot,kind,text,hits),x in zip(part,raw,strict=True):
                stats["forwarded"] += 1
                stats["projected"] += len(hits)
                stats["multiple"] += int(len(hits)>1)
                dups[kind] += int(text in old)
                unique.add(text)
                top = int(x.argmax())
                fixes = effects(x,hits,targets,kind)
                truth = int(targets[32*owner+slot])
                rows.append((owner,slot,kind,hits,top,fixes,truth))
        digest.update(identity(rows).encode())
        schedules.append({m:simulate(rows,lock["seed"],e,m,state[m],panels[m]) for m in MODES})
        check(net,base)
        print("epoch",e+1,stats,flush=True)
    result = {m:report(panels[m]) for m in MODES}
    return dict(lock=identity(lock),test_examples=sig,stats=stats,unique=len(unique),old_exact=dups,
                selections=identity(schedules),observations=digest.hexdigest(),results=result,
                all_passed=all(x["passed"]["history"] for x in result.values()),adoptions=0)


if __name__=="__main__":
    f,m,r,o = args()
    result,cost = timed(lambda:run(f,m,r))
    save(o/"results.json",result)
    save(o/"time.json",cost)
    print({k:v["passed"] for k,v in result["results"].items()})
