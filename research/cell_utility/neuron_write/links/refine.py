"""Check the selected lower-bound solution with finer directed exponent intervals."""
from functools import lru_cache
import numpy as np
from .run import check,HERE,LIMIT,read,args,save,timed,need,SCALE
from .bounds import upper

STEP = 32768
STOP = 32*STEP
WEIGHT = 1<<44


@lru_cache(maxsize=1)
def fine():
    u,v = WEIGHT,WEIGHT
    down = np.zeros(STOP+2,dtype=np.int64)
    up = np.empty(STOP+1,dtype=np.int64)
    d = 2*STEP*STEP
    for i in range(STOP+1):
        down[i],up[i] = v,u
        u = (u*(d-2*STEP+1)+d-1)//d
        v = (v*(STEP-1))//STEP
    need(WEIGHT*100000<1<<63)
    return down,up


def interval(row,peak):
    down,up = fine()
    lo = np.floor(row*STEP).astype(np.int64)
    hi = np.ceil(row*STEP).astype(np.int64)
    a = np.clip(int(np.ceil(peak*STEP))-lo,0,STOP+1)
    b = np.clip(int(np.floor(peak*STEP))-hi,0,STOP)
    return down[a],up[b]


def run(f,m,r):
    previous = read(HERE/"results.json")
    edges = {(q["src"],q["dst"]):q for q in previous["cases"]}
    observed = {}
    def accept(i,j,a,x,y,t):
        b = upper(x,y,t)
        c = min(b,upper(x,y,t,interval))
        need(a<=c<=b)
        row = observed.setdefault((i,j),dict(src=i,dst=j,uses=0,lower=0,upper=0,fine=0))
        row["lower"] += a
        row["upper"] += b
        row["fine"] += c
        row["uses"] += 1
    w = check(f,m,r,accept)
    need(w==read(HERE.parent/"witness"/"results.json"))
    need(set(edges)==set(observed))
    for key,record in observed.items():
        need(edges[key]=={k:v for k,v in record.items() if k!="fine"})
    data = {}
    for which,z in previous["solutions"].items():
        fixed = z["required"]["cut"]
        totals = [0]*54
        removed = 0
        for (i,j),rec in observed.items():
            if [i,j] in fixed or which=="mutual" and [j,i] in fixed:
                removed += rec["uses"]
            else:
                totals[i] += rec["fine"]
        data[which] = dict(count=len(fixed),removed=removed,after=totals,proved=max(totals)<=LIMIT)
    return dict(denominator=SCALE,limit=LIMIT,summary=data,edges=[observed[k]["fine"] for k in sorted(edges)],
                upper=sum(q["fine"] for q in observed.values()),adoptions=0)


if __name__=="__main__":
    f,m,r,o = args()
    z,t = timed(lambda:run(f,m,r))
    save(o/"refined.json",z)
    save(o/"clock.json",t)
    print([(k,v["proved"],max(v["after"]),v["removed"]) for k,v in z["summary"].items()])
