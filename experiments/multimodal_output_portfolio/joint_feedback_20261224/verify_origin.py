"""Recompute the payment normalization, contrasts, historical overlap and receipt checks."""
from itertools import product
from statistics import mean
from math import isfinite
from pathlib import Path

from verify_late import ACTS,FEES,read,sources,root,require,near,unpack
from verify_spoken import sha

PANELS=("train","dev","train_more","dev_more","first_lists")
MAPPING=("learned","equivariant")


def batch():
    s,c,b,p=map(read,("origin-source.json","origin-compute.json","origin-training.json","origin-plans.json"))
    sources(s)
    sources(p)
    require(s["program"]==c["source_sha256"] and c["verified_source_and_output"] and
            c["state"]=="COLLECTED" and c["release"]=="released" and c["compute_succeeded"] and
            c["provider"]=="colab" and c["unsubmitted_effect_count"]==0 and c["adapter_submissions"]==1
            and not c["missing"] and not c["automatic_rotation"] and c["actual_spec"]["accelerator"]=="T4")
    require(sha("origin-training.json")==c["artifact"]["sha256"] and
            Path("origin-training.json").stat().st_size==c["artifact"]["size"] and
            c["weights"]["sha256"]==b["checkpoint"] and c["weights"]["size"]>0)
    ref=read("late-training.json")
    require(b["actual_cuda"] and "T4" in b["device"] and 0<b["peak"]<15*1024**3 and
            b["passes"]==b["steps"]==192 and b["params"]==ref["params"]+6 and b["draw"]==s["array"] and
            b["cuts"]==ref["cuts"] and b["thresholds"]==ref["thresholds"] and
            b["train"]["n"]==7680 and b["train"]["prefix"]==0. and
            len(set(b["start"]+b["final"]))==27 and all(len(set(b["start"][i:i+8]))==1 for i in (0,8,16)))
    fits=list(map(list,product((6101,6102,6103),("leak","paired"),MAPPING,("constant","recursive"))))
    require(fits==p["fits"]==b["fits"] and b["fees"]==list(map(int,FEES)) and
            len(b["slope"])==len(b["bias"])==24 and [u["step"] for u in b["trace"]]==[1,8,32,96,192])
    require(all(t["signal"]>0 and len(t["losses"])==24 and all(isfinite(x)
                for pair in t["losses"] for x in pair) for t in b["trace"]))
    for j,(x,a) in enumerate(zip(b["slope"],b["bias"])):
        require(len(x)==len(a)==3 and max(map(abs,x))<=2 and max(map(abs,a))<=1 and
                (j%4<2 or x==[1.,1.,1.]))
        for stage in ("soft","hard"):
            rec=b["train"][stage]
            near(root(row[j]for row in rec["price"]),rec["objective"][j])
    require(p["codes"]==read("late-plans.json")["codes"])
    gap=0.
    for tag in ("plans","matched","erased"):
        old={}
        for j,fee in enumerate(FEES):
            t=p[tag][fee]
            pay={k:unpack(t[k]["pay"],104)for k in ACTS[2:]}
            require(len(unpack(t["optional"]["send"],415))==24)
            for i in range(24):
                v={k:t[k]["ce"][i] for k in ACTS}
                near(v["static"],max(v["decline"],v["send"]))
                require(v["optional"]>=v["buy"]-2.e-12 and v["buy"]>=v["static"]-2.e-12)
                require(pay["static"][i].bit_count() in (0,104) and pay["buy"][i]&~pay["optional"][i]==0)
                if tag=="plans":
                    gap=max(gap,abs(t["lottery"][i]-b["train"]["hard"]["price"][j][i]))
                for k in old:
                    require(pay[k][i]&~old[k][i]==0)
            old=pay
    near(gap,p["gap"])
    require(gap<5.e-5)
    return p


def verify():
    plans=batch()
    for key in PANELS:
        d=read("origin-"+key+".json")
        sources(d)
        require(d["exploratory"] and d["gap"]<2.e-12 and d["dataset"]==key)
        v=d["prices"]
        if key!="first_lists":
            r=read("late-"+key+".json")
            require(d["missing"]==r["missing"] and d["groups"]==r["groups"] and d["n"]==r["n"])
            for a,b in zip(v["old"],r["prices"]["optional"],strict=True):
                near(a,b)
            for k in ACTS:
                for i,col in enumerate(zip(*d["fees"][k],strict=True)):
                    require(len(col)==6)
                    near(root(col),v[k][i])
                    if key=="train" and i%2:
                        for fee,x in zip(FEES,col):
                            near(x,plans["plans"][fee][k]["ce"][i])
        else:
            r=read("lombard-trial.json")
            require(d["n"]==r["rows"] and d["groups"]==26 and d["missing"]==[0,0])
            for k,rows in d["strata"].items():
                require(len(rows)==4)
                for a,b in zip(v[k],zip(*rows,strict=True),strict=True):
                    near(a,mean(b))
            for group,old in zip(d["strata"]["old"],r["tests"]["stratum_means"],strict=True):
                near(mean(group[j]for j in (5,13,21)),old[7])
                near(mean(group[j]for j in (7,15,23)),old[3])
        for x,y,c,f,*errors in d["averages"]:
            require(0<=y<=x+1.e-12 and x<=1.+1.e-12 and 0<=c<=x/2+1.e-12 and 0<=f<1. and min(errors)>=0)
        q=d["changes"]
        y=v["optional"]
        for mode,k in enumerate(MAPPING):
            ix=[i for i in range(24) if (i%4)//2==mode]
            central=mean(y[i] for i in ix)
            for z in ("same","matched","cut","relearn","decline","static","send","buy","old"):
                near(q[k+"_"+z],central-mean(v[z][i if z!="old" else i-2*mode]for i in ix))
            for j,name in enumerate(("mean","first","linear")):
                near(q[k+"_"+name],central-v["passive"][j])
            a,b,c,e=[mean(y[i]for i in ix if i%8==j+2*mode) for j in (0,1,4,5)]
            for z,value in zip(("B_A","D_C","D_B","interaction"),(b-a,e-c,e-b,e-c-b+a)):
                near(q[k+"_"+z],value)
        near(q["equivariant_learned"],q["equivariant_first"]-q["learned_first"])
        for name,(u,lo,hi,win,loss) in d["individual"].items():
            require(lo-2.e-12<=u<=hi+2.e-12 and 0<=win+loss<=d["groups"])
            if key=="first_lists":
                near(q[name],u)
        print(key,q["learned_old"],q["learned_linear"],q["learned_first"])


if __name__=="__main__":
    verify()
