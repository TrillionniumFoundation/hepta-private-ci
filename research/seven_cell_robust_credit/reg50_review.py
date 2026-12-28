"""Direct validation examples and 1025 integer steps per direction on the full B calendar."""
import json
from pathlib import Path
import sys

from lineage_review import GRID,SUPPORT,check,predictions,value,wire
from reg47_review import BASE,DIST,build,direct,samples,check_score

LOCK="33fcc9dc7bd9e1ed2e8838d8a36116adffa6e28de95701376d63f3f6be8b0ff5"
SITES=["100062893","300020241","300020904","300024007","300027723","300038506"]
K=462
D=6144
T=1024


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def predict(b,d,p):
    return [(dot(b,p[k])+d//2)//d for k in SUPPORT]


def line(used,rows,row):
    base=[sum(GRID[j][i] for j in used) for i in range(6)]
    check(base==row["base"] and len(set(used))==row["active"])
    opt=edge=None
    x=[dot(base,p)-K*D*y for p,y in rows]
    c=dot(x,x)*T*T
    for j in sorted(set(used)):
        u=[K*(dot(GRID[j],p)-D*y)-e for (p,y),e in zip(rows,x,strict=True)]
        a=dot(u,u)
        b=2*T*dot(x,u)
        losses=[(a*t+b)*t+c for t in range(T+1)]
        v=min(losses)
        t=T-losses[::-1].index(v) if a else 0
        if opt is None or v<opt[0]:
            opt=v,j,t
        if edge is None or edge[0]>losses[-1]:
            edge=losses[-1],j
    if rows:
        check(opt==(row["score"],row["j"],row["x"]) and c==row["origin"]*T*T)
        check(edge==(row["edge"]*T*T,row["endpoint"]))
    else:
        check(row["score"] is None and row["x"]==0)
    _,j,t=opt
    b=[v*T+t*(K*w-v) for w,v in zip(GRID[j],base,strict=True)]
    check(row["b"]==b)
    return b,edge[1]


def run(ab,c,path,scored,score_rows):
    spec=(path/"reg50_lock.json").read_bytes()
    check(value(spec)==LOCK)
    info=json.loads(spec)
    stats=json.loads(scored.read_bytes())
    check(stats["lock"]==LOCK)
    raw=score_rows.read_bytes()
    check(stats["files"][score_rows.name]==[len(raw),value(raw)])
    result={(r["site"],r["g"]):r for r in json.loads(raw)}
    check(len(result)==24)
    refs={**info["registry"],**stats["calendar"]}
    ledger={}
    probes=0
    gains={}
    for site in SITES:
        f=f"reg50_{site}.json"
        body=(path/f).read_bytes()
        check(info["files"][f]==[len(body),value(body)])
        past=[]
        losses=[0]*K
        active=set(range(K))
        old={n:[] for n in ("E","new","reset")}
        for g,r in enumerate(json.loads(body),1):
            d,counts=samples(ab,c,site,g,refs)
            gaps=sorted(abs(d[k]-d[k-168]) for k in d if 168<=k<504 and k-168 in d)
            q=gaps[len(gaps)-len(gaps)//4-1]
            check(r["threshold"]==[len(gaps),q] and r["site"]==site and r["g"]==g)
            data=build(d,d.keys(),q)
            p=predictions(data)
            used,inner,_,choice=direct(r,data,p)
            check(value(wire(used))==r["audit"]["actions"])
            check(value(wire(losses))==r["audit"]["old"])
            for label,arm in (("strict","new"),("single","free")):
                ids=active if label=="strict" else range(K)
                idx=min(ids,key=lambda j:(losses[j]+int(DIST[BASE,j]),j))
                choice[label]=used[idx]
                check(idx==r["bank"][arm]["center"])
            check(choice==r["choice"])
            active={j for j in active if used[j]==choice["strict"]}
            tables={k:predict(GRID[j],1,p) for k,j in choice.items()}
            tables["hard"]=[[0,4608,4608,6144][2*x+z] for h,w,x,z in SUPPORT]
            tables["Jeffreys"]=[(1+2*(x+z))*1024 for h,w,x,z in SUPPORT]
            minimum=min(losses)
            m=[(2**20*D*D)//(D*D+e-minimum) for e in losses]
            for arm,weight in (("oldmix",m),("uniform",[1]*K)):
                b=[sum(z*GRID[j][i] for z,j in zip(weight,used,strict=True)) for i in range(6)]
                tables[arm]=predict(b,sum(weight),p)
            losses=[x+y for x,y in zip(losses,inner.tolist(),strict=True)]
            current=[(p[k],y) for day,k,y in data if 47<=day<56]
            check(not r["empty"] and len(current)==216)
            for tag,record in r["proposals"].items():
                previous=[] if tag=="reset" else past[:-1] if tag=="previous" else past
                validation=current*max(len(previous),1)
                validation+=[(ps[-1:]+ps[:-1] if tag=="shuffle" else ps,y)
                             for task in previous for ps,y in task]
                b,end=line(used,validation,record)
                tables[tag]=predict(b,K*T,p)
                if tag=="new":
                    tables["endpoint"]=predict(GRID[end],1,p)
                probes+=len(set(used))*(T+1)
            past.append(current)
            ans=result[site,g]
            check_score(r,data,tables,ans)
            check(len(tables)==20)
            seals=[]
            for name,saved in old.items():
                saved.append(tables[name])
                seq=[[day-56,*k,tables[name][SUPPORT.index(k)]] for day,k,y in data if day>=56]
                seals.append([value(wire(seq)),value(wire(saved))])
            ledger[site+str(g)]=seals
            gains[site+str(g)]={k:v-ans["loss"]["new"] for k,v in ans["loss"].items()}
    def verify(key,ids):
        report=stats["comparison"][key] if key=="overall" else stats["comparison"]["stages"][key]
        for name,target in report["delta"].items():
            by=[sum(gains[s+str(g)][name] for g in ids) for s in SITES]
            check(sum(by)==target and sum(by)-max(by)==report["worst"][name])
    verify("overall",range(1,5))
    for g in range(1,5):
        verify(str(g),[g])
    return dict(lock=LOCK,results=value(scored.read_bytes()),direct=probes,ledger=ledger,
                positions=24*20*192)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
