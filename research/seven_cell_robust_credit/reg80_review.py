"""Recompute scores from hypergeometric weights and nearest-grid predictions, without native loading."""
from fractions import Fraction as F
from itertools import product
from math import comb
from pathlib import Path
import json
import sys
from lineage_source import check,digest,wire

Q=1<<32
P=3*Q//4
KEYS=("carry","reset","direct","finite")


def risk(table,n,k):
    score=F(0)
    for s in range(4):
        # Probability of any one ordered three-bit prefix with s positives.
        mass=F(comb(k,s)*comb(n-k,3-s),comb(n,3)*comb(3,s))
        if not mass:
            continue
        p=F(k-s,n-3)
        for i,x in enumerate(table):
            if i.bit_count()==s:
                y=F(x,Q)
                score+=mass*((y-p)**2+p*(1-p))
    return score


def decisions(n,k,panel):
    held=miss=bad=good=F(0)
    for a,b,d,y in product((0,1),repeat=4):
        s=a+b+d+y
        mass=F(comb(k,s)*comb(n-k,4-s),comb(n,4)*comb(4,s))
        new=panel[4*a+2*b+d]
        group=[q for q in panel[4*a:4*a+4] if q!=P]
        rival=min(group,key=lambda q:abs(2*q-Q*(b+d)))
        if new==P:
            held+=mass
            if abs(P-Q*y)>abs(rival-Q*y):
                miss+=mass
        else:
            check(new==rival)
            if abs(new-Q*y)>abs(P-Q*y):
                bad+=mass
            else:
                good+=mass
    check(held+bad+good==1)
    return held,miss,bad,good


def alternative(t,m,u):
    a,b,d,c=t
    def select(history,positive):
        proposals=[P]+[round(Q*F(positive+a+1+i,history+5)) for i in (1,0,2)]
        return min(proposals,key=lambda p:abs(2*p-Q*(b+d)))
    return [select(m,u),select(0,0),round(Q*F(1+u+a+b+d,5+m))]


def stage(tuples,table,before):
    m,u=before
    totals=[0]*4
    for t in tuples:
        a,b,d,c=t
        vals=[*alternative(t,m,u),table[4*a+2*b+d]]
        totals=[w+(p-Q*c)**2 for w,p in zip(totals,vals,strict=True)]
    return dict(zip(KEYS,totals,strict=True))


def review(data,labels,calendar,frame):
    check(data["labels"]==digest(labels) and labels["frame"]==digest(frame))
    report={}
    for name,run in data["scores"].items():
        a=labels["records"][name]
        ok={str(r["index"]):r for r in a if r["status"]=="complete"}
        check(set(ok)==set(run["details"]))
        if not ok:
            check(run["all"]["scored"]==0)
            report[name]=dict(n=0)
            continue
        panel=run["table"]["finite"]
        by=[]
        for key,v in run["details"].items():
            t=ok[key]["bits"]
            n,k=len(t),t.count("1")
            for method,vec in run["table"].items():
                check(risk(vec,n,k)==F(v["forecast"][method][0]))
            measures=decisions(n,k,panel)
            check(list(map(str,(measures[0],measures[2])))==v["forecast"]["finite"][1:])
            by.append(measures)
            pairs=dict(zip(frame[name]["ids"],map(int,t),strict=True))
            observed=[]
            first=None
            for rec,block in zip(v["stages"],calendar[name]["stages"],strict=True):
                tasks=[tuple(pairs[i] for i in row) for row in block]
                if first is None:
                    first=tasks
                before=[len(observed),sum(observed)]
                check(rec["before"]==before and rec["n"]==len(tasks))
                check(stage(tasks,panel,before)==rec["new"] and stage(first,panel,before)==rec["old"])
                observed.extend(row[0] for row in tasks)
        def mean(vals):
            return sum(vals,F(0))/len(vals)
        changes={}
        for key in ("new","old"):
            counts=[]
            for j in range(4):
                den=Q**2*len(calendar[name]["stages"][j if key=="new" else 0])
                counts.append([str(mean([F(v["stages"][j][key][m],den) for v in run["details"].values()])) for m in KEYS])
            changes[key]=counts
        report[name]=dict(n=len(ok),rates=[str(mean(z)) for z in zip(*by,strict=True)],scores=changes)
    return dict(methods=KEYS,order=["held","miss","bad","good"],domains=report,source=digest(data))


if __name__=="__main__":
    check(len(sys.argv)==5)
    sys.stdout.buffer.write(wire(review(*[json.loads(Path(p).read_bytes()) for p in sys.argv[1:]])))
