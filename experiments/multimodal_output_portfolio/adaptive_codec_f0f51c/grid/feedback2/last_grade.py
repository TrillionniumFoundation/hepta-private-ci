"""Last GRID evaluation. Calibrate on different recordings and score each rotation separately."""

import argparse
import os
import time

import numpy as np

import feedback
import fit_policy as fp
import grade_joint as grade
import holdout as h
import last_capture as rp
import last_fit as fit
import menu
import outcome_table as risk
import score
import study as s


OUT=rp.OUT/"graded"
REPORT=rp.OUT/"outcomes.json"
PRIMARY="D-S"
SIDE=("D-flat_D","S-flat_S","in_D-out_D","in_S-out_S","out_D-out_S","in_D-in_S")


def generate(version,admission,seed):
    start=time.perf_counter()
    cpu=time.process_time()
    _,lock=fit.sealed(version)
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
    if sizes.shape!=(n,4,4) or (sizes<=0).any() or lock!=fit.sealed(version)[1]:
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


def rotation(base,arm,deleted,multi):
    people=np.array([rp.PEOPLE.index(v) for v in base["actor"]])
    if set(people)!=set(range(12)):
        raise ValueError("test speaker")
    _,_,reward=menu.delivered(base["quality"][:,:,:4],arm["quality"][:,:,:4])
    ids=np.arange(len(people))
    draws={}
    outcomes={}
    for name in fit.KINDS:
        values=[]
        for j in range(12):
            policy=deleted[str(j)]["policies"][name]
            tickets,_=grade.event_weights(base,policy)
            values.append((tickets*reward).sum(1))
        # Each controller appears exactly once per rotation, serving one test person.
        matrix=np.array(values)
        result=[]
        for k in range(12):
            chosen=matrix[(people+k)%12,ids]
            result.append(grade.risks(base,chosen,multi))
        draws["out_"+name]=result[0]
        draws["in_"+name]=np.mean(result[1:],axis=0)
        outcomes[name]=[float(x[0]) for x in result]
    return draws,outcomes


def contrast(draws,name):
    x,y=name.split("-")
    delta=np.stack([row[x]-row[y] for row in draws])
    v=delta.mean(0)
    if v.shape!=(32781,) or not np.all(np.isfinite(v)):
        raise ArithmeticError("draw")
    q=np.quantile(v[1:32769],[.05,.05/3,.025,.975],method="linear")
    row=dict(delta=float(v[0]),interval=q[2:].tolist(),seeds=delta[:,0].tolist(),
             deleted=[float(v[32769:].min()),float(v[32769:].max())])
    if name==PRIMARY:
        row.update(passed=bool(q[0]>0),lower=float(q[0]),stricter=float(q[1]))
    return row


def report(version,admission):
    shared,lock=fit.sealed(version)
    bundle=h.read(fit.LOCK)
    base,reference=load("reference",version,admission)
    if reference["model"]!=h.read(h.REF)["gauge"]:
        raise ValueError("reference")
    multi=np.vstack([np.ones(12,dtype=int),risk.resamples(12,32768,fit.BOOT),
                     1-np.eye(12,dtype=int)])
    results={}
    rotated={}
    references={"reference":reference}
    draws=[]
    stats=[]
    for seed in fp.PARENTS:
        data,receipt=load(seed,version,admission)
        if receipt["model"]!=lock["pins"]["models"][seed]:
            raise ValueError("model")
        policies=shared[seed]|bundle["rows"][seed]["shared"]["linear"]
        row,dist,stat=grade.estimates(base,data,policies,multi)
        if not all(np.array_equal(dist[k],dist["flat_"+k]) for k in fit.KINDS):
            raise ArithmeticError("flat deployment differs")
        extra,rotated[seed]=rotation(base,data,bundle["rows"][seed]["delete"],multi)
        results[seed]=row
        draws.append(dist|extra)
        stats.append(stat)
        references[seed]=receipt
    if s.sha(fit.LOCK)!=version:
        raise ValueError("final lock")
    means={k:np.mean([item[k] for item in stats],axis=0).tolist() for k in stats[0]}
    totals={k:sum(x[k] for x in references.values()) for k in ("cpu","wall","files","bytes")}
    summary=dict(plans=version,admission=admission,source=s.sha(__file__),fit=s.sha(fit.__file__),
                 references=references,requests=len(base["root"]),boot=fit.BOOT,level=.05,
                 draws=32768,totals=totals,values=results,contrasts={PRIMARY:contrast(draws,PRIMARY)},
                 diagnostics={k:contrast(draws,k) for k in SIDE},means=means,rotations=rotated,
                 rotation_mean={k:float(np.mean([row[k][0] for row in draws])) for k in extra},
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
        print(len(fit.sealed(x.version)[0]),fit.KINDS,fit.BOOT)
    else:
        report(x.version,x.admission)
