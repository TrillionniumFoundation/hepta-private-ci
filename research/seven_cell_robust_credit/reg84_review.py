"""Rebuild the full learner using integer convex search and the Brier difference identity."""
from functools import lru_cache
from fractions import Fraction as F
from collections import Counter
import sys
from lineage_source import check,digest,wire
from reg82_review import independent
from reg84_calendar import read,make,group

Q=1<<32
LEVEL=[0,4,16,64,256]
METHODS="carry reset_rule full_table empty direct prior fixed_direct project_direct project_prior global_direct global_prior logistic w0 w4 w16 w64 w256".split()


def prior(n,z):
    return round(F((1+z)*Q,n+2))


def adjust(hist,g,k):
    left=hist[g]
    rest=sum([v for j,v in hist.items() if j!=g],[])
    p=F(1+sum(rest),len(rest)+2)
    return len(left)+k,sum(left)+int(p*k+F(1,2))


def projected(state,t):
    m,u=state
    a,b,d,_=t
    alpha=1+u+a
    return independent(alpha,m+3-alpha,prior(m,u))[b+d]


def direct(state,t):
    m,u=state
    return prior(m+3,u+sum(t[:3]))


def next_rule(levels,hist,block):
    frozen={g:hist[g]+[t[0] for j,t in block if j==g] for g in hist}
    losses=[]
    trail=[]
    for k in LEVEL:
        row=[prior(*adjust(frozen,g,k)) for g in frozen]
        trail.append(row)
        value=0
        for g in frozen:
            labels=[y for j,t in block if g==j for y in t[1:3]]
            value+=len(labels)*row[g]**2+Q*(Q-2*row[g])*sum(labels)
        losses.append(value)
    destinations=[]
    for scheme,current in enumerate(levels):
        center=2 if scheme==1 else current
        pool=[k for k in range(5) if scheme==2 or abs(center-k)<=1]
        destinations.append(min(pool,key=lambda x:(losses[x],x!=center,x)))
    return [list(levels),destinations,losses,digest(trail)]


def verify(i,record,blocks,logistic,projects):
    trace=[]
    active=[2]*3
    for j in range(4):
        hist={g:[v for batch in blocks[:j] for h,t in batch if h==g for v in t[:3]]
              for g in range(12)}
        past=sum(hist.values(),[])
        required=sorted(set((g,a+b+d) for batch in ([blocks[j],blocks[0]] if j==3 else [blocks[j]])
                            for g,(a,b,d,c) in batch))
        clf=dict(zip(required,logistic[j],strict=True))
        for index in ([3,4] if j==3 else [j]):
            costs=[0]*len(METHODS)
            for g,t in blocks[index%4]:
                cells=[adjust(hist,g,k) for k in LEVEL]
                panel=[projected(z,t) for z in cells]
                chosen=cells[active[0]]
                flat=(len(past),sum(past))
                preds=([panel[k] for k in active]+[projected((16,8),t),
                        direct(chosen,t),prior(*chosen),direct(cells[2],t),direct(cells[0],t),
                        prior(*cells[0]),direct(flat,t),prior(*flat),clf[g,sum(t[:3])]]+panel)
                trace.append([j,g,*t,*active,*preds])
                increment=[(t[3]*Q-p)**2 for p in preds]
                costs=[u+v for u,v in zip(costs,increment,strict=True)]
                if index in (1,2,3):
                    projects[g]=[u+v for u,v in zip(projects[g],[1,*increment],strict=True)]
            check(costs==record["totals"][index])
        if j<3:
            change=next_rule(active,hist,blocks[j])
            check(change==record["moves"][j])
            active=change[1]
    check(digest(trace)==record["trace"])
    return len(trace)


def run():
    source,labels,ref=map(read,("84_run","84_labels","84_logit"))
    check(source["methods"]==METHODS and source["logistic"]==digest(ref))
    plan,frame=make(),read("84_frame")
    groups=sorted(plan["counts"])
    tasks=0
    for family in ("new","reused"):
        projects=[[0]*(len(METHODS)+1) for _ in groups]
        for i in plan[family]:
            row=labels["records"][i]
            if row["status"]!="complete":
                check(str(i) not in source["records"])
                continue
            yes=set(row["positive"])
            batches=[[(groups.index(group(frame[ids[0]])),[int(x in yes) for x in ids]) for ids in batch]
                     for batch in plan["stages"]]
            tasks+=verify(i,source["records"][str(i)],batches,ref["values"][str(i)],projects)
        check({g:v for g,v in zip(groups,projects,strict=True)}==source["projects"][family])
    return dict(tasks=tasks,forecasts=len(METHODS)*tasks,choices=independent.cache_info().currsize,
                source=digest(source),report=digest(read("84_report")))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
