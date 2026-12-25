"""Recheck the public tables, not the private forward pass."""
import math
from statistics import mean

from verify_spoken import read,sources,require

LABELS=("recursive","constant")


def near(a,b):
    require(abs(a-b)<3.e-11)


def transform(x):
    return x-.45*(math.hypot(x-.6,.35)-.35)


def proof(p,edges,nodes,curved):
    near(transform(p["value"]),p["discounted"])
    require(len(p["dual"])==edges and all(x>=0. for x in p["dual"]) and
            p["linear"]>=0. and abs(p["dual_residual"])<1.e-8 and p["pad"]==2.e-10)
    if curved:
        charge=p["charge"]
        require([k["nodes"] for k in p["stages"]]==nodes)
    else:
        charge=sum(p["convex"])+p["text_max"]
        require(len(p["convex"])==4 and min(p["convex"])>=0.)
    require(charge>=0.)
    near(transform(p["bound"]),p["discounted"]+p["linear"]+charge+p["pad"])
    near(p["gap"],p["bound"]-p["value"])
    require(p["gap"]>0.)


def train():
    fit,bounds,grid=[read(k+".json") for k in ("fluid-training","fluid-bounds","tree-policy-plans")]
    for k in (fit,bounds,grid):
        sources(k)
    n=fit["denominator"]
    nodes=fit["dates"]
    require(nodes==[8,52,104,256] and fit["n"]==7680 and fit["codes"]==grid["codes"] and n==2**24)
    require(len(fit["reports"])==len(bounds["reports"])==24)
    for i,(v,t) in enumerate(zip(fit["reports"],bounds["reports"],strict=True)):
        require(v["dimension"]==164 and v["edges"]>=0)
        for k in LABELS:
            r=v["controls"][k]
            require(len(r["x"])==len(r["settled"])==164 and
                    all(0<=w<=int(x*n)<=n for x,w in zip(r["x"],r["settled"])))
            require(r["repairs"]==sum(int(x*n)!=w for x,w in zip(r["x"],r["settled"])))
            require(all(z["status"]==0 and z["calls"]>=z["steps"]>0 for z in r["history"]))
            u=t[k]["uniform"]
            require([z["n"] for z in u["stages"]]==nodes and u["min_terminal"]>0. and u["passed"])
            require(all(z["minimum"]>1.e-10 and z["min_input"]>0. and z["min_output"]>0.
                        and z["ratio"]<1. and z["failed"]==0 for z in u["stages"]))
            sc=v["scores"]
            near(sc[k+"_grid"][k],grid["plans"][i][k]["value"])
            near(sc[k+"_integer"][k]-sc[k][k],r["difference"])
            for entry,flag in ((r["proof"],False),(t[k]["tangent"],True)):
                proof(entry,v["edges"],nodes,flag)
                near(entry["value"],sc[k][k])
                require(all(entry["bound"]>=sc[a][k] for a in ("on","off",*LABELS)))
    for k in LABELS:
        gaps=[t[k]["tangent"]["gap"] for t in bounds["reports"]]
        print(k,"bound gaps",mean(gaps),max(gaps))
    print("coupled models",sum(a["edges"]>0 for a in fit["reports"]))
    return fit


def check():
    fit=train()
    r=read("fluid-evaluation.json")
    sources(r)
    for name,count,n in (("train",7680,20),("dev",3072,4),("train_more",11732,20),("dev_more",796,4)):
        z=r["panels"][name]
        require(z["n"]==count and z["groups"]==n and not any(z["missing"]) and z["gap"]<2.e-12)
        require(len(z["models"])==24)
        for i,m in enumerate(z["models"]):
            require(set(m)==set(fit["reports"][i]["scores"]))
            for k,s in m.items():
                near(s["fee"],m["on"]["fee"])
                require(len(s["costs"])==len(s["instruments"])==4 and min(s["costs"])>0.)
                for j,c in enumerate(s["instruments"]):
                    near(c,m["on"]["instruments"][j])
                    require(0.<=c<=1.+1.e-10)
                if name=="train":
                    for a,b in s.items():
                        t=fit["reports"][i]["scores"][k][a]
                        if isinstance(b,list):
                            for y,v in zip(b,t,strict=True):
                                near(y,v)
                        else:
                            near(b,t)
        for rows in z["people"].values():
            for v in rows.values():
                require(v["positive"]+v["negative"]<=n and v["worst"]-1.e-14<=v["average"]<=v["best"]+1.e-14)
        print(name,"dynamic at moving price, relative to on, grid, fixed, and Q24 vs fixed Q24",
              [mean(t[a]["recursive"]-t[b]["recursive"] for t in z["models"]) for a,b in
               (("recursive","on"),("recursive","recursive_grid"),("recursive","constant"),
                ("recursive_integer","constant_integer"))])


if __name__=="__main__":
    check()
