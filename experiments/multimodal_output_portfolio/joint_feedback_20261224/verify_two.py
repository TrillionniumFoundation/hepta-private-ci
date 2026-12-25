"""Check all 48 continuous and integer controls, including final iteration limits."""
from statistics import mean
import sys
from verify_spoken import sources,read,require
from verify_fluid import near,transform,proof
from verify_word import check as check_words
from verify_word_native import verify


def identical(a,b):
    require(a.keys()==b.keys())
    for k,v in a.items():
        if isinstance(v,list):
            for x,y in zip(v,b[k],strict=True):
                near(x,y)
        else:
            near(v,b[k])


def main():
    fit,prev,run,reference,mix=[read(k+".json") for k in
        ("two-training","fluid-training","two-evaluation","fluid-evaluation","two-separation")]
    for a in (fit,prev,run,reference,mix):
        sources(a)
    require(fit["codes"]==prev["codes"] and fit["dates"]==[8,52,104,256] and
            len(fit["reports"])==len(mix["reports"])==24 and fit["denominator"]==2**24)
    statuses=[]
    n=fit["denominator"]
    for i,a in enumerate(fit["reports"]):
        require(a["dimension"]==328)
        b=mix["reports"][i]
        require(len(b["x"])==328 and min(b["x"])>=0. and max(b["x"])<=1.)
        near(mean(b["own"])-2.e-10,b["lower"])
        near(b["lower"]-b["proof"]["upper"],b["separation"])
        for j,k in enumerate(("constant","recursive")):
            d=a["scores"]
            t=a["controls"][k]
            x,z=t["x"],t["settled"]
            require(len(x)==len(z)==328 and all(0<=u<=int(v*n)<=n for v,u in zip(x,z)))
            require(t["unequal"]==sum(u!=v for u,v in zip(z[:164],z[164:])) and
                    t["repairs"]==sum(int(v*n)!=u for u,v in zip(z,x)))
            near(t["difference"],d[k+"_integer"][k]-d[k][k])
            near(d[k][k],t["proof"]["value"])
            near(transform(d[k][k]),b["own"][j])
            require(d[k][k]>=prev["reports"][i]["scores"][k][k]-1.e-12)
            proof(t["proof"],a["edges"],fit["dates"],False)
            statuses.append(t["history"][-1]["status"])
            require(all(z["status"] in (0,9) and z["calls"]>=z["steps"]>0 for z in t["history"]))
    print("limits",statuses.count(9),"out of",len(statuses))
    for name,collection in run["panels"].items():
        base=reference["panels"][name]
        require(collection["n"]==base["n"] and collection["groups"]==base["groups"] and
                not any(collection["missing"]) and collection["gap"]<2.e-12)
        for i,v in enumerate(collection["models"]):
            require(len(v)==9)
            for k,a in v.items():
                near(a["fee"],v["on"]["fee"])
                for u,b in zip(a["instruments"],v["on"]["instruments"],strict=True):
                    near(u,b)
                if k.startswith("diagonal_") or k=="on":
                    identical(a,base["models"][i][k.removeprefix("diagonal_")])
                elif name=="train":
                    identical(a,fit["reports"][i]["scores"][k])
        for branch in collection["people"].values():
            require(len(branch)==14)
            for val in branch.values():
                require(val["positive"]+val["negative"]<=base["groups"] and
                        val["worst"]-1.e-14<=val["average"]<=val["best"]+1.e-14)
        print(name,"vs diagonal, vs fixed, vs all-on",
              [mean(t["recursive"]["recursive"]-t[k]["recursive"] for t in collection["models"])
               for k in ("diagonal_recursive","constant","on")])
    verify("two")
    if sys.argv[1:]!=["tables"]:
        check_words(True)


if __name__=="__main__":
    main()
