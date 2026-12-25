"""Rebuild the separable price bounds for the posted integer portfolios."""
import math
from verify_spoken import sources,read,require
from verify_fluid import near

Q=2**24


def verify():
    fit=read("ticks-training.json")
    require(len(fit["decisions"])==12)
    count=cases=0
    gap=0.
    for k,d in fit["decisions"].items():
        offers=dict(signal=[0,9,10],combined=[0,9,10,5,6,7,8],whole=[1,2,3,4],holes=[5,6,7,8])[k.split("_")[0]]
        upper=math.inf
        value=d["iterations"][0]["reference"]
        order=[[-1,0]]*3
        for it in d["iterations"]:
            near(value,it["reference"])
            prop=[]
            margin=0.
            require(len(it["lines"])==3)
            for line in it["lines"]:
                a=line["offers"]
                require([r["order"][0]for r in a]==[-1]+offers)
                for r in a[1:]:
                    require(0<=r["order"][1]<=r["stop"]<=Q and
                            1<=r["points"]<=min(r["groups"]+1,r["stop"]+1))
                    cases+=r["points"]
                    count+=1
                best=min(a,key=lambda x:x["price"])
                prop.append(best["order"])
                margin+=line["old"]-best["price"]
            near(margin,it["support"])
            upper=min(upper,value+max(0.,margin)+2.e-12)
            if it["candidate"]>value:
                value=it["candidate"]
                order=prop
        require(order==d["order"] and 0<=upper-value<=8.e-12)
        gap=max(gap,upper-value)
        near(value,d["actual"])
        near(upper,d["bound"])
    print("lines",count,"points",cases,"max gap",gap)
    for phase in ("training","evaluation"):
        a=read("ticks-"+phase+".json")
        sources(a)
        b=read("blend-"+phase+".json")
        require(a["decisions"]==fit["decisions"] and a["phase"]==phase and
                len(a["scores"])==10 and len(a["comparisons"])==25)
        for name,x in a["comparisons"].items():
            w=name.split("_")
            if w[-1]=="condition":
                plus=a["scores"][w[0]+"_both"]["ce"]
                ref=a["scores"][w[0]+"_fixed"]["ce"]
            else:
                key="_".join(w[:2])
                plus=a["scores"][key]["ce"]
                other=("signal"if w[0]=="combined"else "copy")+"_"+w[1]
                ref=b["scores"][key]["actual"] if w[-1]=="update" else a["scores"][other]["ce"]
                if phase=="training" and w[0]!="copy":
                    rows=[v for k,v in a["decisions"].items()if k.startswith(key+"_")]
                    require(sum(v["n"]for v in rows)==8 and plus>=ref-1.e-11)
                    near(plus,-math.log(sum(v["n"]*math.exp(-v["actual"])for v in rows)/8.))
            near(plus-ref,x["delta"])
            require(x["worst"]-1.e-12<=x["delta"]<=x["best"]+1.e-12 and
                    x["wins"]+x["losses"]<=8 and x["omission"][1]>=x["omission"][0])
        print(phase,a["comparisons"]["combined_both_relative"]["delta"])


if __name__=="__main__":
    verify()
