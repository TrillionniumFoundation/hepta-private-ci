"""Seal all candidates and grade only after the examination set is fixed."""

import argparse
import os
import time

import numpy as np

import cohorts
import exposures
import fit_words
import grading
import holdout as h
import marginal
import outcome_table as risk
import packet
import receiver
import score_rows
import study as s


KEYS=("B","S","W")
PAIRS=(("S","B"),("W","B"),("W","S"))
BOOK=s.OUT/"examination.json"
REPORT=s.OUT/"outcomes.json"


def inventory(token,admission):
    policy=s.approved(token)
    if s.sha(s.ADMISSION)!=admission:
        raise ValueError("admission identity")
    rows={}
    totals=dict(cpu_ns=0,elapsed_ns=0,steps=0)
    for name in s.SLOTS:
        seed,kind=s.role(name)
        f=s.folder(name)
        mark=s.confirm(name,"training",token,policy,audit=True)
        train=h.read(f/"training.json")
        fit=h.read(f/"fit.json")
        current=h.read(f/"request.json")
        parent=receiver.load(s.parent_path(seed),policy["parents"][seed])
        loaded=receiver.load(s.model_path(name,True),train["model"])
        if (
            not all(x["eligible"] for x in fit["solves"]) or train["fit"]!=s.sha(f/"fit.json")
            or fit["model"]!=train["model"] or fit["profile"]!=token or fit["admission"]!=admission
            or fit["parent"]!=policy["parents"][seed] or current["model"]!=fit["parent"]
            or fit["changes"]!=fit_words.differences(parent,loaded)
            or current["components"]!=s.components(parent,fit["parent"])
            or train["components"]!=s.components(loaded,fit["model"])
            or train["snapshot"]!=h.read(f/"dataset.json")["snapshot"]
            or mark["awaiting"]!="evaluation" or mark["chosen"] is not None
        ):
            raise ValueError("trained model binding")
        for key in totals:
            totals[key]+=fit[key]
        if seed not in rows:
            rows[seed]={"B":dict(model=fit["parent"],dataset=fit["data"],origin=current["completed"])}
        elif rows[seed]["B"]!=dict(model=fit["parent"],dataset=fit["data"],origin=current["completed"]):
            raise ValueError("unpaired experiences")
        rows[seed][kind]=dict(
            model=fit["model"],candidate=mark["candidate"],training=s.sha(f/"training.json"),
            commit=mark["head"],scope=mark["scope"],fit=train["fit"],steps=fit["steps"],
            changes=fit["changes"],cpu_ns=fit["cpu_ns"],elapsed_ns=fit["elapsed_ns"],
            solution_bounds=[x["upper"] for x in fit["solves"]],
        )
    return dict(profile=token,admission=admission,rows=rows,training=totals,owner="isolated")


def release(token,admission):
    if REPORT.exists() or (s.OUT/"evaluated").exists():
        raise FileExistsError("already graded")
    info=inventory(token,admission)
    print(h.save(BOOK,info),info["training"],flush=True)


def sealed(token,admission,exam):
    if s.sha(BOOK)!=exam or h.read(BOOK)!=inventory(token,admission):
        raise ValueError("different examination")
    return h.read(BOOK)


