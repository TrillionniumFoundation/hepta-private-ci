"""Evaluate locked third-panel readouts and the separately priced joint policies."""

import argparse
import os
from pathlib import Path

import numpy as np

import capacity
import credit_lock as policy
import exposures
import holdout as h
import marginal
import outcome_table as risk
import recheck
import report
import settle
import third
import third_grade as assess


# Earlier pre-registered development panel, used only for the matched-action control.
SIGNALS={
    "changed":"f24d0c01315d22419942aa2ccc49429e30f63001396231a1acad0e8b9ad26729",
    "energy":"55492c766ab0f929032faec0514b4299d2ea9d6a2dc5624c129aab34fb1dd701",
}
DEV_MIX=65/298
MAIN=[("W",k) for k in ("B","S","T")]
FIXED=[("W2",k) for k in ("B","S2","T2")]
PAIRS={"market":MAIN+FIXED+[("S","B"),("T","S")],"2":[("D","S")],
       "3":[("D","S")],"4":[("D",k) for k in ("S","always_voice","always_text","dev_mix","fixed_mix")]
       +[("fixed_mix","dev_mix"),("dev_mix","S"),("fixed_mix","S")]}


def check_book(plan,book):
    for slot in exposures.SLOTS:
        if book["reviews"][slot]["signals"]!=SIGNALS:
            raise ValueError("development signals")
        prices=book["fitted"][slot]
        for k in (2,3,4):
            configs=plan["heads"][slot][str(k)]
            for key,scope in (("D","full"),("S","static")):
                r=configs[key]
                table=prices["D" if key=="D" else "E"]
                if (
                    r["counts"]!=plan["counts"] or r["scope"]!=scope
                    or 2*r["budget"]!=k*sum(plan["counts"])
                    or capacity.bound(r,prices["signals"],table)!=r["limits"]
                ):
                    raise ArithmeticError("price or scope")
            if k!=4 and any(configs["S"][f]!=configs["D"][f] for f in ("histograms","tickets")):
                raise ArithmeticError("expected shared rule")


def policies(base,actual,plan,slot):
    primary={key:settle.primary(base,x,{"allocation":plan["market"]}) for key,x in actual.items()}
    result={"market":primary}
    W=actual["W"]
    for tag,options in plan["heads"][slot].items():
        group={k:recheck.supplementary(base,W,c,k) for k,c in options.items()}
        if tag=="4":
            p=float((base["disagree"][base["root"]==0]&1).mean())
            for k,x in (("always_voice",0.),("always_text",1.),("dev_mix",DEV_MIX),("fixed_mix",p)):
                group[k]=recheck.supplementary(base,W,options["D"],"D",x)
        result[tag]=group
    return result


