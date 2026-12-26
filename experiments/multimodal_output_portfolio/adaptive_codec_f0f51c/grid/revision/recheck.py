"""Frozen contrasts. The decision signal never replaces an evaluation stratum."""

import argparse
import os
from pathlib import Path

import numpy as np

import assess
import capacity
import grading
import holdout as h
import menu
import outcome_table as risk
import policy_lock as policy
import report
import settle


def supplementary(base,actual,plan,mode,forced=None):
    root,z=base["root"],base["disagree"] if mode=="D" else base["signal"]
    if plan in ("voice","base"):
        pi=np.zeros((4,len(menu.RULES)))
        pi[:,menu.DIRECT.index(4 if plan=="voice" else 0)]=1
    else:
        pi=capacity.marginal(plan)
        if np.bincount(root,minlength=4).tolist()!=plan["counts"]:
            raise ValueError("cohort")
    if forced is not None:
        if mode!="D" or not 0<=forced<=1:
            raise ValueError("probability")
        if pi[0,30]!=1 or np.count_nonzero(pi[0])!=1:
            raise ValueError("unexpected adaptation")
        # Reserve two in either case. Use no signal after first success.
        pi[0,:]=0
        pi[0,18]=forced
        pi[0,32]=1-forced
    seen=menu.SEEN
    revised=menu.SELECT.astype(bool)
    q=np.where(revised[None,:,settle.COLUMNS],actual["quality"][:,seen],base["quality"][:,seen])
    sizes=np.where(revised[None],actual["sizes"][:,seen],base["sizes"][:,seen])
    observations=menu.delivered(base["quality"][:,:,:4],actual["quality"][:,:,:4])
    if not np.array_equal(q[:,:,:4],observations[0]):
        raise ArithmeticError("quality composition")
    utility,stats=menu.settle(root,z,observations,pi)
    p=np.einsum("bj,zje->bze",pi,menu.PROB)
    d=p[root,z]
    # Collapse events with the same output but different amounts paid.
    keys=[(s,m) for s,m,_ in menu.EVENTS]
    content=sorted(set(keys))
    indices=[keys.index(x) for x in content]
    kernel=np.zeros((4,4,len(content)))
    for j,key in enumerate(keys):
        kernel[:,:,content.index(key)]+=p[:,:,j]*np.exp(menu.CASH[j]/32)
    check=(1-(kernel[root,z]*np.exp(-4*grading.gross(q[:,indices]))).sum(1))/4
    columns=np.column_stack((
        np.einsum("ie,iek->ik",d,q),stats[:,4:],(d*sizes.sum(2)).sum(1),
    ))
    if (
        not np.allclose(check,utility,rtol=0,atol=1e-13)
        or not np.allclose(columns[:,:4],stats[:,:4],rtol=0,atol=1e-13)
        or not np.allclose(columns[:,18],columns[:,15]/8,atol=1e-13,rtol=0)
        or not np.allclose(columns[:,19],columns[:,11:16].sum(1),rtol=0,atol=1e-13)
        or np.any(columns[:,19]>columns[:,20]+1e-13)
    ):
        raise ArithmeticError("joint payment or quality")
    return settle.Observed(utility,columns,kernel)


def check_book(data,plan):
    if plan["counts"]!=plan["market"]["counts"]:
        raise ArithmeticError("counts")
    for name in policy.HP:
        for units in (2,3,4):
            configs=plan["heads"][name][str(units)]
            for key,config in configs.items():
                a,u=policy.price(data["fitted"][name],key)
                if (
                    config["counts"]!=plan["counts"] or config["scope"]!=policy.SCOPE[key]
                    or 2*config["budget"]!=sum(plan["counts"])*units
                    or capacity.bound(config,a,u)!=config["limits"]
                ):
                    raise ArithmeticError("different certificate")


def policies(base,actual,plan,seed,book):
    name=str(seed)+"HP"
    result={"market":{
        arm:settle.primary(base,table,{"allocation":plan["market"]})
        for arm,table in actual.items()
    }}
    hp=actual["HP"]
    for tag,options in plan["heads"][name].items():
        group={k:supplementary(base,hp,c,k) for k,c in options.items()}
        group["voice"]=supplementary(base,hp,"voice","S")
        if tag=="4":
            r=base["root"]==0
            counts=book["changes"][0]
            train=(counts[1]+counts[3])/sum(counts)
            observed=float((base["disagree"][r]&1).mean())
            if train!=65/298:
                raise ValueError("calibration frequency")
            for k,x in (("always_voice",0),("always_text",1),("dev_mix",train),("fixed_mix",observed)):
                group[k]=(
                    supplementary(base,hp,options["D"],"D",x) if seed!=131 else group["D"]
                )
        result[tag]=group
    return result