def measure(raw,path,key):
    # No trainer code constructs or alters these predictions.
    z=receiver.load(path,key)
    norm=h.reference(s.ASSETS)[1]
    req,seen,prob=exposures.assignments(len(raw["labels"]))
    q=np.empty((len(req),len(grading.FIELDS)))
    sizes=np.empty((len(req),4),dtype=np.int64)
    words=np.empty(len(req),dtype=np.int64)
    for code in (0,1):
        ids=np.flatnonzero(seen==code)
        for u in range(0,len(ids),32):
            take=ids[u:u+32]
            i=req[take]
            view=score_rows.evidence(raw,i//2,i%2,code)
            ans=receiver.forward(z,"H",norm,view)
            real,sizes[take]=packet.recover(i%2,packet.render(view,ans))
            if not np.array_equal(real.word,ans.logits.argmax(1)):
                raise ArithmeticError("answer recovery")
            words[take]=real.word
            q[take]=grading.scores(real,grading.Future.from_bank(raw,i//2,i%2))
    if (
        not np.isfinite(q).all() or (sizes<=0).any()
        or not np.array_equal(q[:,0],words==raw["labels"][req//2,req%2])
        or not np.array_equal(np.bincount(req,weights=prob),np.ones(2*len(raw["labels"])))
    ):
        raise ArithmeticError("evidence")
    return dict(quality=q,sizes=sizes,words=words)


def grade(seed,token,admission,exam):
    start=time.perf_counter()
    cpu=time.process_time()
    x=sealed(token,admission,exam)["rows"][seed]
    raw=cohorts.open_bank(s.DATA,s.OUT,"B",admission)
    bank=s.OUT/"evaluated"/seed
    if (bank/"evidence.json").exists():
        raise FileExistsError("existing grade")
    record={}
    base=None
    for key in KEYS:
        path=s.parent_path(seed) if key=="B" else s.model_path(seed+"_"+key,True)
        actual=measure(raw,path,x[key]["model"])
        if base is None:
            base=actual
        elif (
            not np.array_equal(base["quality"][:,1:],actual["quality"][:,1:])
            or not np.array_equal(base["sizes"][:,1:],actual["sizes"][:,1:])
        ):
            raise ArithmeticError("other channels changed")
        archive=h.pack(bank/(key+".npz"),actual)
        record[key]=dict(
            model=x[key]["model"],archive=archive,fields=h.stamp(actual),
            files=actual["sizes"].size,bytes=int(actual["sizes"].sum()),
        )
    if sealed(token,admission,exam)["rows"][seed]!=x:
        raise ValueError("different readout")
    info=dict(
        source=exam,seed=seed,results=record,elapsed=time.perf_counter()-start,
        cpu=time.process_time()-cpu,
    )
    print(h.save(bank/"evidence.json",info),seed,info["cpu"],flush=True)


def table(seed,exam):
    folder=s.OUT/"evaluated"/seed
    r=h.read(folder/"evidence.json")
    if r["seed"]!=seed or r["source"]!=exam or s.sha(BOOK)!=exam:
        raise ValueError("grading evidence")
    models=h.read(BOOK)["rows"][seed]
    data={}
    for k in KEYS:
        meta=r["results"][k]
        x=h.bundle(folder/(k+".npz"),meta["archive"])
        if (
            h.stamp(x)!=meta["fields"] or meta["model"]!=models[k]["model"]
            or x["sizes"].size!=meta["files"] or int(x["sizes"].sum())!=meta["bytes"]
        ):
            raise ValueError("file identity")
        data[k]=x
    return data,r


def dataset(admission):
    raw=cohorts.open_bank(s.DATA,s.OUT,"B",admission)
    base=h.group(raw,s.ASSETS)
    req,seen,prob=exposures.assignments(len(raw["labels"]))
    base.update(request=req,seen=seen,prob=prob,label=raw["labels"][req//2,req%2])
    return base


def sample(base,actual,weights):
    people=h.rg.c.GROUPS["final"]
    data={**base,**actual}
    metrics,parts,_=marginal.cells(data,data["words"])
    req,prob=base["request"],base["prob"]
    net=grading.gross(actual["quality"])-(req%2)/128
    count=len(base["root"])
    u=np.bincount(req,weights=prob*(-np.expm1(-4*net)/4))
    n,a=risk.aggregate(base["actor"],base["root"],base["signal"],u,people)
    J=float(risk.risk(n.sum(0),a.sum(0)))
    if abs(metrics["J"]-J)>2e-14 or abs(metrics["net"]-prob@net/count)>2e-14:
        raise ArithmeticError("file utility")
    stat=dict(**metrics,quality=(prob@actual["quality"][:,:4]/count).tolist(),
              avg_bytes=float(prob@actual["sizes"].sum(1)/count),avg_paid=.5)
    return stat,parts,risk.draw(n,a,weights)


def report(token,admission,exam):
    book=sealed(token,admission,exam)
    base=dataset(admission)
    people=h.rg.c.GROUPS["final"]
    weights=np.vstack([risk.resamples(len(people),32768,s.BOOT),1-np.eye(len(people),dtype=int)])
    notes={}
    totals=dict(files=0,bytes=0,cpu=0.,wall=0.)
    results={}
    for seed in s.PARENTS:
        group,info=table(seed,exam)
        notes[seed]=info
        totals["cpu"]+=info["cpu"]
        totals["wall"]+=info["elapsed"]
        methods={}
        values={}
        samples={}
        for k,x in group.items():
            methods[k],values[k],samples[k]=sample(base,x,weights)
            totals["files"]+=info["results"][k]["files"]
            totals["bytes"]+=info["results"][k]["bytes"]
        diffs={}
        for a,b in PAIRS:
            dist=samples[a]-samples[b]
            boots=dist[:32768]
            low,lo,hi=np.quantile(boots,[s.LEVEL,.025,.975],method="linear")
            delta=methods[a]["J"]-methods[b]["J"]
            parts=marginal.decomposition(values[b],values[a])
            diff=group[a]["words"]!=group[b]["words"]
            if abs(delta-parts["change"])>1e-13:
                raise ArithmeticError("curvature")
            diffs[a+"_"+b]=dict(
                change=delta,lower=float(low),interval=[float(lo),float(hi)],
                deletion=[float(dist[32768:].min()),float(dist[32768:].max())],
                different=int(diff.sum()),weighted=float(diff@base["prob"]),curvature=parts,
            )
        results[seed]=dict(methods=methods,pairs=diffs)
    if book!=sealed(token,admission,exam):
        raise ValueError("exam version")
    payload=dict(exam=exam,results=results,receipts=notes,totals=totals,
                 draw=s.BOOT,repetitions=32768,level=s.LEVEL,source=s.sha(__file__))
    print(h.save(REPORT,payload),totals,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("release","grade","report"))
    p.add_argument("token")
    p.add_argument("admission")
    p.add_argument("exam",nargs="?")
    p.add_argument("seed",nargs="?",choices=s.PARENTS)
    a=p.parse_args()
    os.umask(0o077)
    if a.op=="release":
        release(a.token,a.admission)
    elif a.op=="grade":
        grade(a.seed,a.token,a.admission,a.exam)
    else:
        report(a.token,a.admission,a.exam)
