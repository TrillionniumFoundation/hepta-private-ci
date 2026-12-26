"""Train with the state rendered for each completed A request, plus prior experience."""

import argparse
import math
import os
import sqlite3
import time

import numpy as np

import cohorts
import decision
import exposures
import fit_words
import grading
import holdout as h
import marginal
import packet
import receiver
import study as s


def inspect_task(raw,folder,phase,name,token,admission,model):
    note=h.read(folder/"commit.json")
    hot=h.read(folder/"fresh.json")
    n=len(raw["labels"])*2
    if (
        note["phase"]!=phase or note["model"]!=model or note["profile"]!=token
        or note["files"]!=4*n or note["admission"]!=admission or note["slot"]!=name
        or hot["receipt"]!=s.sha(folder/"commit.json") or hot["reads"]!=n//2
        or hot["rendered"]!=n or hot["reused"] or hot["prior"]["orders"]
        or sum(hot["output"].values())!=n
    ):
        raise ValueError("ordinary task receipt")
    base=h.group(raw,s.ASSETS)
    coins=np.random.default_rng(s.FAIL[phase]).integers(8,size=(n,2))[:,0]!=0
    used=(np.arange(n)%2)*coins
    db=sqlite3.connect((folder/"task.db").resolve().as_uri()+"?mode=ro",uri=True)
    digests=[]
    counts=np.empty((n,4),dtype=np.int64)
    quality=np.empty((n,len(grading.FIELDS)))
    text=np.empty(n,dtype=np.int64)
    if db.execute("SELECT binding FROM run").fetchall()!=[(note["binding"],)]:
        raise ValueError("storage binding")
    for j in range(n):
        rng=j%2
        records=db.execute("SELECT seq,value,data FROM readings WHERE request=?",(j,)).fetchall()
        ledger=db.execute("SELECT code,amount FROM orders WHERE request=? ORDER BY seq",(j,)).fetchall()
        reserve=db.execute("SELECT rule,reserve FROM account WHERE request=?",(j,)).fetchone()
        if (
            len(records)!=rng or len(ledger)!=rng+1 or reserve!=(rng,rng)
            or sum(k[1] for k in ledger)!=rng
            or ledger[-1][0]!=decision.Action(rng,int(used[j]),0,15).wire()
        ):
            raise ValueError("purchase")
        if rng:
            arrived=raw["audio"][j//2,4:7].tobytes() if used[j] else b""
            status=2+int(base["signal"][j]&1) if used[j] else 1
            if records!=[(0,status,arrived)]:
                raise ValueError("arrival")
        row=db.execute("SELECT answer,png,wave,avi FROM outputs WHERE request=?",(j,)).fetchone()
        digests.append(decision.digest(*row).encode())
        counts[j]=list(map(len,row))
        word,a,v=packet.decode(rng,row)
        text[j]=word
        view=packet.Media(text[j:j+1],a[None],v[None])
        target=grading.Future.from_bank(raw,np.array([j//2]),np.array([rng]))
        quality[j]=grading.scores(view,target)[0]
    db.close()
    if (
        note["digest"]!=decision.digest(*digests) or note["bytes"]!=counts.sum(0).tolist()
        or note["failed"]!=n//2-int(used.sum()) or note["ingress"]!=9600*int(used.sum())
        or note["account"]["paid"]!=n//2
    ):
        raise ArithmeticError("A/C delivery")
    return base,used,quality,counts,text


def dataset(name,token,admission):
    binding=s.approved(token)
    model_ref=binding["parents"][name]
    model=receiver.load(s.parent_path(name),model_ref)
    origin=s.OUT/"origin"/name
    base,meta=exposures.load(s.HOME,s.OLD,s.BANK,name,"train")
    raw=cohorts.open_bank(s.DATA,s.OUT,"A",admission)
    keys,used,q,sizes,words=inspect_task(raw,origin,"A",name,token,admission,model_ref)
    req,state,mass=exposures.assignments(len(raw["labels"]))
    # Both slices of the color response refer to the same realized delivery.
    state=used[req]
    norm=h.reference(s.ASSETS)[1]
    z=np.empty((len(used),64))
    logits=np.empty((len(used),4))
    for a in (0,1):
        for first in range(0,len(used),32):
            idx=np.arange(first,min(first+32,len(used)))
            ids=idx[used[idx]==a]
            if len(ids):
                _,z[ids],logits[ids]=exposures.feature(raw,ids,a,model,norm)
    if not np.array_equal(words,logits.argmax(1)):
        raise ArithmeticError("different delivered word")
    new=dict(request=req,seen=state,prob=mass,label=raw["labels"][req//2,req%2],
             features=z[req],logits=logits[req],quality=q[req],sizes=sizes[req],**keys)
    if (
        set(new)!=set(base) or not np.array_equal(new["logits"].argmax(1)==new["label"],new["quality"][:,0])
        or not np.array_equal(np.bincount(req,weights=mass),np.ones(len(used)))
    ):
        raise ArithmeticError("rows")
    new["request"]=req+len(base["root"])
    combined={k:np.concatenate((base[k],new[k])) for k in base}
    if not np.array_equal(marginal.answer(combined,model),combined["logits"].argmax(1)):
        raise ArithmeticError("parent features")
    image=origin/"rows.npz"
    desc=dict(
        history=meta["archive"],new_recordings=len(raw["labels"]),new_requests=len(used),
        experience=s.sha(origin/"commit.json"),model=model_ref,profile=token,admission=admission,
        rows=len(combined["request"]),effective=int(combined["prob"].sum()),new_seen=int(used.sum()),
        snapshot=h.pack(image,combined),fields=h.stamp(combined),bytes=image.stat().st_size,
        frontier=s.digest(dict(history=meta["data"],admission=admission,excluded_at_capture=True,
                               local_review="admitted-only")),
    )
    code=h.save(origin/"source.json",desc)
    print(code,name,desc["rows"],desc["new_seen"],flush=True)


def enroll(slot,token,admission):
    seed,kind=s.role(slot)
    binding=s.approved(token)
    folder=s.folder(slot)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    model_key=binding["parents"][seed]
    model=receiver.load(s.parent_path(seed),model_key)
    origin=s.OUT/"origin"/seed
    desc=h.read(origin/"source.json")
    old=origin/"commit.json"
    receipt=s.sha(old)
    table=origin/"rows.npz"
    if (
        receipt!=desc["experience"] or desc["profile"]!=token or desc["admission"]!=admission
        or admission!=s.sha(s.ADMISSION) or desc["model"]!=model_key or desc["snapshot"]!=s.sha(table)
        or table.stat().st_size!=desc["bytes"]
    ):
        raise ValueError("source")
    rule=s.rule(slot,binding)
    opening=dict(
        kind=kind,model=model_key,components=s.components(model,model_key),completed=receipt,
        profile=token,trust=binding["trust"],commit=s.digest(h.read(s.RUST)["commit"]),
        tree=s.digest(h.read(s.RUST)["files"]),grammar=binding["plan"],rule=rule,
    )
    s.emit(slot,"request",opening,token,binding)
    episode,_=s.emit(slot,"experience",dict(
        completed=receipt,transaction=s.sha(origin/"fresh.json"),input=h.read(old)["input"],
        media=h.read(old)["digest"],requests=desc["new_requests"],
    ),token,binding)
    stage=dict(
        snapshot=desc["snapshot"],experience=episode,frontier=desc["frontier"],rows=desc["rows"],
        bytes=desc["bytes"],commitment=s.sha(origin/"source.json"),effective=desc["effective"],
    )
    s.emit(slot,"dataset",stage,token,binding)
    result=s.confirm(slot,"dataset",token,binding,audit=True)
    print(slot,result["head"],result["awaiting"],flush=True)


def train(slot,token,admission):
    seed,kind=s.role(slot)
    binding=s.approved(token)
    folder=s.folder(slot)
    s.confirm(slot,"dataset",token,binding)
    index=h.read(folder/"dataset.json")
    bank=s.OUT/"origin"/seed
    desc=h.read(bank/"source.json")
    if (
        s.sha(bank/"source.json")!=index["commitment"] or desc["admission"]!=admission
        or s.sha(s.ADMISSION)!=admission or desc["experience"]!=s.sha(bank/"commit.json")
    ):
        raise ValueError("lineage")
    data=h.bundle(bank/"rows.npz",index["snapshot"])
    if h.stamp(data)!=desc["fields"]:
        raise ValueError("sample identity")
    model_key=binding["parents"][seed]
    parent=receiver.load(s.parent_path(seed),model_key)
    start=time.perf_counter_ns()
    cpu=time.process_time_ns()
    model,solves=marginal.fit(data,parent,kind,.01)
    use=time.process_time_ns()-cpu
    elapsed=time.perf_counter_ns()-start
    changes=fit_words.differences(parent,model)
    steps=sum(p["steps"] for p in solves)
    if (
        not all(p["eligible"] for p in solves) or not 1<=steps<=1000
        or not changes or not set(changes)<=set(fit_words.KEYS)
    ):
        raise ArithmeticError("training qualification")
    target=s.model_path(slot,True)
    digest=h.pack(target,model)
    loaded=receiver.load(target,digest)
    if changes!=fit_words.differences(parent,loaded):
        raise ValueError("model readback")
    info=dict(
        slot=slot,profile=token,admission=admission,data=index["snapshot"],kind=kind,steps=steps,
        changes=changes,solves=solves,parent=model_key,model=digest,bytes=target.stat().st_size,
        fit=marginal.measure(data,parent,loaded),cpu_ns=use,elapsed_ns=elapsed,
    )
    receipt=h.save(folder/"fit.json",info)
    body=dict(
        source=model_key,snapshot=index["snapshot"],profile=token,rule=s.rule(slot,binding),
        model=digest,components=s.components(loaded,digest),steps=steps,fit=receipt,
        milliseconds=max(1,math.ceil(elapsed/1.e6)),bytes=info["bytes"],
    )
    s.emit(slot,"training",body,token,binding)
    mark=s.confirm(slot,"training",token,binding,audit=True)
    print(slot,receipt,mark["head"],steps,changes,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("dataset","enroll","train"))
    p.add_argument("name",choices=s.SLOTS+s.PARENTS)
    p.add_argument("token")
    p.add_argument("admission")
    a=p.parse_args()
    os.umask(0o077)
    {"dataset":dataset,"enroll":enroll,"train":train}[a.op](a.name,a.token,a.admission)
