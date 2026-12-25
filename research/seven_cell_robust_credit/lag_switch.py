"""Causal switching on a fixed retrospective evaluation set. Targets unlock after four steps."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_data import fixed
from event_fit import Targets,ident
from lag_control import Kernels,tracks,coefficients,projection,total
from lag_fit import init,counts
from lag_score import compare
from offspring_core import data,rate
from replay import read,same,HERE,digest

LIMITS={"five":(5,F(1)),"six":(6,F(1)),"low":(5,F(1,4)),"high":(5,F(4))}


def code(v):
    return fixed(4096*v.numerator,v.denominator)


def run_path(d,e,y,center,scale,horizon):
    if horizon>len(y):
        raise ValueError("clock")
    result={k:[] for k in [*LIMITS,"window4","window16","window64","fit5","all"]}
    position={k:[(0,center)] for k in LIMITS}
    moments=[(F(),F(),F())]
    table=[[(F(),0,center)] for _ in range(6)]
    changelog=[]
    def sums(start,end):
        return tuple(a-b for a,b in zip(moments[end],moments[start],strict=True))
    def optimal(terms,c):
        a,b,x=terms
        fresh=projection(a+1,b+c)
        return total(a,b,x,fresh)+(fresh-c)**2,fresh
    for t in range(horizon):
        if t>=4:
            j=t-4
            a,b,c=coefficients(d[j],e[j],y[j+1],y[t],scale)
            h,g,x=moments[-1]
            moments.append((h+a,g+b,x+c))
            end=len(moments)-1
            same(end,t-3,"last complete loss")
            # A fitted prefix with k segments can be recomputed at every tick.
            candidates=[]
            for start in range(end):
                loss,v=optimal(sums(start,end),center)
                candidates.append((loss+int(start>0),start,v))
            for k in range(1,6):
                best=min((loss+table[k-1][p][0],p,u) for loss,p,u in candidates if not p or k>1)
                table[k].append(best)
            for key,(limit,trigger) in LIMITS.items():
                start,old=position[key][-1]
                if end<=start or len(position[key])==limit:
                    continue
                terms=sums(start,end)
                loss,chosen=optimal(terms,old)
                gain=total(*terms,old)-loss
                if gain>trigger and code(old)!=code(chosen):
                    position[key].append((t,chosen))
                    changelog.append((key,t,start,end,code(chosen)))
        end=len(moments)-1
        for w in (4,16,64):
            result["window"+str(w)].append(optimal(sums(max(0,end-w),end),center)[1])
        result["fit5"].append(table[5][-1][2])
        result["all"].append(optimal(sums(0,end),center)[1])
        for k in LIMITS:
            result[k].append(position[k][-1][1])
    return result,changelog


def source(api,raw,work,k,lock,original,limits,last):
    p=work/(k+".json")
    same(digest(p),lock["base"],"model")
    base=json.loads(p.read_bytes())
    scale=F(base["scale"])
    x,y,info=data(raw,k,"test")
    offset=info["b"]
    pred,cost=tracks(api,x,info,base)
    d,e=pred["direct"][offset:],pred["event"][offset:]
    y=y[offset:]
    center=F(lock["gate"]["v"])
    n=len(y)-4
    paths,events=run_path(d,e,y,center,scale,n)
    same(ident(list(map(str,paths["all"]))),original["trajectory"],"complete history")
    stop=n//2
    short,logs=run_path(d[:stop],e[:stop],y[:stop],center,scale,stop)
    same(short,{k:v[:stop] for k,v in paths.items()},"truncated prefix")
    same(logs,[q for q in events if q[1]<stop],"switch prefix")
    target=Targets(y)
    charges=sum(sum(cost[k][offset:offset+n]) for k in ("direct","event"))+2*n
    scores=dict(original["scores"])
    scores["strong"]=min((scores["event"],scores["direct"]),key=lambda r:F(r["bill"]))
    transitions={}
    for name,path in paths.items():
        qs=list(map(code,path))
        changes=sum(x!=y for x,y in zip(qs,qs[1:]))
        outputs=[api.mix(d[t],e[t],u) for t,u in enumerate(path)]
        value=rate(target,outputs,charges,scale,0,n+4)
        if name=="all":
            same(value,scores["adaptive"],"baseline")
            continue
        scores[name]=value
        transitions[name]=changes
        if name in LIMITS:
            m=LIMITS[name][0]
            if changes>=m:
                raise ValueError("segment allowance")
            bound=last if m==5 else limits["intervals"][str(m)]
            for comp in ("strong","endpoint"):
                if bound[comp]=="no" and F(value["bill"])<F(scores[comp]["bill"]):
                    raise ValueError("unattainable win")
            if float(F(value["bill"])-F(scores["endpoint"]["bill"]))+1e-12<bound["low"]:
                raise ValueError("lower bound")
    return dict(scores=scores,transitions=transitions,events=events,stopped=stop)


def run(image,extension,root,work):
    init()
    api=Kernels(image,extension)
    lock=read("lag_lock.json")["inputs"]
    old=read("lag_score.json")["sources"]
    six=read("lag_budget.json")["sources"]
    five=read("lag_five.json")["data"]
    rows={k:source(api,root,work,k,v,old[k],six[k],five[k]) for k,v in lock.items()}
    result={}
    for method in next(iter(rows.values()))["transitions"]:
        result[method]=dict(changes=sum(x["transitions"][method] for x in rows.values()),
            bill={k:v for k,v in compare(rows,method,"bill").items() if k in ("endpoint","strong","adaptive")})
    for row in rows.values():
        row["scores"]={k:v["bill"] for k,v in row["scores"].items() if k in row["transitions"]}
    return dict(summary=result,calls=counts(api),details=rows,
                pins={p:digest(HERE/p) for p in ("LAG_SWITCH_PLAN.md","lag_switch.py","lag_five.json","lag_budget.json",
                    "lag_control.py","lag_score.json","lag_lock.json")})


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).resolve() for v in sys.argv[1:])),sort_keys=True,indent=2))
