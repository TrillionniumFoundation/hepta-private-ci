"""Read-only audit of A, training, B, signed selection, C and both restarts."""

import argparse
import os
import sqlite3

import numpy as np

import adjudicate
import cohorts
import evaluate as ev
import exposures
import fit_words
import holdout as h
import learn
import marginal
import packet
import receiver
import score_rows
import study as s
import task_stream
import verify_chain as vc


def inspect(phase,raw,identity,folder,model,key,token,admission,other=None):
    _,spec=task_stream.contract(phase,token,admission)
    source,seen,q,sizes,word=learn.inspect_task(raw,folder,phase,identity,token,admission,key)
    receipt=h.read(folder/"commit.json")
    fresh=h.read(folder/"fresh.json")
    n=len(word)
    if (
        n!=spec["offer"] or receipt["input"]!=spec["source"] or fresh["bytes"]!=receipt["ingress"]
        or receipt["account"]["outputs"]!=n or receipt["account"]["readings"]!=n//2
        or receipt["account"]["orders"]!=n+n//2 or receipt["account"]["held"]!=n//2
        or fresh["run"]!="fresh"
    ):
        raise ValueError("ordinary ledger")
    metadata=dict(
        model=key,commit=s.sha(folder/"commit.json"),packet=receipt["digest"],
        source=receipt["input"],requests=n,files=4*n,bytes=int(sizes.sum()),
        failed=receipt["failed"],purchases=n//2,debit=receipt["account"]["paid"],
        ingress=receipt["ingress"],decisions=fresh["output"],cpu=fresh["cpu"],wall=fresh["wall"],
        quality=q.mean(0).tolist(),restores={},
    )
    for run in (("cold","replay") if phase=="C" else ("cold",)):
        step=h.read(folder/(run+".json"))
        if (
            step["receipt"]!=metadata["commit"] or step["run"]!=run or step["prior"]!=receipt["account"]
            or step["reads"] or step["bytes"] or step["rendered"] or step["reused"]!=n
            or sum(step["output"].values())
        ):
            raise ValueError("new work on restart")
        metadata["restores"][run]=dict(reused=n,cpu=step["cpu"],wall=step["wall"],
                                      receipt=s.sha(folder/(run+".json")))
    norm=h.reference(s.ASSETS)[1]
    db=sqlite3.connect((folder/"task.db").resolve().as_uri()+"?mode=ro",uri=True)
    if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
        raise ValueError("database integrity")
    alternative=np.empty_like(word)
    # Exercise the full readout in binary64 at the same one-request batch size.
    for i in range(n):
        view=score_rows.evidence(raw,np.array([i//2]),np.array([i%2]),int(seen[i]))
        answer=receiver.forward(model,"H",norm,view)
        files=packet.render(view,answer).files(0,i%2)
        delivered=db.execute("SELECT answer,png,wave,avi FROM outputs WHERE request=?",(i,)).fetchone()
        if files!=delivered or word[i]!=answer.logits[0].argmax():
            raise ArithmeticError(("full decoder disagrees",identity,i,
                                   [a==b for a,b in zip(files,delivered,strict=True)]))
        if other is not None:
            counter=receiver.forward(other,"H",norm,view)
            if not (np.array_equal(counter.sound,answer.sound)
                    and np.array_equal(counter.residual,answer.residual)):
                raise ArithmeticError("non-text changed")
            alternative[i]=counter.logits[0].argmax()
    db.close()
    if other is not None:
        labels=raw["labels"].reshape(-1)
        metadata["diagnostic"]=dict(
            differing=int(np.count_nonzero(alternative!=word)),
            selected_correct=int(np.count_nonzero(word==labels)),
            other_correct=int(np.count_nonzero(alternative==labels)),
            selected_only=int(np.count_nonzero((word==labels)&(alternative!=labels))),
            other_only=int(np.count_nonzero((word!=labels)&(alternative==labels))),
        )
    return metadata,word,seen,q,sizes,source


def original(seed,token,admission,policy,raw):
    path=s.OUT/"origin"/seed
    ref=policy["parents"][seed]
    model=receiver.load(s.parent_path(seed),ref)
    info,words,seen,quality,sizes,base=inspect("A",raw,seed,path,model,ref,token,admission)
    desc=h.read(path/"source.json")
    rows=h.bundle(path/"rows.npz",desc["snapshot"])
    prior,meta=exposures.load(s.HOME,s.OLD,s.BANK,seed,"train")
    if (
        h.stamp(rows)!=desc["fields"] or desc["experience"]!=info["commit"]
        or desc["history"]!=meta["archive"] or desc["model"]!=ref or desc["profile"]!=token
        or desc["admission"]!=admission or desc["new_requests"]!=len(words)
        or desc["new_recordings"]!=len(words)//2 or desc["new_seen"]!=int(seen.sum())
        or desc["bytes"]!=(path/"rows.npz").stat().st_size
    ):
        raise ValueError("source binding")
    for k,p in prior.items():
        if not np.array_equal(rows[k][:len(p)],p):
            raise ValueError("historical rows")
    added={k:v[len(prior[k]):] for k,v in rows.items()}
    req=np.repeat(np.arange(len(words)),[1,2]*(len(words)//2))
    expected=dict(
        **base,seen=seen[req],label=raw["labels"].reshape(-1)[req],quality=quality[req],
        sizes=sizes[req],request=req+len(prior["root"]),prob=np.tile([1.,.125,.875],len(words)//2),
    )
    if (
        not all(np.array_equal(added[k],v) for k,v in expected.items())
        or not np.array_equal(marginal.answer(rows,model)[-len(req):],words[req])
        or not np.array_equal(np.bincount(req,weights=added["prob"]),np.ones(len(words)))
    ):
        raise ValueError("unoccupied states in A")
    norm=h.reference(s.ASSETS)[1]
    for a in (0,1):
        ids=np.flatnonzero(added["seen"]==a)
        for j in range(0,len(ids),32):
            take=ids[j:j+32]
            _,x,y=exposures.feature(raw,req[take],a,model,norm)
            if (
                not np.allclose(x,added["features"][take],atol=1e-12,rtol=1e-12)
                or not np.allclose(y,added["logits"][take],atol=1e-12,rtol=1e-12)
            ):
                raise ValueError("feature reconstruction")
    info.update(training_rows=len(rows["request"]),new_rows=len(req),mass=float(rows["prob"].sum()),
                new_mass=float(added["prob"].sum()),dataset=desc["snapshot"],
                source_receipt=s.sha(path/"source.json"))
    return info,model,rows


def witness(slot,chain,result,token,policy):
    f=s.folder(slot)
    mark=s.confirm(slot,"next",token,policy,audit=True)
    if (mark["disposition"]!="UsedByNextTask" or mark["awaiting"] is not None
            or any(mark[k]!=result[k] for k in ("initial","scope","parent","candidate",
                                                "chosen","partition","plan","head"))):
        raise ValueError("final Rust witness")
    for j,stage in enumerate(mark["stages"]):
        old=h.read(f/"marks"/(stage+".json"))
        if (
            old["head"]!=result["trace"][stage] or old["stages"]!=mark["stages"][:j+1]
            or old["awaiting"]!=(mark["stages"][j+1] if j+1<len(mark["stages"]) else None)
            or s.sha(f/(stage+".json"))!=vc.ref(chain["data"][stage])
            or old["scope"]!=result["scope"] or old["initial"]!=result["initial"]
        ):
            raise ValueError("archived stage "+stage)
    return dict(witness=result,controls=mark["negative"],exact_replays=mark["replays"],
                selection="Adopt" if mark["plan"] else "NoUpdate",final=mark["disposition"])


def inspect_branch(slot,chain,result,origin,raw,args,policy):
    token,admission,exam,report,proof=args
    f=s.folder(slot)
    seed,kind=s.role(slot)
    ob=chain["data"]
    source,parent,rows=origin
    details=witness(slot,chain,result,token,policy)
    vote=adjudicate.verdict(slot,*args)
    choice=vote["accepted"]
    if vote!={k:v for k,v in ob["evaluation"].items() if k not in ("stage","slot","previous","observed")}:
        raise ValueError("vote")
    root=s.OUT/"origin"/seed
    exp=ob["experience"]
    t=ob["dataset"]
    desc=h.read(root/"source.json")
    candidate=ob["training"]
    fit=h.read(f/"fit.json")
    tested=receiver.load(s.model_path(slot,True),candidate["model"])
    if (
        source["commit"]!=exp["completed"] or source["packet"]!=exp["media"]
        or source["source"]!=exp["input"] or source["requests"]!=exp["requests"]
        or exp["transaction"]!=s.sha(root/"fresh.json") or t["commitment"]!=source["source_receipt"]
        or any(desc[k]!=t[k] for k in ("snapshot","frontier","bytes","effective","rows"))
        or t["rows"]!=len(rows["request"]) or t["effective"]!=int(rows["prob"].sum())
        or s.components(parent,source["model"])!=ob["request"]["components"]
        or s.components(tested,candidate["model"])!=candidate["components"]
        or candidate["fit"]!=s.sha(f/"fit.json") or fit["data"]!=source["dataset"]
        or fit["model"]!=candidate["model"] or fit["parent"]!=source["model"]
        or fit["changes"]!=fit_words.differences(parent,tested)
        or fit["fit"]!=marginal.measure(rows,parent,tested) or fit["kind"]!=kind
    ):
        raise ValueError("training evidence")
    # A new solve from the occupied state table, without using the saved fit as a warm start.
    repeat,solves=marginal.fit(rows,parent,kind,.01)
    if solves!=fit["solves"] or set(repeat)!=set(tested) or any(
        not np.array_equal(v,tested[k]) for k,v in repeat.items()
    ):
        raise ValueError("fit replication")
    target,model,path,active=task_stream.authorize("C",slot,"replay",token,admission,policy)
    if s.sha(target)!=model or path!=f/"next_task":
        raise ValueError("next model")
    next_data=ob["next"]
    meta=h.read(path/"commit.json")
    run,words,_,q,sizes,_=inspect("C",raw,slot,path,tested if choice else parent,model,
                                 token,admission,parent if choice else tested)
    publication=dict(active=s.sha(f/"active.json"),checkpoint=s.sha(path/"checkpoint.json"),
                     committed=run["commit"],readback=s.sha(path/"cold.json"),actor="isolated-state",
                     files=int(sizes.size),model=model,exact_answer=s.digest(h.stamp(dict(words=words))),
                     quality=q.mean(0).tolist())
    if (
        active!=meta["active"] or any(next_data[k]!=v for k,v in active.items())
        or next_data["publication"]!=s.sha(f/"publication.json") or next_data["committed"]!=run["commit"]
        or next_data["files"]!=run["files"] or next_data["delivered"]!=len(words)
        or h.read(f/"publication.json")!=publication or active["checkpoint"]!=publication["checkpoint"]
        or h.read(path/"checkpoint.json")!=task_stream.zero(slot,model,token,admission)
        or meta["input"]!=ob["selection"]["consumption"]
    ):
        raise ValueError("publication")
    return dict(**details,replicated=fit["changes"],delivery=run)


def run(args):
    token,admission,exam,report,proof=args
    policy=s.approved(token)
    panel,book=adjudicate.signed_result(*args[:4])
    raw={k:cohorts.open_bank(s.DATA,s.OUT,k,admission) for k in ("A","B","C")}
    paths=dict(profile=policy,rust=h.read(s.RUST),admission=h.read(s.ADMISSION),
               examination=book,outcomes=panel,comparison_check=h.read(adjudicate.CROSS),
               rust_sha=s.sha(s.RUST))
    chain={}
    for slot in s.SLOTS:
        f=s.folder(slot)
        stages=[k for k in vc.ROLES if (f/(k+".json")).exists()]
        chain[slot]=dict(data={k:h.read(f/(k+".json")) for k in stages},
                         seals={k:(f/(k+".seal")).read_bytes().hex() for k in stages})
    proofs=dict(verifiers=h.read(s.OUT/"authority/verifiers.json"),chains=chain)
    verified=vc.validate(paths,proofs,token)
    notes={}
    reports={}
    for seed in s.PARENTS:
        grade,note=ev.table(seed,exam)
        if note!=panel["receipts"][seed]:
            raise ValueError("B receipt")
        for k,item in grade.items():
            if not np.array_equal(item["words"]==raw["B"]["labels"][:,[0,1,1]].reshape(-1),
                                  item["quality"][:,0]):
                raise ValueError("B task")
        origin=original(seed,token,admission,policy,raw["A"])
        notes[seed]=origin[0]
        for kind in ("S","W"):
            slot=seed+"_"+kind
            reports[slot]=inspect_branch(slot,chain[slot],verified[slot],origin,raw["C"],args,policy)
            print(slot,reports[slot]["selection"],reports[slot]["delivery"]["diagnostic"],flush=True)
    totals=dict(
        adopted=sum(r["selection"]=="Adopt" for r in reports.values()),
        retained=sum(r["selection"]=="NoUpdate" for r in reports.values()),
        signatures=sum(r["witness"]["signatures"] for r in reports.values()),
        negative=sum(r["controls"] for r in reports.values()),
        exact_replays=sum(r["exact_replays"] for r in reports.values()),
    )
    for phase,items in [("A",list(notes.values())),("C",[r["delivery"] for r in reports.values()])]:
        totals[phase]={k:sum(item[k] for item in items) for k in
                       ("requests","files","bytes","purchases","debit","ingress","failed","cpu","wall")}
        totals[phase]["reused"]=sum(r["reused"] for item in items for r in item["restores"].values())
    archive=h.save(s.OUT/"chains.json",proofs)
    obj=dict(profile=token,admission=admission,exam=exam,outcomes=report,verification=proof,
             chains=archive,verifier=s.sha(vc.__file__),code=s.sha(__file__),totals=totals,
             origins=notes,paths=reports)
    print(h.save(s.OUT/"verified.json",obj),archive,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pins",nargs=5)
    os.umask(0o077)
    run(p.parse_args().pins)
