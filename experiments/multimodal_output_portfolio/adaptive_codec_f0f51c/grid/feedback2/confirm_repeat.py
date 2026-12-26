"""Prospective repeat of sealed feedback rules on distinct recordings."""

import argparse
import os
import time

import numpy as np

import feedback
import fit_policy as fp
import grade_joint as grade
import guard
import holdout as h
import outcome_table as risk
import repeat_panel as rp
import score
import study as s


OUT=rp.OUT/"graded"
REPORT=rp.OUT/"outcomes.json"
PRIMARY=(("D","S"),("G","J2"),("G","D"))
DIAGNOSTIC=(("E","S"),("initial_D","initial_S"),("initial_J2","initial_D"),
            *((name,"initial_"+name) for name in ("D","J2","E","S")))
METHODS=tuple(sorted(set(key for pair in PRIMARY+DIAGNOSTIC for key in pair)))
BOOT=815081
LEVEL=.05/3


def verify(version):
    policies,lock=guard.sealed(version)
    inputs=h.read(guard.LOCK)["inputs"]
    if inputs["bootstrap"]!=BOOT or inputs["level"]!=LEVEL or rp.PEOPLE!=grade.panel.PEOPLE:
        raise ArithmeticError("design")
    for row in policies.values():
        if sorted(row)!=list(METHODS) or any(
            a["support"]!=b["support"] for a,b in zip(row["G"],row["D"],strict=True)
        ):
            raise ArithmeticError("fixed identical actions")
    return policies,lock


def generate(version,admission,seed):
    start=time.perf_counter()
    cpu=time.process_time()
    _,lock=verify(version)
    raw=rp.verified(admission)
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
    if sizes.shape!=(n,4,4) or (sizes<=0).any() or lock!=verify(version)[1]:
        raise ValueError("file counts")
    info=dict(source=s.sha(__file__),seed=seed,plans=version,admission=admission,
              files=int(sizes.size),bytes=int(sizes.sum()),fields=h.stamp(data),
              archive=h.pack(OUT/(seed+".npz"),data),model=model,
              cpu=time.process_time()-cpu,wall=time.perf_counter()-start)
    print(h.save(OUT/(seed+".json"),info),seed,info["files"],info["cpu"],flush=True)


def load(seed,version,admission):
    record=h.read(OUT/(seed+".json"))
    data=h.bundle(OUT/(seed+".npz"),record["archive"])
    if (
        record["seed"]!=seed or record["plans"]!=version or record["admission"]!=admission
        or record["source"]!=s.sha(__file__)
        or h.stamp(data)!=record["fields"] or data["sizes"].size!=record["files"]
        or int(data["sizes"].sum())!=record["bytes"] or s.sha(rp.CERT)!=admission
    ):
        raise ValueError("outcome record")
    return data,record


def summarize(values,draws,first,second):
    v=values[first]-values[second]
    if v.shape!=(32781,) or not np.all(np.isfinite(v)):
        raise ArithmeticError("bootstrap shape")
    lower,lo,hi=np.quantile(v[1:32769],[LEVEL,.025,.975],method="linear")
    row=dict(delta=float(v[0]),interval=[float(lo),float(hi)],
             deleted=[float(v[32769:].min()),float(v[32769:].max())],
             seeds=[float(t[first][0]-t[second][0]) for t in draws])
    if (first,second) in PRIMARY:
        row.update(passed=bool(lower>0),lower=float(lower))
    return row


def report(version,admission):
    policies,lock=verify(version)
    base,reference=load("reference",version,admission)
    if reference["model"]!=h.read(h.REF)["gauge"]:
        raise ValueError("reference version")
    multi=np.vstack([np.ones(12,dtype=int),risk.resamples(12,32768,BOOT),1-np.eye(12,dtype=int)])
    results={}
    references={"reference":reference}
    draws=[]
    stats=[]
    for seed in fp.PARENTS:
        data,receipt=load(seed,version,admission)
        if receipt["model"]!=lock["pins"]["models"][seed]:
            raise ValueError("model")
        row,dist,stat=grade.estimates(base,data,policies[seed],multi)
        if not np.array_equal(dist["G"],dist["D"]):
            raise ArithmeticError("identical policies")
        results[seed]=row
        draws.append(dist)
        stats.append(stat)
        references[seed]=receipt
    values={k:np.mean([item[k] for item in draws],axis=0) for k in METHODS}
    means={k:np.mean([item[k] for item in stats],axis=0).tolist() for k in METHODS}
    totals={k:sum(x[k] for x in references.values()) for k in ("cpu","wall","files","bytes")}
    contrasts=lambda pairs:{a+"-"+b:summarize(values,draws,a,b) for a,b in pairs}
    summary=dict(plans=version,admission=admission,source=s.sha(__file__),guard=s.sha(guard.__file__),
                 references=references,requests=len(base["root"]),boot=BOOT,level=LEVEL,
                 draws=32768,totals=totals,values=results,contrasts=contrasts(PRIMARY),means=means,
                 diagnostics=contrasts(DIAGNOSTIC),
                 fields=["J","word","still","audio","video","net","paid","buys",
                         "edit_word","edit_still","edit_audio","edit_video"],
                 bins=np.bincount(4*base["root"]+base["band"],minlength=16).reshape(4,4).tolist())
    print(h.save(REPORT,summary),totals,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("generate","report","verify"))
    p.add_argument("version")
    p.add_argument("admission",nargs="?")
    p.add_argument("seed",choices=grade.SOURCES,nargs="?")
    x=p.parse_args()
    os.umask(0o077)
    if x.mode=="generate":
        generate(x.version,x.admission,x.seed)
    elif x.mode=="verify":
        print(len(verify(x.version)[0]),METHODS)
    else:
        report(x.version,x.admission)
