"""Rebuild both exhaustive argmax choices, CE contrasts and held-out weights."""
from itertools import product
from statistics import mean
from verify_spoken import read,sources,require
from verify_fluid import near


def verify():
    d=read("conditional-origin.json")
    sources(d)
    require(d["max_error"]<2.e-7 and d["exploratory"] and d["groups"]==26 and len(d["folds"])==6)
    n=0
    grid=list(product(range(5),repeat=3))
    for i,f in enumerate(d["folds"]):
        count=sum(j%5==i for j in range(26))
        require(f["fold"]==i and f["validation"]==count and f["train"]==26-count and len(f["models"])==3)
        for r in f["models"]:
            v=r["values"]
            costs=r["loss"]
            require(len(v)==125 and v.index(max(v))==r["recursive"] and r["check"]<2.e-10)
            loss=[sum(costs[j][h] for h,j in enumerate(g)) for g in grid]
            require(loss.index(min(loss))==r["mse"])
            n+=len(v)
    require(d["labels"]==["first","linear","ridge","local","nearest","raw","paid","hold","full","mse","recursive","option","off"])
    for k,est in d["prices"].items():
        r=read("origin-"+("first_lists" if k=="lists" else k)+".json")["prices"]
        require(len(est)==3)
        for j,row in enumerate(est):
            for u,v in ((0,r["passive"][1]),(1,r["passive"][2]),(5,r["decline"][5+8*j]),(6,r["optional"][5+8*j])):
                require(abs(row[u]-v)<=d["max_error"]+2.e-13)
        if k=="lists":
            v=list(map(mean,zip(*est,strict=True)))
            a=d["changes"]
            for j,q in enumerate(v):
                near(q,mean(row[j] for row in d["views"]))
                near(v[10]-q,a["average"][j])
                require(a["wins"][j]+a["losses"][j]<=26 and a["worst"][j]<=a["average"][j]+1.e-12
                        and a["average"][j]<=a["best"][j]+1.e-12)
    print(n, "portfolio prices in 18 complete finite searches")


if __name__=="__main__":
    verify()
