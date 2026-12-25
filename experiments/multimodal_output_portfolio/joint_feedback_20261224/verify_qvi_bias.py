"""Reproduce policy/checkpoint identities, state-law checks and all factorial price contrasts."""
from itertools import product
from math import isfinite
from statistics import mean
from pathlib import Path
from verify_origin import read,sources,root,require,near,unpack,ACTS,FEES,PANELS,sha


from verify_qvi import freeze as older


def matched_run(b,v):
    old=read("qvi-training.json")
    for key in ("start","draw","device","torch","scale","thresholds","cuts","fees","passes","params"):
        require(b[key]==old[key])
    require(b["final"]!=old["final"] and v["cpu_cuda_exact"]==0 and v["cases"]==32 and
            all(a!=c for a,c in zip(v["cpu_starts"],b["start"],strict=True))and min(v["active"])>0.)
    require(max(v["trajectory"],v["duplicate"],v["update"])<1.e-11)
    require(all(t["duplicate"]<2.e-12 and len(t["losses"])==24 for t in b["trace"]))
    diffs=[]
    for a,c in zip(old["trace"][0]["losses"],b["trace"][0]["losses"],strict=True):
        require(a[0]==c[0])
        diffs.append(c[1]-a[1])
    require(all((-1 if i&2 else 1)*d>=0. for i,d in enumerate(diffs)) and max(map(abs,diffs))>0)
    print("initial gradient norm difference",max(map(abs,diffs)))


def freeze():
    p,b,c,v,s=[read("bias-"+k+".json")for k in ("plans","training","compute","check","source")]
    for obj in (p,s,v):
        sources(obj)
    require(c["source_sha256"]==s["program"] and c["verified_source_and_output"] and
            c["state"]=="COLLECTED" and c["provider"]=="colab" and c["release"]=="released" and
            c["compute_succeeded"] and c["adapter_submissions"]==1 and not c["missing"] and
            not c["automatic_rotation"] and c["actual_spec"]["accelerator"]=="T4")
    require(sha("bias-training.json")==c["artifact"]["sha256"] and
            Path("bias-training.json").stat().st_size==c["artifact"]["size"] and
            c["weights"]["sha256"]==b["checkpoint"] and c["weights"]["size"]>0)
    require(b["actual_cuda"] and "T4"in b["device"] and 0<b["peak"]<15*1024**3 and
            b["passes"]==b["steps"]==192 and b["params"]==1283 and s["array"]==b["draw"] and
            b["train"]["n"]==s["training"]==7680 and b["train"]["prefix"]==0.)
    require(b["train"]["nodes"]==[8,52,415,984] and b["train"]["coarse"]==[8,52,104,256] and
            len(set(b["start"]+b["final"]))==27 and all(len(set(b["start"][i:i+8]))==1 for i in (0,8,16)))
    require(max(v["loss"],v["gradient"])<1.e-7 and v["parameters"]==24*b["params"])
    matched_run(b,v)
    fits=list(map(list,product((6101,6102,6103),("scalar","law"),("two_constants","single_with_input"),("constant","recursive"))))
    require(fits==p["fits"]==b["fits"] and b["fees"]==list(map(int,FEES)) and
            len(b["adapter"])==24 and [t["step"]for t in b["trace"]]==[1,8,32,96,192])
    require(p["codes"]==read("origin-plans.json")["codes"])
    for j,x in enumerate(b["adapter"]):
        require(x>0.)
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
    older()
    p=freeze()
    for name in PANELS:
        d=read("bias-"+name+".json")
        past=read("qvi-"+name+".json")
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
            def get(v,j):
                return mean(v[i+j]for i in range(24)if (i&6)==4*h)
            a,b,c,e=get(v["old"],0),get(y,0),get(y,2),get(v["old"],2)
            for tag,x in dict(single=c-a,double=e-b,bias_constant=b-a,bias_input=e-c,
                            interaction=e-b-c+a,diagonal=e-a).items():
                near(q[prefix+"_"+tag],x)
            near(q[prefix+"_diagonal"],past["changes"][prefix+"_primary"])
            for value,ref in zip(d["individual"][prefix+"_diagonal"],
                                 past["individual"][prefix+"_primary"],strict=True):
                near(value,ref)
            for k in ("same","matched","cut","relearn","decline","static","buy","send"):
                near(q[prefix+"_"+k],c-get(v[k],2))
            for j,k in enumerate(("mean","first","linear")):
                near(q[prefix+"_"+k],c-v["passive"][j])
        near(q["initialization_interaction"],q["law_single"]-q["scalar_single"])
        a,b,c,e=[mean(y[i]for i in range(j,24,8))for j in (2,3,6,7)]
        for k,r in zip(("B_A","D_C","D_B","interaction"),(b-a,e-c,e-b,e-c-b+a)):
            near(q[k],r)
        require(d["individual"].keys()==q.keys())
        for k,(m,lo,hi,w,l)in d["individual"].items():
            require(lo-1.e-12<=m<=hi+1.e-12 and 0<=w+l<=d["groups"])
            if name=="first_lists":
                near(m,q[k])
        print(name,q["law_single"],q["law_double"],q["law_same"],q["D_C"])


if __name__=="__main__":
    verify()
