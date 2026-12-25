"""Check the published supplier schedules, solver diagnostics, matched controls and transfer."""
from statistics import mean

from verify_spoken import sources,read,require
from verify_fluid import near
from verify_mixture import DEN,word
from native_allot import evidence,LIMIT

KEYS=("parent","partner","half","single","constant","joint")


def check(q,fixed):
    word(q["words"])
    rates=q["rates"]
    require((rates is not None)==fixed)
    if fixed:
        require(min(q["words"])==DEN and len(rates)==4 and
                all(type(x)==int and 0<=x<=DEN for x in rates))
    require(len(q["purchase"])==420)
    for row in q["purchase"]:
        require(len(row)==4 and all(type(x)==int and 0<=x<=LIMIT for x in row))


def train():
    z=read("provider-training.json")
    prior=read("level-training.json")
    sources(z)
    require(z["dates"]==[8,52,104,256] and z["denominator"]==DEN and z["codes"][:3]==prior["codes"])
    require([q["parent"]for q in z["reports"]]==list(range(1,24,2)))
    for r in z["reports"]:
        i=r["parent"]
        require(r["partner"]==i^2 and set(r["choices"])==set(KEYS))
        items=r["choices"]
        on=items["partner"]["purchase"]
        for k in KEYS:
            a=items[k]
            check(a,k not in ("single","joint"))
            require(a["fixed"]<=a["minimum"]+2.e-12)
            if a["rates"] is not None:
                require(a["purchase"]==[[v*d//DEN for v,d in zip(row,a["rates"])]for row in on])
            if k in KEYS[:3]:
                require(a["rates"]==[dict(parent=0,partner=DEN,half=DEN//2)[k]]*4)
            if k=="single":
                prev=prior["reports"][i]["everyone"]
                require(a["words"]==prev["settled"] and not any(map(any,a["purchase"])))
                near(a["minimum"],prev["minimum"])
            if k in ("constant","joint"):
                p=r[k]
                check(p["witness"],k=="constant")
                near(p["gap"],p["upper"]-p["lower"])
                bounds=KEYS[:3 if k=="constant" else 5]
                require(p["lower"]>=max([a["fixed"]]+[items[x]["fixed"] for x in bounds])-2.e-12 and
                        p["upper"]>=max(p["lower"],p["continuous"])-1.e-9 and
                        p["status"]==0 and 1<=p["steps"]<=72 and p["planes"]==120+20*(p["steps"]-1))
                require(p["audit"]["dual_gap"]<1.e-8 and p["audit"]["alternate_min"]>-1.e-8)
                require(a["minimum"]>=max(items[x]["minimum"]for x in bounds)-1.e-10)
                if p["source"] in bounds:
                    require(items[p["source"]]==a)
                else:
                    require(p["source"].startswith(("mean","actual")) and a["minimum"]>1.e-10)
    for k in ("constant","joint"):
        r=z["reports"]
        print(k,sum(x[k]["gap"]<max(2.e-9,.01*x[k]["upper"])for x in r),
              mean(x["choices"][k]["minimum"]for x in r))
    return z


def verify():
    z=train()
    v=read("provider-evaluation.json")
    sources(v)
    ref=read("level-evaluation.json")["panels"]
    require(v["images"]==[evidence()]+[read(k+"-build.json")["shared"]for k in ("shrink","prorate","debit","quarter")])
    require(v["probes"]==dict(calls=115138,rejected=98596) and
            v["receipts"]==v["refusals"]==v["calls"]["products"] and set(v["panels"])==set(ref))
    receipts=0
    for k,t in v["panels"].items():
        b=ref[k]
        require(t["n"]==b["n"] and t["groups"]==b["groups"] and t["error"]<2.e-12 and
                t["receipts"]==4*sum(t["nodes"])*12*6)
        receipts+=t["receipts"]
        for row,r in zip(t["models"],z["reports"],strict=True):
            i=r["parent"]
            require(set(row)==set(KEYS))
            for a,x in row.items():
                near(x["fee"],row["parent"]["fee"])
                require(0<=x["active"]<=x["calls"]+1.e-12<=2.5+2.e-12 and 0<=x["share"]<=1.+2.e-12)
                if a in ("parent","single"):
                    expected=b["models"][i]["on" if a=="parent" else "everyone"]
                    for h in ("recursive","constant","mean","fee"):
                        near(x[h],expected[h])
                    for h,d in zip(x["costs"],expected["costs"],strict=True):
                        near(h,d)
                    near(x["calls"],0.)
                if k=="train":
                    f=x["bound"]
                    near(f["minimum"],r["choices"][a]["minimum"])
                    require(all(f[h] is None or f[h]>=0. for h in ("constant","recursive")))
            for h in ("parent","single"):
                cut=row["joint"]["break_even_"+h]
                if cut is not None:
                    for f,c in zip(("recursive","constant"),cut,strict=True):
                        require(c>=0. and (c==0. or row["joint"][f]>row[h][f]))
        for name,q in t["individual"].items():
            for metric,contrasts in q.items():
                for label,o in contrasts.items():
                    require(o["positive"]+o["negative"]<=t["groups"] and
                            o["worst"]-1.e-12<=o["average"]<=o["best"]+1.e-12)
                    if metric in ("text","image","audio","video") and name=="all":
                        h=("text","image","audio","video").index(metric)
                        x,y=label.split("-")
                        near(o["average"],mean(row[y]["costs"][h]-row[x]["costs"][h] for row in t["models"]))
        print(k,mean(row["joint"]["recursive"]-row["single"]["recursive"] for row in t["models"]))
    require(receipts==v["receipts"])


if __name__=="__main__":
    verify()
