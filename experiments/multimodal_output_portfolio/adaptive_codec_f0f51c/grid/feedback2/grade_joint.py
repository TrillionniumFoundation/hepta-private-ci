"""File-based evaluation of the locked fifth-panel policies."""

import argparse
import os
import time

import numpy as np

import feedback
import fit_policy as fp
import holdout as h
import hull
import menu
import outcome_table as risk
import panel
import score
import study as s


OUT=fp.OUT/"estimated"
REPORT=fp.OUT/"estimates.json"
SOURCES=("reference",*fp.PARENTS)
MODES=hull.MODES
LEVEL=.05/3


def confirm(version,proof):
    lock=fp.read(version)
    if h.rg.sha(fp.OUT/"support.json")!=proof or h.read(fp.OUT/"support.json")["version"]!=version:
        raise ValueError("proof")
    return lock


def generate(version,proof,admission,seed):
    start=time.perf_counter()
    cpu=time.process_time()
    lock=confirm(version,proof)
    raw=panel.verified(admission)
    n=2*len(raw["labels"])
    if seed=="reference":
        data=score.copies(raw,s.ASSETS)
        features=fp.prefix(raw["audio"][:,:4],raw["video"][:,:4])
        d,z=feedback.possible(raw,data["draft"],h.reference(s.ASSETS))
        if (not np.array_equal(data["root"],features["root"])
            or not np.array_equal(data["draft"],features["draft"])
            or not np.array_equal(data["signal"],z)):
            raise ValueError("prefix or signal")
        data.update(band=fp.bands(features,lock["dev"]["thresholds"]),disagree=d)
        model=h.read(h.REF)["gauge"]
    elif seed in fp.PARENTS:
        model=lock["pins"]["models"][seed]
        data=score.grade(raw,s.ASSETS,s.model_path(fp.MODEL[seed],True),model,"H")
        if not np.array_equal(data["quality"][:,:,0],data["words"]==raw["labels"].reshape(-1,1)):
            raise ValueError("decoded words")
    else:
        raise ValueError("arm")
    sizes=data["sizes"]
    if sizes.shape!=(n,4,4) or (sizes<=0).any() or lock!=confirm(version,proof):
        raise ValueError("file counts")
    info=dict(source=s.sha(__file__),seed=seed,pricing=version,support=proof,admission=admission,
              files=int(sizes.size),bytes=int(sizes.sum()),fields=h.stamp(data),
              archive=h.pack(OUT/(seed+".npz"),data),model=model,
              cpu=time.process_time()-cpu,wall=time.perf_counter()-start)
    print(h.save(OUT/(seed+".json"),info),seed,info["files"],info["cpu"],flush=True)


def load(seed,version,proof,admission):
    record=h.read(OUT/(seed+".json"))
    data=h.bundle(OUT/(seed+".npz"),record["archive"])
    if (
        record["seed"]!=seed or record["pricing"]!=version or record["admission"]!=admission
        or record["support"]!=proof or record["source"]!=s.sha(__file__)
        or h.stamp(data)!=record["fields"] or data["sizes"].size!=record["files"]
        or int(data["sizes"].sum())!=record["bytes"] or s.sha(panel.CERT)!=admission
    ):
        raise ValueError("outcome record")
    return data,record


