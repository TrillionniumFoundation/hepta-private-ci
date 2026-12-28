"""The closest Q-grid prediction with a prescribed winner, ties by increasing model index."""
import json,sys
from itertools import product
from pathlib import Path
from lineage_source import check,digest,wire

Q=1<<24


def choose(p):
    return p.index(max(p))


def problem(p,b):
    return sorted((v+int(i<b) for i,v in enumerate(p) if i!=b),reverse=True)


def solve(p,b,q=Q):
    # Forward differences of the minimized loss over all non-winner coordinates.
    lo,hi=int(b>0),q
    others=problem(p,b)
    while lo<hi:
        t=(lo+hi)//2
        diff=2*(t-p[b])+1-sum(max(0,2*(v-t)-1) for v in others)
        if diff<0:lo=t+1
        else:hi=t
    return lo


def means(p,b,q=Q):
    cumulative=p[b]
    best=max(int(b>0),p[b])
    for k,value in enumerate(problem(p,b),2):
        cumulative+=value
        best=max(best,(2*cumulative+k-1)//(2*k))
    return min(q,best)


def project(p,b,q=Q,native=None):
    t=solve(p,b,q)
    check(t==means(p,b,q))
    if native is not None:
        check(q==Q and len(p) in (4,5))
        ordered=problem(p,b)+[0]*(5-len(p))
        check(t==native(2*p[b]+int(b>0),*ordered))
    v=[t if i==b else min(x,t-int(i<b)) for i,x in enumerate(p)]
    check(min(v)>=0 and max(v)<=q and choose(v)==b)
    return v


def small():
    n=0
    for size,q in ((2,6),(3,4),(4,3),(5,2)):
        options=list(map(list,product(range(q+1),repeat=size)))
        for p in options:
            goals=[None]*size
            for candidate in options:
                m=choose(candidate)
                key=(sum((x-y)**2 for x,y in zip(p,candidate,strict=True)),candidate[m],candidate)
                if goals[m] is None or key<goals[m]:
                    goals[m]=key
            for b in range(size):
                v=project(p,b,q)
                check(v==goals[b][-1])
                n+=1
    return n


def load(k):
    return json.loads(Path("reg108_"+k+".json").read_bytes())


def run(native=None):
    stats=load("clock")
    forecasts={k:load(k) for k in stats}
    check(all(digest(v)==stats[k]["sha"] for k,v in forecasts.items()))
    frame=load("frame")
    pos=[]
    cursor=0
    for a,d,b,c in frame["calendar"]:
        cursor+=a+d+b
        pos.extend(range(cursor,cursor+c))
        cursor+=c
    labels=load("revealed")
    check(digest(labels)==load("mask")["seal"])
    summary=load("score")
    results={}
    for group,panel in (("primary",[2,3,4,5,7]),("extra",[0,1,6,8])):
        out={}
        for key in ("fixed64","zeroH","zeroU","zeroBoth","logistic","trees","repo"):
            stats={k:[0,0,0,0,0] for k in ("same","won","lost","both","neither")}
            safety=[0,0]
            shifted=[0,0]
            totals=[0,0,0]
            limits=[0,0]
            forecast=[]
            for j,i in enumerate(pos):
                def pred(k):
                    return [forecasts[k]["models"][m]["guesses"][j] for m in panel]
                p=pred("inherit")
                v=pred(key)
                a,b=choose(p),choose(v)
                u=project(p,b,native=native)
                forecast.append(u)
                check((u==p)==(a==b))
                if j<23:continue
                y=[labels[m][i] for m in panel]
                for k in range(len(panel)):
                    possible=[0,Q] if y[k]=="-" else [int(y[k])*Q]
                    for dst,prior in ((limits,v),(safety,p)):
                        gaps=[(prior[k]-target)**2-(u[k]-target)**2 for target in possible]
                        dst[0]+=min(gaps)
                        dst[1]+=max(gaps)
                if "-" in y:continue
                bits=list(map(int,y))
                case="same" if a==b else {(1,0):"won",(0,1):"lost",(1,1):"both",(0,0):"neither"}[bits[a],bits[b]]
                def cost(vec):
                    return [(x-z*Q)**2 for x,z in zip(vec,bits,strict=True)]
                left,right,new=cost(p),cost(v),cost(u)
                if case=="lost":
                    check((Q+p[a]-p[b])**2<=2*(left[a]+left[b]))
                if case=="won":
                    check((Q+v[b]-v[a])**2<=2*(right[a]+right[b]))
                selected=sum(right[k]-left[k] for k in {a,b})
                table=stats[case]
                table[0]+=1
                table[1]+=sum(right)-sum(left)
                table[2]+=selected
                table[3]+=sum(left)-sum(new)
                table[4]+=p[a]-p[b]
                totals=[k+sum(row) for k,row in zip(totals,(left,right,new),strict=True)]
                shifted[0]+=int(a!=b)
                shifted[1]+=sum((x-w)**2 for x,w in zip(u,p,strict=True))
            check(totals[:2]==[summary[group]["score"][k]["loss"] for k in ("inherit",key)])
            check(shifted[0]==summary[group]["action"][key]["changed"])
            check(stats["won"][0]-stats["lost"][0]==summary[group]["action"]["inherit"]["success"]
                  -summary[group]["action"][key]["success"])
            check(sum(r[1] for r in stats.values())==totals[1]-totals[0])
            out[key]=dict(classes=stats,loss=totals,edits=shifted,full_vs_keep=safety,
                          full_vs_other=limits,pin=digest(forecast))
        results[group]=out
    return dict(report=results,small=small())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