def attribution(raw,base,actual,primary):
    ids,state,mass=exposures.assignments(len(raw["labels"]))
    y=raw["labels"][ids//2,ids%2]
    ref=actual["B"]
    data=dict(request=ids,prob=mass,root=base["root"],signal=base["signal"],label=y,
              quality=ref["quality"][ids,state])
    keys=4*base["root"]+base["signal"]
    occupied=np.bincount(keys,minlength=16)
    if min(occupied)==0:
        raise ArithmeticError("report empty cells")
    words={}
    detail={}
    for k,x in actual.items():
        if (
            not np.array_equal(x["quality"][:,:,1:],ref["quality"][:,:,1:])
            or not np.array_equal(x["sizes"][:,:,1:],ref["sizes"][:,:,1:])
        ):
            raise ArithmeticError("other outputs changed")
        w=x["words"][ids,state]
        words[k]=w
        metrics,part,_=marginal.cells(data,w)
        value=np.bincount(keys,weights=primary[k].utility)/occupied
        stats=primary[k].stats.mean(0)
        if (
            abs(part["cell"].ravel()-value).max()>1e-13
            or abs(metrics["net"]-stats[10])>1e-12
            or abs(metrics["accuracy"]-stats[0])>1e-12
        ):
            raise ArithmeticError("different settlement")
        detail[k]=(metrics,part)
    result={}
    for left,right in PAIRS["market"]:
        before,after=detail[right],detail[left]
        x=marginal.decomposition(before[1],after[1])
        if abs(x["change"]-(after[0]["J"]-before[0]["J"]))>1e-13:
            raise ArithmeticError("payment")
        l,r=words[left],words[right]
        delta=(l==y).astype(int)-(r==y)
        result[left+"_minus_"+right]=dict(
            **x,changed=int((l!=r).sum()),corrected=int((delta==1).sum()),lost=int((delta==-1).sum()),
            weighted_changes=float(mass@(l!=r)),weighted_correct=float(mass@(delta==1)),
            weighted_lost=float(mass@(delta==-1)),
            by_prompt=(np.array(after[0]["by_prompt"])-before[0]["by_prompt"]).tolist(),
        )
    return result


def leave_one(a,b):
    k=len(a["rows"])
    w=1-np.eye(k,dtype=np.int64)
    def drop(x):
        return np.stack([risk.draw(x["rows"],m,w) for m in x["actor_mass"]]).mean(0)
    d=drop(a)-drop(b)
    return [float(d.min()),float(d.max())]


def summarize(base,batches,out):
    people=h.rg.c.GROUPS["final"]
    draws=risk.resamples(len(people),n=32768,seed=policy.BOOT)
    retained={"weights":draws}
    results={}
    for family,pairs in PAIRS.items():
        group=[part[family] for part in batches]
        fields=settle.CORE if family=="market" else settle.EXTRA
        grouped={k:report.pool(base,people,[part[k] for part in group],draws) for k in group[0]}
        stats={}
        ref=grouped[pairs[0][0]]
        for k,panel in grouped.items():
            if (
                panel["stats"].shape!=(len(batches),len(fields))
                or not np.array_equal(panel["rows"],ref["rows"])
            ):
                raise ValueError("pair identity")
            stats[k]=dict(J=float(panel["value"].mean()),J_seeds=panel["value"].tolist(),
                          metrics=panel["stats"].mean(0).tolist(),mean_U=float(panel["mean_U"].mean()))
            retained[family+"_"+k+"_actor_mass"]=panel["actor_mass"]
            retained[family+"_"+k+"_metrics"]=panel["stats"]
        d={}
        for left,right in pairs:
            a,b=grouped[left],grouped[right]
            d[left+"_minus_"+right]=dict(**report.contrast(a,b),drop_one=leave_one(a,b))
        if family=="4":
            if abs(d["D_minus_S"]["difference"]-sum(d[key]["difference"] for key in (
                "D_minus_fixed_mix","fixed_mix_minus_dev_mix","dev_mix_minus_S"
            )))>1e-14:
                raise ArithmeticError("feedback accounting")
        results[family]=dict(fields=fields,methods=stats,differences=d)
    retained["actor_count"]=ref["rows"]
    tests={k:results["market"]["differences"]["W_minus_"+k]["one_sided"]>0. for k in ("B","S","T")}
    tests.update(portfolio=tests["B"] and tests["S"],recursion=all(tests.values()))
    return results,tests,h.pack(out/"paired.npz",retained)


def run(home,old,out,metadata,media,prior,version):
    plan=policy.locked(home,old,out,version)
    book=h.read(out/"selection.json")
    check_book(plan,book)
    raw,info=third.roster(metadata,media,prior)
    if info!=h.read(assess.ADMISSION):
        raise ValueError("panel")
    receipts={}

    def read(name,model):
        data,note=assess.load(out,name,version)
        if note["model"]!=model:
            raise ValueError("model receipt")
        receipts[name]={k:note[k] for k in ("files","bytes","archive","elapsed","cpu","model")}
        return data

    base=read("base",h.read(h.REF)["gauge"])
    batches=[]
    detail={}
    for slot in exposures.SLOTS:
        actual={k:read(slot+"_"+k,plan["models"][slot][k]["model"]) for k in policy.MODES}
        group=policies(base,actual,plan,slot)
        detail[slot]=attribution(raw,base,actual,group["market"])
        batches.append(group)
    if set(receipts)!=set(assess.SCHEDULE) or plan!=policy.locked(home,old,out,version):
        raise ArithmeticError("receipts or policy")
    scores,tests,arrays=summarize(base,batches,out)
    for k,record in scores["market"]["differences"].items():
        if max(abs(detail[t][k]["change"]-d) for t,d in zip(
            exposures.SLOTS,record["seeds"],strict=True
        ))>1e-13:
            raise ArithmeticError("different risk")
    src=(__file__,policy.__file__,assess.__file__,report.__file__,settle.__file__,risk.__file__,
         recheck.__file__,marginal.__file__,third.__file__)
    result=dict(
        comparisons=scores,tests=tests,paired=arrays,policy=version,receipts=receipts,
        code={Path(p).name:h.rg.sha(Path(p)) for p in src},admission=h.rg.sha(assess.ADMISSION),
        files=sum(x["files"] for x in receipts.values()),bytes=sum(x["bytes"] for x in receipts.values()),
        changes=np.bincount(base["root"]*4+base["disagree"],minlength=16).reshape(4,4).tolist(),
        cells=np.bincount(base["root"]*4+base["signal"],minlength=16).reshape(4,4).tolist(),
        attribution=detail,draw_seed=policy.BOOT,draws=32768,
    )
    print(h.save(out/"scores.json",result),tests,result["files"],result["bytes"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("home","old","out","metadata","media","prior"):
        p.add_argument(field,type=Path)
    p.add_argument("version")
    os.umask(0o077)
    run(**vars(p.parse_args()))
