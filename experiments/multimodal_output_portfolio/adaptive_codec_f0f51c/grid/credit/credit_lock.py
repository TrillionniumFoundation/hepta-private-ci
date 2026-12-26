"""Seal independent development selection, then solve only from third-panel prefixes."""

import argparse
import os
from pathlib import Path

import numpy as np

import capacity
import development as dev
import exposures
import feedback
import fit_words
import holdout as h
import settle
import third


ASSIGN=751111
FAIL=751113
BOOT=751109
DRAW=exposures.HERE/"draw_v1.json"
MODES=("B","S","T","W","S2","T2","W2")


def identity(home,old,out):
    if h.read(DRAW)["design"]!=third.version():
        raise ValueError("capture selection")
    src=(__file__,capacity.__file__,dev.__file__,fit_words.__file__,
         exposures.__file__,feedback.__file__,settle.__file__,third.__file__)
    return dict(
        planned=h.rg.sha(DRAW),protocol=h.locked(home,old),
        code={Path(p).name:h.rg.sha(Path(p)) for p in src},training=fit_words.code(),
        bootstrap=BOOT,draw=ASSIGN,failure=FAIL,
        dev={s:h.rg.sha(out/"development"/s/"evidence.json") for s in exposures.SLOTS},
        fit={s:h.rg.sha(out/"candidates"/s/"fit.json") for s in exposures.SLOTS},
    )


def verify_model(home,assets,out,name,label,digest):
    path=fit_words.model_path(home,assets,out,name,label)
    if h.rg.sha(path)!=digest:
        raise ValueError("different model")
    return path


def release(home,old,assets,out):
    if (out/"prefix.json").exists() or (out/"policies.json").exists():
        raise ValueError("already priced")
    signed=identity(home,old,out)
    models={}
    tables={}
    reviews={}
    totals=dict(files=0,bytes=0,training_files=0,training_bytes=0)
    for name in exposures.SLOTS:
        fit=fit_words.locked(home,old,out,name)
        target=out/"development"/name
        x=h.read(target/"evidence.json")
        selection=dev.best(x["rows"])
        if (
            x["fit"]!=signed["fit"][name] or x["source"]!=h.rg.sha(Path(dev.__file__))
            or x["data"]!=h.read(h.PANEL)["split"]["dev"]["sources"]
            or x["feedback"]!=h.rg.sha(Path(feedback.__file__))
            or x["settlement"]!=h.rg.sha(Path(settle.__file__))
            or x["selected"]!=selection or set(selection)!=set(MODES)
            or x["slot"]!=name or set(x["rows"])!=set(fit["variants"])
        ):
            raise ValueError("candidate data")
        for cohort in ("train","dev"):
            _,note=exposures.load(home,old,out,name,cohort)
            if cohort=="train":
                totals["training_files"]+=note["files"]
                totals["training_bytes"]+=note["bytes"]
        for label,note in x["rows"].items():
            if note["eligible"]!=fit["variants"][label]["eligible"]:
                raise ValueError("eligibility")
            if "model" not in note:
                if note["eligible"]:
                    raise ValueError("no image")
                continue
            verify_model(home,assets,out,name,label,note["model"])
            data=h.bundle(target/(label+".npz"),note["archive"])
            if (
                note["model"]!=fit["variants"][label]["model"]
                or h.stamp(data)!=note["sums"] or note["files"]!=data["sizes"].size
                or note["bytes"]!=int(data["sizes"].sum()) or note["error"]>1.e-12
            ):
                raise ValueError("file replay")
            totals["files"]+=note["files"]
            totals["bytes"]+=note["bytes"]
        models[name]={key:dict(alias=label,model=x["rows"][label]["model"])
                      for key,label in selection.items()}
        tables[name]=x["prices"]
        reviews[name]={k:v for k,v in x.items() if k!="prices"}
    if signed!=identity(home,old,out):
        raise ValueError("version drift")
    print(h.save(out/"selection.json",dict(
        binding=signed,reviews=reviews,totals=totals,models=models,fitted=tables,
    )),flush=True)


def selected(home,old,out,token):
    p=out/"selection.json"
    r=h.read(p)
    if h.rg.sha(p)!=token or r["binding"]!=identity(home,old,out):
        raise ValueError("selection identity")
    return r


def quote(home,old,assets,out,work,token):
    fee=selected(home,old,out,token)
    a=[]
    v=[]
    for n in h.rg.c.GROUPS["final"]:
        for i in range(16):
            with np.load(work/f"speaker{n:02d}"/f"batch{i:02d}.npz",allow_pickle=False) as z:
                if z["version"].item()!=h.rg.x.code():
                    raise ValueError("decoder")
                a.append(z["wav"][z["good"],:4])
                v.append(z["frames"][z["good"],:4])
    a,v=np.concatenate(a),np.concatenate(v)
    root,draft=h.prefix(a,v,assets)
    counts=np.bincount(root,minlength=4).tolist()
    prefix=h.save(out/"prefix.json",dict(
        selection=token,counts=counts,signals=h.stamp(dict(root=root,draft=draft)),
        media=h.stamp(dict(audio=a,video=v)),
    ))
    print(prefix,flush=True)
    heads={}
    for slot in exposures.SLOTS:
        rates=fee["fitted"][slot]
        heads[slot]={}
        for k in (2,3,4):
            plans={}
            for name,scope in (("D","full"),("S","static")):
                u=rates["D" if name=="D" else "E"]
                tab=capacity.solve(counts,np.array(rates["signals"]),np.array(u),k,scope)
                if (
                    tab["limits"]!=capacity.bound(tab,rates["signals"],u)
                    or tab["budget"]*2!=sum(counts)*k
                ):
                    raise ArithmeticError("issue")
                plans[name]=tab
            heads[slot][str(k)]=plans
    if selected(home,old,out,token)!=fee:
        raise ValueError("prices changed")
    print(h.save(out/"policies.json",dict(
        prefix=prefix,prices=token,counts=counts,heads=heads,models=fee["models"],
        market=dev.fixed(counts)["allocation"],assignment=ASSIGN,failure=FAIL,
    )),flush=True)


def locked(home,old,out,token):
    path=out/"policies.json"
    p=h.read(path)
    prefix=h.read(out/"prefix.json")
    if (
        token!=h.rg.sha(path) or p["prefix"]!=h.rg.sha(out/"prefix.json")
        or p["prices"]!=prefix["selection"] or p["counts"]!=prefix["counts"]
        or p["models"]!=selected(home,old,out,p["prices"])["models"]
        or p["market"]!=dev.fixed(p["counts"])["allocation"]
        or p["assignment"]!=ASSIGN or p["failure"]!=FAIL
    ):
        raise ValueError("settlement release")
    return p


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("release","quote"))
    for key in ("home","old","assets","out"):
        p.add_argument(key,type=Path)
    p.add_argument("work",nargs="?",type=Path)
    p.add_argument("token",nargs="?")
    a=vars(p.parse_args())
    os.umask(0o077)
    if a.pop("op")=="release":
        release(**{k:v for k,v in a.items() if k not in ("work","token")})
    else:
        quote(**a)
