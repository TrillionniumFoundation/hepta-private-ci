"""Exact population scoring and four-stage precommitted updates. No row reordering by score."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import sys

from lineage_source import check,digest,wire
from reg80_kernel import Q,P,carry,select,load,validate,refs,read,nearest


def population(n,k,bank):
    mass=0
    tally={method:[0,0,0] for method in bank}
    for a,b,d,c in product((0,1),repeat=4):
        counts=[n-k,k]
        mult=1
        for y in a,b,d,c:
            mult*=counts[y]
            counts[y]-=1
        check(mult>=0)
        mass+=mult
        for method,values in bank.items():
            pred=values[4*a+2*b+d]
            loss=(pred-Q*c)**2
            old=(P-Q*c)**2
            tally[method][0]+=mult*loss
            tally[method][1]+=mult*(pred==P)
            tally[method][2]+=mult*(loss>old)
    check(mass==n*(n-1)*(n-2)*(n-3))
    return {m:(F(x,mass*Q*Q),F(y,mass),F(z,mass)) for m,(x,y,z) in tally.items()}


def mean(v):
    return sum(v,F(0))/len(v)


def summary(loss,focus):
    n=len(loss)
    if not n:
        return dict(scored=0,pass_all=False)
    scores={method:mean([r[method] for r in loss]) for method in loss[0]}
    deletion={}
    for name in scores:
        if name==focus:
            continue
        diff=[r[name]-r[focus] for r in loss]
        drops=[(sum(diff)-s)/(n-1) for s in diff] if n>1 else [F(0)]
        deletion[name]=[str(min(drops)),str(max(drops))]
    return dict(scored=n,mean={k:str(v) for k,v in scores.items()},delete=deletion,
                pass_all=all(F(v[0])>0 for k,v in deletion.items() if k!="legacy"))


def staged(fn,panel,windows,pairs):
    counts=[]
    ids=set()
    m=u=0
    previous=[]
    def test(block):
        total={x:0 for x in ("carry","reset","direct","finite")}
        for a,b,d,c in block:
            past=carry(fn,m,u,a)
            blank=carry(fn,0,0,a)
            curr=select(fn,past,b,d)
            reset=select(fn,blank,b,d)
            direct=nearest(1+u+a+b+d,5+m)
            finite=panel["finite"][4*a+2*b+d]
            if m==0:
                check(curr==reset)
            for key,val in zip(total,(curr,reset,direct,finite),strict=True):
                total[key]+=(val-Q*c)**2
        return total
    first=None
    for stage,rounds in enumerate(windows):
        data=[]
        for group in rounds:
            check(len(set(group))==4 and ids.isdisjoint(group))
            ids.update(group)
            data.append(tuple(pairs[k] for k in group))
        if first is None:
            first=data
        check((m,u)==(len(previous),sum(previous)))
        now=test(data)
        retention=test(first)
        counts.append(dict(before=[m,u],n=len(data),new=now,old=retention))
        if stage<3:
            previous.extend(t[0] for t in data)
            m,u=len(previous),sum(previous)
    check(ids==set(pairs))
    results={k:F(sum(row["new"][k] for row in counts[1:]),sum(row["n"] for row in counts[1:])*Q**2)
             for k in counts[0]["new"]}
    delta={key:F(counts[-1]["old"][key]-counts[0]["old"][key],len(first)*Q**2)
           for key in results}
    return results,delta,counts


def evaluate(fn,name,records):
    meta=read("reg80_frame")[name]
    n=len(meta["ids"])
    table=refs(fn,name,read("reg80_lock"))
    stages=read("reg80_calendar")[name]["stages"]
    total={}
    methods=[]
    check(len(records)==len(meta["submissions"]))
    for i,row in enumerate(records):
        check(row["index"]==i)
        if row["status"]!="complete":
            continue
        bits=row["bits"]
        check(len(bits)==n and set(bits)<=set("01"))
        k=bits.count("1")
        values=population(n,k,table)
        outcomes=dict(zip(meta["ids"],map(int,bits),strict=True))
        score,drift,history=staged(fn,table,stages,outcomes)
        total[i]=dict(k=k,forecast={m:[str(x) for x in vs] for m,vs in values.items()},
                      stages=history,new={m:str(x) for m,x in score.items()},drift={m:str(x) for m,x in drift.items()})
        methods.append((i,values,score,drift))
    def report(selected):
        if not selected:
            return dict(scored=0,pass_all=False)
        main=summary([{k:v[0] for k,v in r[1].items()} for r in selected],"finite")
        stages=summary([r[2] for r in selected],"carry")
        changes={k:str(mean([r[3][k] for r in selected])) for k in selected[0][3]}
        repeats={k:[str(mean([r[1][k][j] for r in selected])) for j in (1,2)] for k in table}
        return dict(scored=len(selected),main=main,frequency=repeats,staged=stages,change=changes,
                    stage_pass=stages["pass_all"] and F(changes["carry"])<=0)
    unique={}
    for row in methods:
        unique.setdefault(meta["submissions"][row[0]][1],row)
    return dict(all=report(methods),unique=report(list(unique.values())),
                large=report([x for x in methods if meta["submissions"][x[0]][2]>68]),
                table=table,source=len(records),details=total)


def run(native,labels):
    handles=[]
    fn=load(native,handles)
    counts=validate(fn)
    check(labels["frame"]==digest(read("reg80_frame")))
    scores={name:evaluate(fn,name,rows) for name,rows in labels["records"].items()}
    check(set(scores)=={"multilingual","multimodal"})
    return dict(labels=digest(labels),inputs=counts,scores=scores,
                population_pass=all(x[k].get("main",{}).get("pass_all",False)
                                    for x in scores.values() for k in ("all","unique")),
                stage_pass=all(x["all"].get("stage_pass",False) for x in scores.values()))


if __name__=="__main__":
    source=json.loads(Path(sys.argv[2]).read_bytes())
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]),source)))
