"""Audit the frozen decisions from aggregate tables. No private predictions required."""
from hashlib import sha256
from math import exp
import inspect
import sys

from offer import MENUS, RISK, STRATEGY, MODES, PRICE, act
from offer_words import text_options
from verify_spoken import require,read,sources
from verify_fluid import near


def verify(phase):
    a=read("offer-"+phase+".json")
    z=read("offer-data-"+phase+".json")
    for r in (a,z):
        sources(r)
    require(a["phase"]==z["phase"]==phase and z["n"]==8 and z["law_rows"]==288 and z["endpoints"]==2336)
    require(z["shapes"]==dict(initial=[8,5,4],rate=[8],signal=[8,18,2],first=[8,18,2],last=[8,18,2,18,2]))
    require(z["lexical"]==sha256(inspect.getsource(text_options).encode()).hexdigest())
    require(len(a["scores"])==75 and len(a["contrasts"])==59 and set(a["plans"])==set(MENUS))
    cut=a["thresholds"]
    require(0.<=cut["rate"]<=1. and len(cut["signal"])==18 and min(cut["signal"])>=0.)
    train=phase=="training"
    if not train:
        b=read("offer-training.json")
        require(all(b[k]==a[k] for k in ("thresholds","plans")))
    ref=read("governed.json")["train" if train else phase]["policies"]
    scores=a["scores"]
    for k in ("word","char","copy"):
        for t in RISK:
            near(scores[k][t],ref[k]["pooled"])
        near(scores[k]["fee"],ref[k]["fee"])
        for j,n in enumerate(("text","image","audio","video")):
            near(scores[k]["quality"][j],ref[k][n])
    for key,s in scores.items():
        require(33./256.-1.e-14<=s["fee"]<=72./256.+1.e-14 and 0.<=s["reads"]<=2.)
        require(s["budget"]<=s["fixed"]+1.e-12<=s["mean"]+2.e-12 and len(s["quality"])==4)
    for name,(providers,_) in MENUS.items():
        _,actions=act(name)
        for risk in RISK:
            last=-1.e9
            for stage in STRATEGY:
                key="/".join((name,risk,stage))
                value=scores[key][risk]
                rows=a["plans"][name][risk][stage]
                require(len(rows)==1+(stage=="both") and sum(x["n"] for x in rows)==8)
                for p in rows:
                    require(len(p["book"])==4 and set(p["book"])<=set(providers) and
                            p["first"] in [-1]+actions and len(p["second"])==2 and
                            set(p["second"])<=set([-1]+actions))
                    if stage=="direct" or not p["n"]:
                        require(p["first"]==-1)
                    if p["first"]==-1:
                        require(p["second"]==[-1,-1])
                    if stage=="fixed":
                        require(len(set(p["second"]))==1)
                if train:
                    near(exp(-value),sum(x["loss"]*x["n"] for x in rows)/8.)
                    require(value>=last-1.e-12)
                    last=value
                    for alt in MENUS:
                        if set(providers)>=set(MENUS[alt][0]) and set(actions)>=set(act(alt)[1]):
                            require(value>=scores["/".join((alt,risk,stage))][risk]-1.e-12)
    for key,r in a["contrasts"].items():
        x,y=key.split(" - ")
        for t,d in r.items():
            near(d["delta"],scores[x][t]-scores[y][t])
            require(0<=d["wins"]+d["losses"]<=8 and d["worst"]-2.e-12<=d["delta"]<=d["best"]+2.e-12)
            require(d["worst"]-2.e-12<=min(d["omission"])<=max(d["omission"])<=d["best"]+2.e-12)
    print(phase,len(scores),"books priced",len(a["contrasts"]),"comparisons",
          scores["complete/budget/both"]["budget"]-scores["word"]["budget"])


if __name__=="__main__":
    verify("training")
    if sys.argv[1:]!=["training"]:
        verify("evaluation")
