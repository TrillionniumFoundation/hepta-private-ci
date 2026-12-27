"""Exact Brier comparisons. An element (a,b) represents (a+b*sqrt(2))/(6Q)^2."""
from collections import Counter
from decimal import Decimal,localcontext
from hashlib import sha256
import json
from pathlib import Path
import sys

from sample_calendar import check,wire
from sample_contract import UNIT,collect
from sample_guard import damage,load,project
from sample_review import audit

Q=UNIT
D=6*Q
BOUND=Q*Q//16
CONTROL=("parent","A","B","mean","Jeffreys","iid")
EXTRA=("dependent","guarded")
ALL=("decision",)+CONTROL+EXTRA


def sign(a,b):
    if a==0 or b==0 or a*b>0:
        return (a+b>0)-(a+b<0)
    result=(a*a>2*b*b)-(a*a<2*b*b)
    return result if a>0 else -result


def row(item,op):
    a,b,c=item["y"]
    p=item["parent"]
    x=item["pred"]
    check(all(v in (0,1) for v in (a,b,c)) and 0<p<Q)
    check(item["retained"]==(a!=b) and x==(p if a!=b else a*Q))
    s=a+b
    # Predictions here have denominator D, squared losses have denominator D^2.
    dep=(s+1)*(Q//4)
    guard=op(p,dep,BOUND)
    check(guard==project(p,dep,BOUND) and damage(p,guard)<=BOUND)
    pred=dict(decision=(6*x,0),parent=(6*p,0),A=(D*a,0),B=(D*b,0),mean=(D*s//2,0),
              Jeffreys=((2*s+1)*Q,0),iid=((-3*Q,3*Q),(3*Q,0),(9*Q,-3*Q))[s],
              dependent=(6*dep,0),guarded=(6*guard,0))
    vals={}
    for key,(u,v) in pred.items():
        check(sign(u,v)>=0 and sign(D-u,-v)>=0)
        z=u-D*c
        vals[key]=[z*z+2*v*v,2*z*v]
    event=(("appropriate_retention","missed_adoption") if a!=b
           else ("wrong_adoption","appropriate_adoption"))[a==c]
    check((vals["decision"][0]<vals["parent"][0])==(event=="appropriate_adoption"))
    check((vals["decision"][0]>vals["parent"][0])==(event=="wrong_adoption"))
    check(vals["guarded"][0]<=vals["parent"][0]+D*D//16)
    return dict(event=event,raw=vals,guard=guard,
                guarded_change=damage(p,guard),original_change=damage(p,x))


def summary(rows):
    check(rows)
    totals={}
    mean={}
    for k in ALL:
        a,b=[sum(t["raw"][k][i] for t in rows) for i in (0,1)]
        totals[k]=[a,b]
        with localcontext() as ctx:
            ctx.prec=45
            value=(Decimal(a)+Decimal(b)*Decimal(2).sqrt())/(D*D*len(rows))
            mean[k]=format(value,".12f")
    edges={k:sign(a-totals["decision"][0],b) for k,(a,b) in totals.items() if k!="decision"}
    return dict(n=len(rows),totals=totals,mean=mean,vs=edges,
                events=Counter(t["event"] for t in rows),step_excess=sum(
                    r["raw"]["decision"][0]>r["raw"]["parent"][0]+D*D//16 for r in rows),
                possible_excess=sum(r["original_change"]>BOUND for r in rows),
                max_guarded=max(r["guarded_change"] for r in rows))


def partition(groups,op):
    all_rows={}
    for ix,batch in groups.items():
        for k,record in batch.items():
            check(k not in all_rows)
            all_rows[k]=row(record,op)
    return all_rows


def exercise(native):
    keep,op=load(native)
    cases=[]
    for a in range(2):
        for b in range(2):
            for c in range(2):
                for p in (1,Q//8,Q//2,7*Q//8,Q-1):
                    item=dict(y=[a,b,c],parent=p,pred=p if a!=b else a*Q,retained=a!=b)
                    cases.append(row(item,op))
    result=summary(cases)
    check(set(result["events"].values())=={10} and len(result["events"])==4)
    return result


def run(native,directory,panels):
    from sample_calendar import SITES,prepare
    from sample_contract import ASSIGN
    keep,op=load(native)
    full=prepare(directory)
    check(sha256(wire(full)).hexdigest()==ASSIGN)
    batches={}
    execution={}
    for i,filename in enumerate(panels):
        pack=json.loads(filename.read_bytes())
        r=pack["controller"]
        check(r["ix"]==i and r["program"]!="sim")
        data=collect(i,directory)
        done=audit(r,pack["actor"].encode(),pack["scorer"].encode(),data)
        batches[i]=done["rows"]
        execution[i]={k:v for k,v in done.items() if k!="rows"}
    check(len(batches)==3)
    rows=partition(batches,op)
    batch={i:summary([rows[k] for k in b]) for i,b in batches.items()}
    groups={k:full["rows"][k]["site"] for k in rows}
    delete={s:summary([v for k,v in rows.items() if groups[k]!=s]) for s in SITES}
    total=summary(list(rows.values()))
    pass_loss=all(s["vs"][key]==1 for key in CONTROL for s in [total,*delete.values()])
    return dict(nregistered=48,denominator=D*D,loss_gate=len(rows)==48 and pass_loss,
                overall=total,by_batch=batch,without=delete,
                execution=execution,details=rows,scored=sha256(wire(batches)).hexdigest())


if __name__=="__main__":
    args=list(map(Path,sys.argv[1:]))
    if len(args)==1:
        result=exercise(args[0])
    else:
        check(len(args)==5)
        result=run(args[0],args[1],args[2:])
    sys.stdout.buffer.write(wire(result))
