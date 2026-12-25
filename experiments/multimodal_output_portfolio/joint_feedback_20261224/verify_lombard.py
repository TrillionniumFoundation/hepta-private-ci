"""Reconstruct the declared decisions and all exact paired tests from aggregate data only."""
from math import comb,isfinite
from statistics import mean

from verify_spoken import read,require,sources
from verify_tower import close
from lombard_lock import verify as lock


def contrasts(mean_values):
    a,b,c,d,x,y,s,h,t,r=mean_values
    return [d-x,d-y,d-s,d-h,d-t,d-r,b-a,d-c,d-b,d-c-b+a]


def verify():
    lock()
    b=read("lombard-blind.json")
    z=read("lombard-trial.json")
    sources(b)
    sources(z)
    d=b["input"]
    require(d["clusters"]==26 and d["archives"]==81 and d["talkers"]==27
            and d["nominal"]==2700 and d["minimum"]>=30 and d["source_bytes"]==1209276423)
    for n,e,w in zip(d["names"],d["wrong"],d["ambiguous"],strict=True):
        require(n+e+w==d["nominal"] and n==d["matching"])
    require(d["available"]==d["counts"]["p"]+d["counts"]["l"] and sum(d["counts"].values())==d["matching"])
    f=b["forecasts"]
    require(f["rows"]==2*d["available"]==z["rows"] and f["missing"]==[0,0] and z["masked_match"]
            and f["terms"]==f["fine"][-1]*(2*24+36)*2*4*(4+43+3)
            and len(bytes.fromhex(f["forecast"]))==32)
    require(0<=z["independent_error"]<2.e-12 and z["verified_values"]==d["talkers"]*4*3*10)
    s=z["tests"]
    require(s["labels"]==["A","B","C","D","same","matched","static","all","balanced","always"]
            and s["strata"]==["plain_front","plain_side","lombard_front","lombard_side"])
    for value,cells in zip(s["means"],zip(*s["stratum_means"],strict=True),strict=True):
        close(value,mean(cells))
    labels=["D_"+x for x in s["labels"][4:]]+["B_A","D_C","D_B","interaction"]
    require([r["label"] for r in s["rows"]]==labels)
    cells=list(zip(*map(contrasts,s["stratum_means"]),strict=True))
    p=[]
    for r,v,sub in zip(s["rows"],contrasts(s["means"]),cells,strict=True):
        close(r["effect"],v)
        require(len(r["by_seed"])==3 and all(isfinite(x) for x in r["by_seed"]))
        close(mean(r["by_seed"]),v)
        for a,b in zip(r["by_view"],sub,strict=True):
            close(a,b)
        win,loss,tie=[r[k] for k in ("wins","losses","ties")]
        require(win+loss+tie==26 and min(win,loss,tie)>=0 and r["worst"]<=v<=r["best"])
        require((win>0)==(r["best"]>1.e-12) and (loss>0)==(r["worst"]< -1.e-12))
        n=win+loss
        chance=sum(comb(n,j) for j in range(n+1) if abs(2*j-n)>=abs(win-loss))/2**n
        require(chance==r["p"])
        p.append(chance)
    passed=[]
    for j,r in enumerate(s["rows"]):
        # All prior Holm steps with lower p, including the first occurrence of each tie.
        corrected=min(1.,max(q*sum(u>=q for u in p) for q in p if q<=p[j]))
        require(corrected==r["holm"])
        passed.append(corrected<=.05 and r["effect"]>0)
    go=all(passed[:6]) and all(min(v)>=0 for v in cells[:2])
    require(go==s["eligible"])
    print(z["rows"],"views,",z["verified_values"],"values, six primary decisions",passed[:6],"eligible",go)


if __name__=="__main__":
    verify()
