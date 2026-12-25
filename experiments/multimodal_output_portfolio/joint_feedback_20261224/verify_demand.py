"""Public checks for training, exercise schedules, transfers and factorial estimates."""
from itertools import product
from statistics import mean
from math import hypot,sqrt

from verify_spoken import read,sources,require
from verify_fluid import near
from verify_optional import FEES

ACTS=("decline","send","static","buy","optional")


def root(x):
    q=mean(v-.45*(hypot(v-.6,.35)-.35)for v in x)-.6-.45*.35
    return .6+(q+.45*sqrt(q*q+(1.-.45**2)*.35**2))/(1.-.45**2)


def unpack(text,n):
    b="".join(f"{v:08b}"for v in bytes.fromhex(text))
    width=(n+7)//8*8
    require(len(b)==36*width and all("1"not in b[i+n:i+width] for i in range(0,len(b),width)))
    return [b[i:i+n]for i in range(0,len(b),width)]


def training():
    s,c,b,p=map(read,("demand-source.json","demand-compute.json","demand-training.json","demand-plans.json"))
    for a in (s,b,p):
        sources(a)
    ref=read("motion-training.json")
    require(s["program"]==c["source_sha256"] and c["kernel_attempts"]==0 and not c["redispatch"]
            and b["device"]=="cpu" and b["block"]==4 and not b["actual_cuda"] and b["rss_kib"]>0)
    require(b["draw"]==ref["draw"]==s["array"] and b["start"]==ref["start"] and b["steps"]==192
            and b["params"]==ref["params"] and len(set(b["start"]+b["final"]))==27
            and [z["step"]for z in b["trace"]]==[1,8,32,96,192] and
            all(len(z["losses"])==24 for z in b["trace"]))
    require(b["thresholds"]==ref["thresholds"] and b["cuts"]==ref["cuts"]
            and b["fees"]==list(map(int,FEES)) and b["train"]["prefix"]==0.
            and b["train"]["nodes"]==ref["train"]["nodes"] and b["train"]["n"]==7680)
    expected=list(map(list,product((6101,6102,6103),("leak","paired"),("balanced","optimal"),("constant","recursive"))))
    require(expected==b["fits"] and p["fits"]==expected+
            [[i,j,"always",k]for i,j,r,k in ref["fits"]if r=="high"] and p["error"]<2.e-12)
    old=read("optional-plans.json")
    require(p["codes"]==old["codes"])
    for label in ("soft","hard"):
        a=b["train"][label]
        for i,v in enumerate(a["objective"]):
            near(v,root([u[i]for u in a["price"]]))
    prior={}
    for j,fee in enumerate(FEES):
        t=p["plans"][fee]
        pay={k:unpack(t[k]["pay"],104)for k in ACTS[2:]}
        send=unpack(t["optional"]["send"],415)
        for i in range(36):
            x={k:t[k]["ce"][i]for k in ACTS}
            near(max(x["decline"],x["send"]),x["static"])
            require(x["optional"]>=x["buy"]-2.e-12 and x["buy"]>=x["static"]-2.e-12)
            require(len(set(pay["static"][i]))==1 and
                    int(pay["buy"][i],2)&~int(pay["optional"][i],2)==0)
            if i<24:
                hard=b["train"]["hard"]
                near(hard["price"][j][i],x["optional"] if i%4>=2 else t["lottery"][i])
                require(send[i].count("1")==hard["send"][j][i] and
                        pay["optional"][i].count("1")==hard["pay"][j][i])
            else:
                y=old["tables"][p["fits"][i][3]+"-gate"]["rows"][fee]
                for k in ACTS:
                    near(x[k],y["ce"][k][i-24])
            for k in pay:
                if k in prior:
                    require((int(pay[k][i],2)&~int(prior[k][i],2))==0)
        prior=pay
    return p


def verify():
    p=training()
    for key in ("train","dev","train_more","dev_more"):
        a=read("demand-"+key+".json")
        sources(a)
        z=read("optional-"+key+".json")
        require(a["panel"]==key and a["missing"]==z["missing"] and a["check"]<2.e-12 and
                a["n"]==z["n"]and a["groups"]==z["groups"])
        for k in ACTS:
            v=a["values"][k]
            q=a["pooled"][k]
            require(len(v)==6 and len(q)==36)
            for i in range(36):
                r=[t[i]for t in v]
                near(q[i][0],root(x[0]for x in r))
                for j in range(1,10):
                    near(q[i][j],mean(x[j]for x in r))
                for j,fee in enumerate(FEES):
                    ce,buy,use,traded,cost,prod,*loss=r[j]
                    near(cost,buy*int(fee)/512.)
                    near(prod,a["values"]["decline"][j][i][5])
                    require(0<=traded<=use+1.e-12 and use<=buy+1.e-12 and buy<=1.+1.e-12)
                    if j:
                        require(buy<=r[j-1][1]+1.e-12)
                    if i>=24 and (i%2 or k in ("decline","send")):
                        near(ce,z["rows"]["recursive-gate"][fee][k]["ce"][i-24])
                    if i%2 and key=="train":
                        near(ce,p["plans"][fee][k]["ce"][i])
            tests=a["contrasts"][k]
            for j in range(10):
                def get(rule,idx=0,field=None):
                    return mean(x[j] for x,y in zip(q,p["fits"])if y[2]==rule and (not idx or y[idx]==field))
                for method in ("optimal","balanced","always"):
                    near(get(method,3,"recursive")-get(method,3,"constant"),tests["risk_"+method][j])
                    near(get(method,1,"paired")-get(method,1,"leak"),tests["paired_"+method][j])
                for x,y in (("optimal","balanced"),("optimal","always"),("balanced","always")):
                    near(get(x)-get(y),tests[x+"_"+y][j])
                near(tests["paired_optimal"][j]-tests["paired_balanced"][j],tests["cell_interaction"][j])
                near(tests["risk_optimal"][j]-tests["risk_balanced"][j],tests["risk_interaction"][j])
            for u,lo,hi,pos,neg in a["individual"][k].values():
                require(lo-1.e-12<=u<=hi+1.e-12 and pos+neg<=a["groups"])
        print(key,a["contrasts"]["optional"]["optimal_balanced"][0])


if __name__=="__main__":
    verify()
