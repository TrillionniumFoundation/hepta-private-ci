"""Independent price arithmetic from aggregate receipts only."""
from math import isfinite
from itertools import product
from statistics import mean
from verify_origin import read,sources,root,require,near,unpack,ACTS,FEES,PANELS


def freeze():
    p,b,c,v,s=[read("stream-"+k+".json") for k in ("plans","training","compute","check","source")]
    for record in (p,b,v,s):
        sources(record)
    ref=read("origin-training.json")
    require(p["codes"]==read("origin-plans.json")["codes"])
    require(c["source"]==s["program"] and s["array"]==b["draw"] and c["device"]==b["device"]=="cpu" and
            c["cloud_execution_attempts"]==0 and not c["cuda"] and not b["actual_cuda"])
    require(b["passes"]==b["steps"]==192 and b["params"]==ref["params"]+9 and
            b["cuts"]==ref["cuts"] and b["thresholds"]==ref["thresholds"] and
            b["train"]["n"]==7680 and b["train"]["prefix"]==0. and b["ridge_residual"]<1.e-10 and
            len(set(b["start"]+b["final"]))==27 and all(len(set(b["start"][i:i+8]))==1 for i in (0,8,16)))
    require(v["gradient"]==v["loss"]==0 and v["parameters"]==24*b["params"])
    fits=list(map(list,product((6101,6102,6103),("leak","paired"),("fixed","stream"),("constant","recursive"))))
    require(fits==p["fits"]==b["fits"] and b["fees"]==list(map(int,FEES)) and
            len(b["gains"])==24 and [u["step"] for u in b["trace"]]==[1,8,32,96,192])
    require(all(t["signal"]>0 and len(t["losses"])==24 and all(isfinite(x)
                for pair in t["losses"] for x in pair) for t in b["trace"]))
    for i,arr in enumerate(b["gains"]):
        require(len(arr)==3 and all(len(a)==3 for a in arr))
        highest=max(abs(x) for a in arr for x in a)
        require(0.<highest<2. if i&2 else highest==0.)
        for stage in ("soft","hard"):
            rec=b["train"][stage]
            near(root(row[i]for row in rec["price"]),rec["objective"][i])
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

MOVING=tuple(i for i in range(24) if i&2)


def verify():
    plan=freeze()
    for k in PANELS:
        z=read("stream-"+k+".json")
        sources(z)
        ref=read("origin-"+k+".json")
        require(z["exploratory"] and z["data"]==k and all(z[tag]==ref[tag]for tag in ("groups","n","missing")))
        require(z["markets"]==(108 if k=="first_lists" else 1))
        require(all(0<=x<tol for x,tol in zip(z["checks"],(1.e-10,2.e-7,2.e-10),strict=True)))
        val,q,fee=z["prices"],z["changes"],z["compensation"]
        y=val["optional"]
        for i,col in enumerate(zip(*z["raw"],strict=True)):
            require(len(col)==6 and fee["gradient"][i]<0.)
            if not i&2:
                near(y[i],val["cut"][i])
                near(fee["erase"][i],0.)
            if k!="first_lists":
                near(root(col),y[i])
                for mode,control in zip(("control","first","pilot","erase"),
                        (y[i^2],val["pilot"][1],val["pilot"][2],val["cut"][i]),strict=True):
                    require(fee[mode][i]*(y[i]-control)>=-1.e-18)
                if k=="train" and i%2:
                    for f,x in zip(FEES,col,strict=True):
                        near(x,plan["plans"][f]["optional"]["ce"][i])
        for x,t,c,w,*err in z["activity"]:
            require(0<=t<=x+1.e-12 and x<=1.+1.e-12 and 0<=c<=x/2+1.e-12 and 0<=w<1.
                    and len(err)==4 and min(err)>=0 and all(map(isfinite,err)))
        g=mean(y[i] for i in MOVING)
        for key in ("same","matched","cut","refit","decline","buy","static","send"):
            near(q[key],g-mean(val[key][i]for i in MOVING))
        near(q["control"],g-mean(y[i^2]for i in MOVING))
        for j,key in enumerate(("persistence","initial_ridge","stream_ridge")):
            near(q[key],g-val["pilot"][j])
        a,b,c,d=[mean(y[i]for i in MOVING if i%8==j)for j in (2,3,6,7)]
        for key,change in zip(("B_A","D_C","D_B","interaction"),(b-a,d-c,d-b,d-c-b+a)):
            near(q[key],change)
        for key,(m,lo,hi,w,l) in z["signs"].items():
            require(lo-1.e-12<=m<=hi+1.e-12 and 0<=w+l<=z["groups"])
            if k=="first_lists":
                near(m,q[key])
        print(k,q["control"],q["cut"],q["same"],q["D_C"],mean(fee["control"][i]for i in MOVING))


if __name__=="__main__":
    verify()