def summarize(base,batches,out):
    people=h.rg.c.GROUPS["final"]
    draws=risk.resamples(len(people),n=32768,seed=policy.BOOT)
    retained={"weights":draws}
    results={}
    for family in ("market","2","3","4"):
        group=[part[family] for part in batches]
        fields=settle.CORE if family=="market" else settle.EXTRA
        anchor="HP" if family=="market" else "D"
        grouped={
            k:report.pool(base,people,[part[k] for part in group],draws) for k in group[0]
        }
        stats={}
        ref=grouped[anchor]
        for k,panel in grouped.items():
            if (
                panel["stats"].shape!=(len(batches),len(fields))
                or not np.array_equal(panel["rows"],ref["rows"])
            ):
                raise ValueError("pair identity")
            stats[k]=dict(
                J=float(panel["value"].mean()),J_seeds=panel["value"].tolist(),
                metrics=panel["stats"].mean(0).tolist(),mean_U=float(panel["mean_U"].mean()),
            )
            retained[family+"_"+k+"_actor_mass"]=panel["actor_mass"]
            retained[family+"_"+k+"_metrics"]=panel["stats"]
        contrasts={k:report.contrast(ref,t) for k,t in grouped.items() if k!=anchor}
        if family=="4":
            for left,right in (("dev_mix","S"),("fixed_mix","dev_mix"),("fixed_mix","S")):
                contrasts[left+"_minus_"+right]=report.contrast(grouped[left],grouped[right])
            total=contrasts["S"]["difference"]
            parts=sum(contrasts[k]["difference"] for k in ("fixed_mix","fixed_mix_minus_dev_mix","dev_mix_minus_S"))
            if abs(total-parts)>1e-14:
                raise ArithmeticError("attribution")
        results[family]=dict(fields=fields,anchor=anchor,methods=stats,differences=contrasts)
    retained["actor_count"]=ref["rows"]
    tests={
        label:results[family]["differences"][key]["one_sided"]>0.
        for family,label,key in (
            ("market","HS","HS"),("market","FP","FP"),("market","RP","RP"),
            ("3","S","S"),("3","E","E"),
        )
    }
    tests.update(training=tests["HS"],evolution=tests["FP"] and tests["RP"],
                 feedback=tests["S"] and tests["E"])
    return results,tests,h.pack(out/"paired.npz",retained)


def run(home,old,out,version):
    plan=policy.approved(home,old,out,version)
    book=h.read(out/"prices.json")
    check_book(book,plan)
    receipt={}
    models=h.read(home/"models.json")["models"]

    def read(name):
        data,note=assess.load(out,name,version)
        if note["model"]!=(h.read(h.REF)["gauge"] if name=="base" else models[name]):
            raise ArithmeticError("model digest")
        receipt[name]={k:note[k] for k in ("files","bytes","archive","elapsed","cpu")}
        return data

    base=read("base")
    batches=[]
    for seed in h.SEEDS:
        actual={k:read(str(seed)+k) for k in ("HP","HS","FP","RP")}
        batches.append(policies(base,actual,plan,seed,book))
    if set(receipt)!=set(assess.SCHEDULE):
        raise ValueError("support")
    scores,tests,arrays=summarize(base,batches,out)
    names=[__file__,policy.__file__,assess.__file__,report.__file__,settle.__file__,risk.__file__]
    result=dict(
        comparisons=scores,tests=tests,paired=arrays,policy=version,receipts=receipt,
        code={Path(p).name:h.rg.sha(Path(p)) for p in names},admission=h.rg.sha(assess.ADMISSION),
        files=sum(x["files"] for x in receipt.values()),bytes=sum(x["bytes"] for x in receipt.values()),
        changes=np.bincount(base["root"]*4+base["disagree"],minlength=16).reshape(4,4).tolist(),
        draw_seed=policy.BOOT,draws=32768,
    )
    print(h.save(out/"scores.json",result),tests,result["files"],result["bytes"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for field in ("home","old","out"):
        p.add_argument(field,type=Path)
    p.add_argument("version")
    os.umask(0o077)
    run(**vars(p.parse_args()))
