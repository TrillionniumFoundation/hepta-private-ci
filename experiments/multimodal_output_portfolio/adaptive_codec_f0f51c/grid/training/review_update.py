"""Recompute both proposal margins, selection and recursion from the saved ledger.

No torch, trainer or solver imports. This checks consistency of the numbers.
It cannot by itself verify a forward pass or the rational pricing certificate.
"""

import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_text())


def require(ok, why):
    if not ok:
        raise ValueError(why)


def score(s,n):
    lo,hi = s["limits"]
    require(type(lo) is type(hi) is int and 0<=hi-lo<=10**7,"bounds")
    require(lo/10**16-1e-12<=s["J"]<=hi/10**16+1e-12,"outside bounds")
    require(
        -.1<=s["argmax_J"]<=.25 and -.1<=s["J"]<=.25
        and 0<=s["loss"]<math.inf,"domain"
    )
    q = np.asarray(s["quality"])
    require(q.shape==(2,4,4) and ((q>=0)&(q<=1)).all(),"quality")
    trees=s["trees"]
    require(len(trees)==9 and min(trees)>=0 and abs(math.fsum(trees)-n)<1e-9,"mass")
    amount = math.fsum(x*(0 if j==0 else 1 if j in (1,5) else 2)
                       for j,x in enumerate(trees))
    require(0<=amount<=n//2+1e-9,"reservations")


def review(rec,n,steps,*,collect=False):
    previous=rec["initial"]
    score(previous,n)
    lam={"HP":128,"RP":128,"FP":128,"HS":0}[rec["name"][-2:]]
    require(rec["coefficient"]==lam,"wrong objective")
    require(len(rec["trajectory"])==steps,"step count")
    h=.0003
    choices=[0,0,0]
    declined=slipped=resets=0
    worst=0.
    max_decomposition=0.
    binding=0
    path=[]
    for t,row in enumerate(rec["trajectory"],start=1):
        require(row["t"]==t and row["eta"]==h and len(row["trials"])==2,"step size")
        require(0<=row["slope"]<math.inf and 0<=row["norm"]<math.inf,"gradient")
        resets+=int(row["reset"])
        margins=[0.]
        for scale,trial in zip((h,h*.25),row["trials"],strict=True):
            new=trial["trial"]
            score(new,n)
            safe_increment=(new["limits"][0]-previous["limits"][1])/10**16
            margin=previous["loss"]-new["loss"]+lam*safe_increment
            cutoff=max(1e-12,.01*scale*row["slope"])
            safe=(margin>=cutoff and (lam==0 or safe_increment>=0))
            if lam>0 and margin>=cutoff and safe_increment<0:
                binding+=1
            require(
                scale==trial["step"] and trial["utility_bound"]==safe_increment
                and cutoff==trial["improvement_required"] and trial["lower"]==margin
                and safe is trial["eligible"],"proposal"
            )
            ac=trial["accounting"]
            require(min(ac["within"],ac["between"])>=0,"curvature")
            err=abs(math.fsum([ac["linear"],-ac["within"],-ac["between"],-ac["fixed_gain"]]))
            require(err<=1e-12 and ac["lower_gain"]<=ac["fixed_gain"]+1e-14,"accounting")
            max_decomposition=max(err,max_decomposition)
            require(new["limits"][1]/10**16 >= previous["J"]+ac["fixed_gain"]-1e-12,
                    "lost feasible incumbent")
            margins.append(margin if safe else -math.inf)
        which=margins.index(max(margins))
        require(which==row["kept"],"selection")
        choices[which]+=1
        if which:
            new=row["trials"][which-1]["trial"]
            declined+=int(new["J"]<previous["J"])
            change=new["argmax_J"]-previous["argmax_J"]
            slipped+=int(change<0)
            worst=min(worst,change)
            previous=new
        h=max(1e-7,min(.001,(h/8,h*1.25,h/2)[which]))
        path.append((h,previous))
    require(h==rec["eta"] and previous==rec["current"],"endpoint")
    if collect:
        return path
    return dict(
        steps=steps,proposals=2*steps,unchanged=choices[0],large=choices[1],small=choices[2],
        reset=resets,blocked_by_utility=binding,soft_regressions=declined,
        argmax_regressions=slipped,worst_argmax_change=worst,
        max_decomposition_error=max_decomposition,
        before=[rec["initial"][k] for k in ("loss","J","argmax_J")],
        after=[previous[k] for k in ("loss","J","argmax_J")],
    )


def files(folder,n,steps):
    rec=read(folder/"record.json")
    result=review(rec,n,steps)
    require(folder.name==rec["name"] and sha(folder/"model.npz")==rec["weights"],"archive")
    last=None
    for t in range(8,steps+1,8):
        p=folder/f"state_{t:02d}.npz"
        with np.load(p,allow_pickle=False) as saved:
            info=json.loads(saved["record"].item())
            require(
                info["trajectory"]==rec["trajectory"][:t] and
                all(info[k]==rec[k] for k in
                    ("initial","source","parent","coefficient","name")),"history"
            )
            require(
                saved["weight"].shape==saved["mean"].shape==saved["square"].shape
                and np.isfinite(saved["weight"]).all()
                and np.isfinite(saved["mean"]).all()
                and (saved["square"]>=0).all() and np.isfinite(saved["square"]).all(),
                "optimizer state",
            )
            for a,b in (("mean","mu"),("square","nu")):
                require(hashlib.sha256(saved[a].tobytes()).hexdigest()==info["optimizer"][b],
                        "optimizer digest")
            review(info,n,t)
            last=info
    if steps%8==0:
        require(last=={k:v for k,v in rec.items() if k!="weights"},"last restart")
    return result


def negative(root):
    outcomes={}
    for arm in ("HP","HS","FP","RP"):
        p=root/("17"+arm)
        verdict=files(p,256,9)
        original=read(p/"record.json")
        cases=[]
        for study in range(9):
            copy=deepcopy(original)
            row=copy["trajectory"][0]
            a=row["trials"][0]
            other=row["trials"][1]
            if study==0: row["kept"]=(1+row["kept"])%3
            elif study==1: a["lower"]+=1e-8
            elif study==2: other["utility_bound"]-=1e-7
            elif study==3: copy["coefficient"]=100
            elif study==4: a["eligible"]=not a["eligible"]
            elif study==5: row["eta"]*=2
            elif study==6: other["accounting"]["linear"]+=1e-6
            elif study==7: a["trial"]["trees"]=[0,0,256,0,0,0,0,0,0]
            else: copy["current"]["loss"]+=.01
            try:
                review(copy,256,9)
            except ValueError as e:
                cases.append(str(e))
            else:
                raise AssertionError(("undetected",arm,study))
        outcomes[arm]=dict(**verdict,rejected=cases)
    print(json.dumps(outcomes))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    negative(p.parse_args().root)
