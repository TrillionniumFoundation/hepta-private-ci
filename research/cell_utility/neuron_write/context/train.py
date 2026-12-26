"""Subject-held final banks. Preserve the earlier fits and train without held examples."""
from hashlib import sha256
from pathlib import Path
from ..compact.train import (HERE as OLD,args,read,fit,fresh_third,identity,readback,Request,MANIFEST,
                             unique,mask,words,occurrences)
from ..replay import check,snapshot,timed,save
from ..solve import need
from ..source import load
from .boundary import Clause

HERE = Path(__file__).parent


def sample(folder,tok,seed):
    third = read(OLD/"sealed.json")
    latest,history,patterns,table,stats = fresh_third(folder,tok,third["seed"])
    need(stats==third["pool"] and len(bytes.fromhex(seed))==16)
    history.append((latest,third["seed"]))
    previous = {words(c.subject) for banks,_ in history for bank in banks for c in bank}
    eligible = []
    for row in readback(folder,"registry",MANIFEST)["cases"]:
        q = row["requested_rewrite"]
        name,t = q["subject"],q["prompt"]
        s = words(name)
        if s in previous or not s or t.count("{}")!=1:
            continue
        x = t.replace("{}",name)
        if len(occurrences(words(x),s))!=1:
            continue
        u,v = (tok(" "+q[k]["str"],add_special_tokens=False)["input_ids"] for k in ("target_new","target_true"))
        if len(u)==len(v)==1 and u!=v:
            eligible.append(Request(row["case_id"],x,t,name,q["relation_id"],u[0],v[0]))
    pool = list(unique(eligible,seed))
    selected = pool[:448]
    names = {words(c.subject) for c in selected}
    need(len(previous)==1280 and len(pool)==466 and len(names)==448 and not previous&names)
    scope = [table.get(mask(c.template),frozenset()) for c in selected]
    summary = dict(previous=len(previous),eligible=len(pool),chosen=len(names),overlap=0,
        relations=len({c.relation for c in selected}),targets=len({c.new for c in selected}),
        known=sum(bool(s) for s in scope),single=sum(s=={c.relation} for c,s in zip(selected,scope,strict=True)),
        indices=identity([c.index for c in selected]))
    return [selected[i:i+32] for i in range(0,448,32)],history,patterns,table,summary


def source():
    files = ("PLAN.md","exposed.json","route.py","boundary.py","train.py","run.py","test_route.py",
             "../compact/sealed.json","../compact/results.json")
    for k,v in read(OLD/"sealed.json")["source"].items():
        need(sha256((OLD/k).read_bytes()).hexdigest()==v)
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def train(folder,model,repo):
    seed = (HERE/"seed.txt").read_text().strip()
    (net,tok,_,_,spec),loading = timed(lambda:load(model,repo))
    snapshot0 = snapshot(net)
    (blocks,history,patterns,table,summary),sample_time = timed(lambda:sample(folder,tok,seed))
    records,clocks,banks,gates = [],[],[],[]
    for i,cases in enumerate(blocks):
        rec,t,bank = fit(net,tok,table,cases,i)
        gate,t["registration"] = timed(lambda:Clause(cases,table))
        need([gate.classify(c.text) for c in cases]==[(j,"literal") for j in range(len(cases))])
        check(net,snapshot0)
        records.append(rec)
        clocks.append(t)
        banks.append(bank)
        gates.append(gate)
        print("fit",i,rec["tables"]["sparse"]["valid"],flush=True)
    saved = dict(seed=seed,pool=summary,examples=0,banks=records,source=source(),revision=spec["revision"])
    return saved,dict(load=loading,sample=sample_time,banks=clocks),(net,tok,snapshot0,banks,gates,history,patterns,table)


if __name__=="__main__":
    f,m,r,o = args()
    lock,t,_ = train(f,m,r)
    save(o/"sealed.json",lock)
    save(o/"train.json",t)
    print(lock["pool"])
