"""Price from the previously sealed development records, then commit all schedules."""

import argparse
import os
from pathlib import Path

import numpy as np

import capacity
import feedback
import holdout as h
import recordings
import score


SLOTS=[str(s)+a for s in h.SEEDS for a in h.ARMS if a!="HO"]
HP=[s for s in SLOTS if s.endswith("HP")]
SCOPE={"D":"full","E":"full","S":"static"}
ASSIGN=619331
FAIL=619333
BOOT=619327


def identity(home,old):
    return dict(
        design=recordings.version(),seal=h.locked(home,old),
        dev=h.rg.sha(old/"tables.json"),boot=BOOT,assignment=ASSIGN,failure=FAIL,
        code={p.name:h.rg.sha(p) for p in [
            Path(__file__),Path(feedback.__file__),Path(capacity.__file__)
        ]},
    )


def fit(home,old,assets,out):
    if (out/"counts.json").exists() or (out/"policies.json").exists():
        raise ValueError("already observed the recheck cohort")
    bound=identity(home,old)
    protocol=bound["seal"]
    library=h.read(old/"tables.json")
    models=h.read(home/"models.json")["models"]
    if library["protocol"]!=protocol:
        raise ValueError("dev lineage")
    raw,info,_=h.rg.roster(assets/"check",assets/"validated",h.rg.c.GROUPS["dev"])
    if info!=h.read(h.PANEL)["split"]["dev"]:
        raise ValueError("different development media")
    base,note=score.load(old,"dev","base",protocol)
    if note["model"]!=h.read(h.REF)["gauge"] or note["archive"]!=library["inputs"]["base"]:
        raise ValueError("reference")
    d,z=feedback.possible(raw,base["draft"],h.reference(assets))
    if not np.array_equal(z,base["signal"]):
        raise ArithmeticError("signal replay")
    fitted={}
    for name in HP:
        actual,note=score.load(old,"dev",name,protocol)
        if note["model"]!=models[name] or note["archive"]!=library["inputs"][name]:
            raise ValueError("weights")
        fitted[name]=feedback.calibrate(base,actual,d,library["fitted"][name]["rule"])
    changes=np.bincount(base["root"]*4+d,minlength=16).reshape(4,4)
    if identity(home,old)!=bound:
        raise ValueError("inputs changed")
    return h.save(out/"prices.json",dict(
        bound=bound,fitted=fitted,observations=len(d),changes=changes.tolist(),
        signals=h.stamp(dict(changed=d,energy=z)),
    ))


def census(home,old,assets,out,media,price_id):
    if (
        h.rg.sha(out/"prices.json")!=price_id
        or h.read(out/"prices.json")["bound"]!=identity(home,old)
    ):
        raise ValueError("price identity")
    audio=[]
    video=[]
    for n in h.rg.c.GROUPS["final"]:
        for i in range(16):
            path=media/f"speaker{n:02d}"/f"batch{i:02d}.npz"
            with np.load(path,allow_pickle=False) as bank:
                if bank["version"].item()!=h.rg.x.code():
                    raise ValueError("decoder")
                mask=bank["good"]
                audio.append(bank["wav"][mask,:4])
                video.append(bank["frames"][mask,:4])
    a,v=np.concatenate(audio),np.concatenate(video)
    roots,draft=h.prefix(a,v,assets)
    return h.save(out/"counts.json",dict(
        prices=price_id,counts=np.bincount(roots,minlength=4).tolist(),
        prefix=h.stamp({"audio":a,"video":v}),draft=h.stamp({"root":roots,"draft":draft}),
    ))


def fixed(counts):
    if len(counts)!=4 or sum(counts[:2])!=sum(counts[2:]):
        raise ValueError("paired questions")
    mat=np.zeros((4,9),dtype=np.int64)
    mat[:2,0]=counts[:2]
    mat[2:,1]=counts[2:]
    return dict(counts=counts,budget=sum(counts)//2,histograms=[mat.tolist()],tickets=[2**32])


def price(book,kind):
    return (book["signals"],book[kind if kind!="S" else "E"])


def plans(home,old,out):
    data=h.read(out/"prices.json")
    identity_now=identity(home,old)
    directory=h.read(out/"counts.json")
    if (
        data["bound"]!=identity_now or set(data["fitted"])!=set(HP)
        or directory["prices"]!=h.rg.sha(out/"prices.json")
    ):
        raise ValueError("changed price set")
    counts=directory["counts"]
    result={}
    for name in HP:
        book=data["fitted"][name]
        result[name]={}
        for units in (2,3,4):
            trials={}
            for tag,scope in SCOPE.items():
                a,u=price(book,tag)
                record=capacity.solve(counts,np.asarray(a),np.asarray(u),units,scope)
                if (
                    record["budget"]*2!=sum(counts)*units or record["counts"]!=counts
                    or record["limits"]!=capacity.bound(record,a,u)
                    or record["scope"]!=scope
                ):
                    raise ArithmeticError("budget")
                trials[tag]=record
            result[name][str(units)]=trials
    release=dict(
        source=identity_now,prices=directory["prices"],prefix=h.rg.sha(out/"counts.json"),
        counts=counts,market=fixed(counts),heads=result,models=SLOTS,
    )
    return h.save(out/"policies.json",release)


def approved(home,old,out,token):
    record=h.read(out/"policies.json")
    if (
        h.rg.sha(out/"policies.json")!=token or record["source"]!=identity(home,old)
        or record["prices"]!=h.rg.sha(out/"prices.json")
        or record["prefix"]!=h.rg.sha(out/"counts.json")
        or record["counts"]!=h.read(out/"counts.json")["counts"]
        or record["market"]!=fixed(record["counts"]) or record["models"]!=SLOTS
    ):
        raise ValueError("lock")
    return record


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("fit","lock"))
    for field in ("home","old","assets","out","media"):
        p.add_argument(field,type=Path)
    p.add_argument("version",nargs="?")
    args=p.parse_args()
    os.umask(0o077)
    if args.op=="fit":
        print(fit(args.home,args.old,args.assets,args.out))
    else:
        print(census(args.home,args.old,args.assets,args.out,args.media,args.version),flush=True)
        print(plans(args.home,args.old,args.out))
