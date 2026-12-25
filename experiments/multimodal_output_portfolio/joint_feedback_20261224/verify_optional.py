"""Independent checks on the purchase cutoffs, treatment weights and frozen transfer."""
from statistics import mean

from verify_spoken import sources,read,require
from verify_fluid import near

ARMS=("decline","send","suppress","static","buy","optional")
RULES=[k+"-"+t for k in ("constant","recursive")for t in ("gate","refined","commit")]
FEES=["0","1","4","16","64","256"]


def bits(s,m):
    q="".join(f"{x:08b}" for x in bytes.fromhex(s))
    stride=8*((m+7)//8)
    require(len(q)==12*stride and all("1" not in q[i+m:i+stride]for i in range(0,len(q),stride)))
    return [q[i:i+m] for i in range(0,len(q),stride)]


def verify():
    f=read("optional-plans.json")
    sources(f)
    require(f["fits"]==[i for i in range(24)if i%4>=2] and sorted(f["tables"])==sorted(RULES))
    require([len(set(z))for z in f["codes"]]==[104,415] and
            {x//4 for x in f["codes"][1]}==set(f["codes"][0]))
    for a,t in f["tables"].items():
        front=t["frontier"]
        prev={}
        for k,h in front.items():
            require(h["total"]==1248 and 0<=h["exercise"]+h["adverse"]<=1248 and
                    0<=h["average"]<=h["maximum"] and 0<=h["width"]<1.e-8)
            if k=="optional" and (a.startswith("constant") or a.endswith("refined")):
                require(h["adverse"]==0)
        require(front["optional"]["average"]>=front["buy"]["average"]-1.e-8)
        for j in FEES:
            r=t["rows"][j]
            bits(r["route"],415)
            mask={k:bits(v,104)for k,v in r["pay"].items()}
            for k,b in mask.items():
                if j=="0" and k in front:
                    require(sum(x.count("1")for x in b)==front[k]["exercise"])
                if k in prev:
                    require(all(int(x,2)&~int(y,2)==0 for x,y in zip(b,prev[k])))
                prev[k]=b
            for i,s in enumerate(mask["static"]):
                v={k:r["ce"][k][i]for k in ARMS}
                require(len(set(s))==1 and int(s[0])==(v["send"]>v["decline"]+1.e-13))
                near(max(v["send"],v["decline"]),v["static"])
                require(v["optional"]+2.e-12>=v["buy"]>=v["static"]-2.e-12)
                require((int(mask["buy"][i],2)&~int(mask["optional"][i],2))==0)
    ref=read("motion-evaluation.json")
    for key,p in ref["panels"].items():
        q=read("optional-"+key+".json")
        sources(q)
        require(q["panel"]==key and (q["n"],q["groups"])==(p["n"],p["groups"]) and
                q["missing"][0]==0 and q["error"]<2.e-12 and set(q["rows"])==set(RULES))
        for a,t in q["rows"].items():
            last={k:1. for k in ARMS}
            for j in FEES:
                r=t[j]
                for k in ARMS:
                    row=r[k]
                    ce,pay,use,moved,cost,prod,*loss=row["mean"]
                    near(mean(row["ce"]),ce)
                    near(ce,row["cross"][a])
                    near(cost,pay*int(j)/512.)
                    require(len(row["ce"])==12 and len(loss)==4 and
                            0<=moved<=use+1.e-12 and use<=pay+1.e-12 and
                            pay<=last[k]+1.e-12 and 0<=row["new"]<=q["frequency"][1]+1.e-12)
                    last[k]=pay
                    for rule in RULES[:3]:
                        near(row["cross"][rule],row["cross"][RULES[0]])
                    near(prod,r["decline"]["mean"][5])
                    if k in ("send","suppress","decline"):
                        near(pay,float(k!="decline"))
                        near(use,float(k=="send"))
                        for rule in RULES:
                            near(row["cross"][rule],q["rows"][RULES[0]][j][k]["cross"][rule])
                        for h in range(4):
                            near(loss[h],r["send" if k=="send" else "decline"]["mean"][6+h])
                    for i,model in enumerate(f["fits"]):
                        if key=="train":
                            near(row["ce"][i],f["tables"][a]["rows"][j]["ce"][k][i])
                        if a.endswith("refined") and (k=="decline" or k=="send" and j=="0"):
                            arm="on" if k=="send" else "blank"
                            near(row["ce"][i],p["models"][arm][model][int(a.startswith("constant"))])
                if j=="0" and (a.startswith("constant") or a.endswith("refined")):
                    near(r["decline"]["mean"][0],r["suppress"]["mean"][0])
                for label,u in r["paired"].items():
                    x,y=label.split("-")
                    for i,(avg,lo,hi,good,bad) in enumerate(u):
                        require(lo-1.e-12<=avg<=hi+1.e-12 and 0<=good+bad<=q["groups"])
                        if i:
                            near(avg,r[y]["mean"][5+i]-r[x]["mean"][5+i])
        print(key,q["missing"],q["error"])


if __name__=="__main__":
    verify()