def event_weights(base,policy):
    n=len(base["root"])
    result=np.zeros((n,len(menu.EVENTS)),dtype=np.int64)
    reserve=np.zeros(n,dtype=np.int64)
    for b,plan in enumerate(policy):
        if sum(t["tickets"] for t in plan["support"])!=hull.TOTAL:
            raise ArithmeticError("ticket")
        for item in plan["support"]:
            for t,rule in enumerate(item["actions"]):
                ids=np.flatnonzero((base["band"]==t)&(base["root"]==b))
                held=int(rule[1]).bit_count() if not rule[0] else 1+int(any(rule[1:]))
                reserve[ids]+=held*item["tickets"]
                f=rule[0] or 1
                z=base["signal"][ids]
                d=base["disagree"][ids]
                idx=((z&f)!=0).astype(int)+2*((d&f)!=0).astype(int)
                for g in range(4):
                    use=ids[idx==g]
                    for m,e in hull.weights(rule,(g&1)*f,(g//2)*f):
                        if e[2]+e[1].bit_count()>held:
                            raise ArithmeticError("individual budget")
                        result[use,menu.EVENTS.index(e)]+=m*item["tickets"]
    if not np.all(result.sum(1)==64*hull.TOTAL) or (reserve>2*hull.TOTAL).any():
        raise ArithmeticError("probabilities")
    return result/(64*hull.TOTAL),reserve/hull.TOTAL


def risks(base,estimate,multi):
    rows,total=risk.aggregate(base["actor"],base["root"],base["signal"],estimate,panel.PEOPLE)
    return risk.draw(rows,total,multi)


def estimates(base,test,policies,multi):
    q,r,v=menu.delivered(base["quality"][:,:,:4],test["quality"][:,:,:4])
    out={}
    draws={}
    stats={}
    for key,policy in policies.items():
        tickets,reserve=event_weights(base,policy)
        u=(tickets*v).sum(1)
        quality=np.einsum("nj,njk->nk",tickets,q)
        net=(tickets*r).sum(1)
        p=tickets.mean(0)
        paid=tickets@menu.CASH
        if np.any(paid>reserve+1e-13):
            raise ArithmeticError("budget")
        y=risks(base,u,multi)
        draws[key]=y
        out[key]=dict(J=float(y[0]),quality=quality.mean(0).tolist(),net=float(net.mean()),
                      held=float(reserve.mean()),paid=float(paid.mean()),truth=float(u.mean()),
                      edits=(p@menu.SELECT).tolist(),buys=float(p@menu.ATTEMPT),
                      twice=float(p@(menu.ATTEMPT==2)),failed=float(p@menu.FAIL),
                      early_success=float(sum(p[i] for i,(j,k,a) in enumerate(menu.EVENTS)
                                              if a==1 and j and not k)))
        stats[key]=np.asarray([out[key]["J"],*out[key]["quality"],out[key]["net"],
                               out[key]["paid"],out[key]["buys"],*out[key]["edits"]])
    return out,draws,stats


def report(version,proof,admission):
    lock=confirm(version,proof)
    base,reference=load("reference",version,proof,admission)
    people=len(panel.PEOPLE)
    multi=np.vstack([np.ones(people,dtype=int),risk.resamples(people,32768,fp.BOOT),
                     1-np.eye(people,dtype=int)])
    results={}
    references={"reference":reference}
    draws=[]
    stats=[]
    for seed in fp.PARENTS:
        data,receipt=load(seed,version,proof,admission)
        if receipt["model"]!=lock["pins"]["models"][seed]:
            raise ValueError("model")
        row,dist,stat=estimates(base,data,lock["rows"][seed]["policies"],multi)
        results[seed]=row
        draws.append(dist)
        stats.append(stat)
        references[seed]=receipt
    values={k:np.mean([item[k] for item in draws],axis=0) for k in MODES}
    means={k:np.mean([item[k] for item in stats],axis=0).tolist() for k in MODES}
    contrasts={}
    for k in ("S","D","E"):
        v=values["J2"]-values[k]
        lower,lo,hi=np.quantile(v[1:32769],[LEVEL,.025,.975],method="linear")
        contrasts[k]=dict(delta=float(v[0]),interval=[float(lo),float(hi)],lower=float(lower),
                          deleted=[float(v[32769:].min()),float(v[32769:].max())],
                          passed=bool(lower>0),seeds=[float(t["J2"][0]-t[k][0]) for t in draws])
    totals={k:sum(x[k] for x in references.values()) for k in ("cpu","wall","files","bytes")}
    summary=dict(pricing=version,support=proof,admission=admission,source=s.sha(__file__),
                 references=references,requests=len(base["root"]),boot=fp.BOOT,level=LEVEL,
                 draws=32768,totals=totals,values=results,contrasts=contrasts,means=means,
                 fields=["J","word","still","audio","video","net","paid","buys",
                         "edit_word","edit_still","edit_audio","edit_video"],
                 bins=np.bincount(4*base["root"]+base["band"],minlength=16).reshape(4,4).tolist())
    print(h.save(REPORT,summary),totals,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("generate","report"))
    p.add_argument("pricing")
    p.add_argument("proof")
    p.add_argument("admission")
    p.add_argument("seed",choices=SOURCES,nargs="?")
    x=p.parse_args()
    os.umask(0o077)
    if x.mode=="generate":
        generate(x.pricing,x.proof,x.admission,x.seed)
    else:
        report(x.pricing,x.proof,x.admission)
