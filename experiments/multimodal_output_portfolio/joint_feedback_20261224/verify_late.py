"""Separate checks on the single pass receipt, fee options, controls and aggregation."""
from itertools import product
from math import isfinite
from statistics import mean

from verify_demand import ACTS,FEES,near,root,read,sources,require


def unpack(code,n):
    width = (n+7)//8
    b = bytes.fromhex(code)
    require(len(b)==24*width)
    result = []
    for j in range(0,len(b),width):
        val = int.from_bytes(b[j:j+width],"big")
        require(val % (1 << (8*width-n)) == 0)
        result.append(val >> (8*width-n))
    return result


def design():
    s,c,b,p = map(read,("late-source.json","late-compute.json","late-training.json","late-plans.json"))
    for a in (s,b,p):
        sources(a)
    ref = read("demand-training.json")
    require(s["program"]==c["source_sha256"] and c["kernel_attempts"]==0 and not c["redispatch"]
            and c["runtime_attempts"]==1 and not c["runtime_confirmed"] and b["device"]=="cpu"
            and b["block"]==4 and not b["actual_cuda"] and b["rss_kib"]>0)
    t = b["train"]
    require(b["draw"]==ref["draw"]==s["array"] and b["passes"]==b["steps"]==192
            and b["params"]==ref["params"]+2*2*3*46 and len(set(b["start"]+b["final"]))==27
            and all(len(set(b["start"][lo:lo+8]))==1 for lo in range(0,24,8))
            and [z["step"] for z in b["trace"]]==[1,8,32,96,192]
            and all(len(z["losses"])==24 and z["minimum_gradient"]>0 and
                    all(isfinite(v) for pair in z["losses"] for v in pair) for z in b["trace"]))
    require(b["thresholds"]==ref["thresholds"] and b["cuts"]==ref["cuts"] and
            b["fees"]==list(map(int,FEES)) and t["prefix"]==0. and t["n"]==7680 and
            t["nodes"]==[8,52,415,984] and t["coarse"]==[8,52,104,256])
    require(len(t["changed"])==2)
    for cash,word,sense in t["changed"]:
        require(cash==[0]*24 and all((v==0)==(i%4>=2) for i,v in enumerate(word)))
        require(all(0<v<=2*984*(1 if i%4>=2 else 3) for i,v in enumerate(sense)))
    expected = list(map(list,product((6101,6102,6103),("leak","paired"),("all","motion"),("constant","recursive"))))
    require(b["fits"]==p["fits"]==expected and p["codes"]==read("demand-plans.json")["codes"] and p["gap"]<2.e-12)
    for label in ("soft","hard"):
        a=t[label]
        for i in range(24):
            near(a["objective"][i],root(x[i] for x in a["price"]))
    for tag in ("plans","matched"):
        prior={}
        for j,fee in enumerate(FEES):
            r=p[tag][fee]
            buys={k:unpack(r[k]["pay"],104) for k in ACTS[2:]}
            sends=unpack(r["optional"]["send"],415)
            for i in range(24):
                v={k:r[k]["ce"][i] for k in ACTS}
                near(max(v["decline"],v["send"]),v["static"])
                require(v["optional"]>=v["buy"]-2.e-12 and v["buy"]>=v["static"]-2.e-12)
                require(buys["static"][i].bit_count() in (0,104) and buys["buy"][i]&~buys["optional"][i]==0)
                if tag=="plans":
                    near(r["lottery"][i],t["hard"]["price"][j][i])
                    require(sends[i].bit_count()==t["hard"]["send"][j][i] and
                            buys["optional"][i].bit_count()==t["hard"]["pay"][j][i])
                for k in prior:
                    require(buys[k][i]&~prior[k][i]==0)
            prior=buys
    return p


def verify():
    p=design()
    for key in ("train","dev","train_more","dev_more"):
        a=read("late-"+key+".json")
        sources(a)
        z=read("demand-"+key+".json")
        v=a["prices"]
        require(a["panel"]==key and a["missing"]==z["missing"] and a["check"]<2.e-12 and
                a["n"]==z["n"] and a["groups"]==z["groups"] and a["fields"]==z["fields"])
        for val,row in zip(v["previous"],z["pooled"]["optional"],strict=True):
            near(val,row[0])
        for k in ACTS:
            table=a["values"][k]
            require(len(table)==6 and len(a["pooled"][k])==24)
            for i,q in enumerate(a["pooled"][k]):
                rows=[t[i] for t in table]
                near(v[k][i],q[0])
                near(q[0],root(x[0] for x in rows))
                for j in range(1,10):
                    near(q[j],mean(x[j] for x in rows))
                for j,fee in enumerate(FEES):
                    ce,buy,use,traded,cost,prod,*loss=rows[j]
                    near(cost,buy*int(fee)/512.)
                    base=a["values"]["decline"][j][i]
                    near(prod,base[5])
                    if i%4>=2:
                        for idx in range(3):
                            near(loss[idx],base[6+idx])
                    require(0<=traded<=use+1.e-12 and use<=buy+1.e-12 and buy<=1.+1.e-12)
                    if j:
                        require(buy<=rows[j-1][1]+1.e-12)
                    if i%2 and key=="train":
                        near(ce,p["plans"][fee][k]["ce"][i])
        x=a["contrasts"]
        y=v["optional"]
        idx=[j for j in range(24) if j%4>=2]
        for other in ("same","matched","static","buy","decline","send"):
            near(x["motion_"+other],mean(y[i]-v[other][i] for i in idx))
        for label,ref,js in (("all",y,[i-2 for i in idx]), ("balanced",v["previous"],[i-2 for i in idx]),
                             ("always",v["previous"],range(24,36))):
            near(x["motion_"+label],mean(y[i]-ref[j] for i,j in zip(idx,js,strict=True)))
        near(x["recursive_motion"],mean(y[i]-y[i-1] for i in idx if i%2))
        near(x["paired_motion"],mean(y[i]-y[i-4] for i in idx if i%8>=4))
        near(x["interaction"],x["paired_motion"]-mean(y[i-2]-y[i-6] for i in idx if i%8>=4))
        for u,lo,hi,pos,neg in a["individual"].values():
            require(lo-1.e-12<=u<=hi+1.e-12 and pos+neg<=a["groups"])
        print(key,a["n"],x["motion_same"],x["motion_all"])


if __name__=="__main__":
    verify()
