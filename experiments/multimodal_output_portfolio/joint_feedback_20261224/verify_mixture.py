"""Recompute the retained controls, protected components and transfer aggregates."""
import sys
import math
from statistics import mean

from verify_spoken import sources,read,require
from verify_fluid import near

KEYS=("utility","average","everyone")
DEN=2**24


def bound(t,k):
    v=min(t["constant"],t["recursive"])
    if k=="average":
        v=min(v,*t["loss_average"])
    if k=="everyone":
        v=min(v,*t["loss_min"])
    return v


def word(z):
    require(len(z)==328 and all(type(x)==int and 0<=x<=DEN for x in z))


def training(prefix):
    z=read(prefix+"-training.json")
    sources(z)
    require(z["groups"]==20 and z["dates"]==[8,52,104,256] and z["denominator"]==DEN)
    require(len(z["reports"])==24 and z["codes"]==read("two-training.json")["codes"])
    old=read("mixture-training.json")["reports"]
    for i,plans in enumerate(z["reports"]):
        require(set(plans)==set(KEYS))
        for k,q in plans.items():
            word(q["settled"])
            require(q["minimum"]==0. or q["minimum"]>1.e-10)
            if prefix=="mixture":
                lp=q["linear"]
                require(lp["upper"]>=lp["value"]-1.e-10 and
                        lp["resolved"]==(lp["upper"]-lp["value"]<1.e-10) and
                        lp["status"]==0 and lp["iterations"]<=64 and len(q["path"])==11)
                val=0.
                choice=0
                for j,item in enumerate(q["path"]):
                    near(bound(item,k),item["floor"])
                    if item["floor"]>max(1.e-10,val+1.e-14):
                        val,choice=item["floor"],1<<j
                near(q["minimum"],val)
                require(q["denominator"]==choice)
            else:
                prior=old[i][k]
                near(q["prior"],prior["minimum"])
                word(q["witness"])
                require(q["status"]==0 and 0<q["calls"]<=96 and q["planes"]>=40 and
                        q["upper"]>=max(q["continuous"],q["lower"])-1.e-9 and
                        q["lower"]>=max(0.,q["initial"],q["fixed"])-1.e-12 and
                        q["minimum"]>=max(q["prior"],q["fixed"])-2.e-12 and
                        q["resolved"]==(q["upper"]-q["lower"]<=max(5.e-9,.02*q["upper"])))
                require(q["improved"]==(0<=q["which"]<q["calls"]))
                if not q["improved"]:
                    require(prior["settled"]==q["settled"])
                else:
                    require(q["minimum"]>q["prior"])
            if not q["minimum"]:
                require(min(q["settled"])==DEN)
    for k in KEYS:
        a=[t[k] for t in z["reports"]]
        print(prefix,k,"positive",sum(t["minimum"]>0 for t in a),"mean floor",mean(t["minimum"] for t in a))
    return z


def evaluation(prefix):
    z=training(prefix)
    r=read(prefix+"-evaluation.json")
    b=read("two-evaluation.json")
    sources(r)
    for name,p in r["panels"].items():
        base=b["panels"][name]
        require(p["groups"]==base["groups"] and p["n"]==base["n"] and
                not any(p["missing"]) and p["gap"]<2.e-12 and len(p["models"])==24)
        for i,row in enumerate(p["models"]):
            require(set(row)==set(KEYS)|{"on"} and row["on"]==base["models"][i]["on"])
            for k in KEYS:
                rec=row[k]
                near(rec["fee"],row["on"]["fee"])
                for a,c in zip(rec["instruments"],row["on"]["instruments"],strict=True):
                    near(a,c)
                if name=="train":
                    test=rec["test"]
                    require(test["checked"]==69 and test["gap"]<2.e-12 and test["slack"]>=-2.e-12)
                    near(test["minimum"],z["reports"][i][k]["minimum"])
                    proxy={**test,"loss_average":test["average"]}
                    near(test["minimum"],bound(proxy,k))
                    require(min(rec[j]-row["on"][j] for j in ("constant","recursive"))>=test["minimum"]/1.45-1.e-11)
        for j,label in enumerate(("recursive","constant","text","image","audio","video")):
            for k,t in p["people"][label].items():
                require(t["positive"]+t["negative"]<=p["groups"] and
                        t["worst"]-2.e-12<=t["average"]<=t["best"]+2.e-12)
                if j>=2:
                    near(t["average"],mean(u["on"]["costs"][j-2]-u[k]["costs"][j-2] for u in p["models"]))
                if name=="train" and (j<2 or k=="everyone"):
                    require(t["worst"]>=-2.e-12)
        print(prefix,name,[mean(u[k]["recursive"]-u["on"]["recursive"] for u in p["models"]) for k in KEYS])


def arithmetic():
    a=read("mixture-enclosure.json")
    sources(a)
    for name in ("mixture","level"):
        r=read(name+"-training.json")
        for i,v in enumerate(a["reports"]):
            for k,t in v[name].items():
                y=r["reports"][i][k]["minimum"]
                near(t["minimum"],bound({**t,"loss_min":t["individual"],"loss_average":t["average"]},k))
                require((t["same"] and y==t["minimum"]==0.) or
                        (not t["same"] and t["minimum"]>0. and abs(t["minimum"]-y)<1.e-10))
        print(name,"interval minima",[min(v[name][k]["minimum"]for v in a["reports"])for k in KEYS])


if __name__=="__main__":
    evaluation("mixture")
    if sys.argv[1:]==["fit"]:
        training("level")
    elif not sys.argv[1:]:
        evaluation("level")
        arithmetic()
