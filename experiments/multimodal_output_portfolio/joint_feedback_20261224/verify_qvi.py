"""Reproduce policy/checkpoint identities, state-law checks and all factorial price contrasts."""
from itertools import product
from math import isfinite
from statistics import mean
from pathlib import Path
from verify_origin import read,sources,root,require,near,unpack,ACTS,FEES,PANELS,sha


def probes():
    gold=read("qvi-check.json")
    wire=read("qvi-wire.json")
    sources(gold)
    sources(wire)
    bad,good=wire["default"],wire["roundtrip"]
    require(not bad["identity"] and good["identity"] and good["manifest"]==gold["manifest"] and
            wire["feature"]=="serde_json/float_roundtrip")
    for k,v in good["fields"].items():
        w=bad["fields"][k]
        require(w["count"]==v["count"] and v["changed"]==v["distance"]==0)
        require(w["changed"]==(42 if k=="inputs"else 0)and w["distance"]<=1)
    for key in ("commit","tree","inputs","source"):
        require(good["manifest"][key]==bad["manifest"][key])
    require(gold["manifest"]["commit"]=="40f21f7272b02c6e70fd0a237420f6eff1838530" and
            gold["manifest"]["tree"]=="9ec74833e0336f9e610b31d2f13053318b6128e7" and
            gold["manifest"]["source"]==sha("qvi_probe.py") and
            gold["reference"]["qvi_batch.py"]=="40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca")
    require([u["mode"]for u in gold["native"]]==["ResetDeposit"]*4+["FullSimplex"]*4)
    require(sum(u["compared_scalars"]for u in gold["native"])==81320 and
            max(u["maximum_scaled_error"]for u in gold["native"])<2.e-11)
    require(min(gold["events"])>0 and gold["tests"]["state"][0]==54400 and gold["tests"]["composed"][0]==21168)
    for key,(n,err,z) in gold["tests"].items():
        require(n>0 and isfinite(err) and 0<=z<(3.e-8 if key=="direction"else 2.e-11))


def freeze():
    p,b,c,v,s=[read("qvi-"+k+".json")for k in ("plans","training","compute","fit-check","source")]
    for obj in (p,s,v):
        sources(obj)
    require(c["source_sha256"]==s["program"] and c["verified_source_and_output"] and
            c["state"]=="COLLECTED" and c["provider"]=="colab" and c["release"]=="released" and
            c["compute_succeeded"] and c["adapter_submissions"]==1 and not c["missing"] and
            not c["automatic_rotation"] and c["actual_spec"]["accelerator"]=="T4")
    require(sha("qvi-training.json")==c["artifact"]["sha256"] and
            Path("qvi-training.json").stat().st_size==c["artifact"]["size"] and
            c["weights"]["sha256"]==b["checkpoint"] and c["weights"]["size"]>0)
    require(b["actual_cuda"] and "T4"in b["device"] and 0<b["peak"]<15*1024**3 and
            b["passes"]==b["steps"]==192 and b["params"]==1283 and s["array"]==b["draw"] and
            b["train"]["n"]==s["training"]==7680 and b["train"]["prefix"]==0.)
    require(b["train"]["nodes"]==[8,52,415,984] and b["train"]["coarse"]==[8,52,104,256] and
            len(set(b["start"]+b["final"]))==27 and all(len(set(b["start"][i:i+8]))==1 for i in (0,8,16)))
    require(max(v["loss"],v["gradient"])<1.e-7 and v["parameters"]==24*b["params"])
    fits=list(map(list,product((6101,6102,6103),("scalar","law"),("default","input"),("constant","recursive"))))
    require(fits==p["fits"]==b["fits"] and b["fees"]==list(map(int,FEES)) and
            len(b["adapter"])==24 and [t["step"]for t in b["trace"]]==[1,8,32,96,192])
    require(p["codes"]==read("origin-plans.json")["codes"])
    for j,x in enumerate(b["adapter"]):
        require(x>0. if j&2 else x==0.)
        for phase in ("soft","hard"):
            rec=b["train"][phase]
            near(root(row[j]for row in rec["price"]),rec["objective"][j])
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
    probes()
    p=freeze()
    for name in PANELS:
        d=read("qvi-"+name+".json")
        past=read("origin-"+name+".json")
        sources(d)
        require(d["exploratory"]and d["gap"]<2.e-11 and d["dataset"]==name and
                all(d[k]==past[k]for k in ("n","groups","missing")))
        v=d["prices"]
        q=d["changes"]
        y=v["optional"]
        if name=="train":
            require(d["physical"]==p["physical"] and d["changed"]==p["changed"])
        for i,(state,frac,activity) in enumerate(zip(d["physical"],d["changed"],d["activity"],strict=True)):
            near(v["old"][i],past["prices"]["optional"][i])
            require(0<=frac<=1 and 0<=state[0]<=.4 and 0<=state[1]<=1.)
            if i&4:
                require(len(state)==5 and state[2]>=state[3]>=0 and state[4]<1.e-12)
            else:
                require(len(state)==2)
            if not i&2:
                near(y[i],v["cut"][i])
                require(sum(state[:2])+frac==0.)
            x,t,a,f,*err=activity
            require(0<=t<=x+1.e-12 and x<=1.+1.e-12 and 0<=a<=x/2+1.e-12 and
                    0<=f<1. and min(err)>=0 and len(err)==4)
        if name!="first_lists":
            for k in ACTS:
                for i,col in enumerate(zip(*d["fees"][k],strict=True)):
                    require(len(col)==6)
                    near(root(col),v[k][i])
                    if name=="train"and i%2:
                        for fee,x in zip(FEES,col):
                            near(x,p["plans"][fee][k]["ce"][i])
        for h,prefix in enumerate(("scalar","law")):
            ids=[i for i in range(24) if i&2 and (i//4)%2==h]
            g=mean(y[i]for i in ids)
            near(q[prefix+"_primary"],g-mean(y[i-2]for i in ids))
            near(q[prefix+"_origin"],g-mean(v["old"][i-2]for i in ids))
            for k in ("same","matched","cut","relearn","decline","static","buy","send"):
                near(q[prefix+"_"+k],g-mean(v[k][i]for i in ids))
            for j,k in enumerate(("mean","first","linear")):
                near(q[prefix+"_"+k],g-v["passive"][j])
        near(q["initialization_interaction"],q["law_primary"]-q["scalar_primary"])
        for h,prefix in enumerate(("default","input")):
            a,b,c,e=[mean(y[i]for i in range(24)if i%8==j+2*h)for j in (0,1,4,5)]
            for k,r in zip(("B_A","D_C","D_B","interaction"),(b-a,e-c,e-b,e-c-b+a)):
                near(q[prefix+"_"+k],r)
        for k,(m,lo,hi,w,l)in d["individual"].items():
            require(lo-1.e-12<=m<=hi+1.e-12 and 0<=w+l<=d["groups"])
            if name=="first_lists":
                near(m,q[k])
        print(name,q["law_primary"],q["law_cut"],q["law_same"],q["input_D_C"])


if __name__=="__main__":
    verify()
