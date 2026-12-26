"""At most 16 probe payments including any final verification. Use only the posted model laws."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from . import lifetime as a

k,t,f,s,N,M,D,S,HERE,check=a.k,a.t,a.f,a.s,a.N,a.M,a.D,a.S,a.HERE,a.check
G=t.GRID
KINDS=f.s.a.KINDS
NEG=f.c.CONDITIONS
FILES=("PLAN.md","__init__.py","fit.py","test_fit.py","lifetime.cc","lifetime.py","test_lifetime.py",
       "../student_teacher_pollution/worst.cc","../student_teacher_pollution/kernel.py",
       "../student_teacher_pollution/solve.py","../student_teacher_pollution/results.json",
       "../student_teacher_duo/selection.json","../student_teacher_duo/fit.py")
ONE=[G,G]


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def span(interval):
    return [t.lo(interval[0]),t.hi(interval[1])]


def product(x,y):
    return [x[0]*y[0]//G,(x[1]*y[1]+G-1)//G]


def add(x,y):
    return [x[0]+y[0],x[1]+y[1]]


def resource(laws):
    h=laws["hidden"]["active"]
    i=laws["independent"]["sent"]
    return [h[0]-i[1],h[1]-i[0]]


def probabilities(laws):
    out={}
    total=f.t.a.TOTAL
    cumulative={name:0 for name in KINDS}
    for j in range(2*k.K,-2*k.K-1,-1):
        mass={name:row["totals"][j+2*k.K] for name,row in laws.items()}
        if not any(mass.values()):
            continue
        check(min(mass.values())>0)
        for name in KINDS:
            cumulative[name]+=mass[name]
        out[j]={name:span((max(Q(0),Q(x,total)-f.EPS),min(Q(1),Q(x,total)+f.EPS)))
                for name,x in cumulative.items()}
    check(set(cumulative.values())=={total})
    return out


def worst(v,q):
    check(0<=q<=D)
    lower,upper=(max(v[key][j] for key in NEG) for j in (0,1))
    return [(q*G+(D-q)*lower)//D,(q*G+(D-q)*upper+D-1)//D]


def measure(trace,tail,m,extra):
    check(1<=m<=M-extra)
    accept,decline,miss=trace
    check(sum(accept)+sum(decline)+miss==S and accept[0]==decline[0]==0)
    def bounds(low,high,cap):
        return span((max(Q(0),Q(low,S)-M*cap*f.EPS),min(Q(cap),Q(high+cap*miss,S)+M*cap*f.EPS)))
    trigger=sum(accept[:m+1])
    paid=sum(min(j,m)*(yes+no) for j,(yes,no) in enumerate(zip(accept,decline,strict=True)))
    length=[sum(accept[j]*f.l.total(tail,N-j-extra)[index] for j in range(1,m+1)) for index in (0,1)]
    return dict(suggest=bounds(trigger,trigger,1),initial=bounds(paid,paid,m),
                capacity=bounds(*length,N-1-extra))


def prepare(tapes):
    return {(extra,m):{name:measure(trace,tail,m,extra) for name,(trace,tail) in tapes.items()}
            for extra in (0,1) for m in range(1,M+1-extra)}


def account(observed,extra,gates):
    records={}
    for name,stats in observed.items():
        check(extra or gates[name]==ONE)
        charge=stats["suggest"] if extra else [0,0]
        active=product(stats["capacity"],gates[name])
        records[name]=dict(active=active,declare=product(stats["suggest"],gates[name]),
                           pilot=stats["initial"],verify=charge,sent=add(add(charge,stats["initial"]),active))
    return records


def optimize(extra,prepared,triggers,thresholds,q):
    counts=dict(total=0,within_risk=0,eligible=0)
    winner=None
    rank=None
    gates=thresholds if extra else {None:{name:ONE for name in KINDS}}
    tests={h:worst(p,q) for h,p in gates.items()}
    for m in range(1,M+1-extra):
        parent=span(triggers[m])
        stats=prepared[extra,m]
        for h,gate in gates.items():
            counts["total"]+=1
            risk=product(parent,tests[h])
            if risk[1]*20>G:
                continue
            counts["within_risk"]+=1
            value=product(stats["one"]["capacity"],gate["one"])[0]
            if value<60*G:
                continue
            counts["eligible"]+=1
            positive=product(stats["hidden"]["capacity"],gate["hidden"])[0]
            negative=product(stats["independent"]["capacity"],gate["independent"])[1]
            fee=stats["independent"]["initial"][1]+extra*stats["independent"]["suggest"][1]
            order=(positive-negative-fee,value,-m,h if extra else 0)
            if rank is None or order>rank:
                rank=order
                rows=account(stats,extra,gate)
                check(resource(rows)[0]==order[0])
                winner=dict(extra=extra,timeout=m,threshold=h,risk=risk,trigger=parent,
                            validation=gate,validation_worst=tests[h],laws=rows,resource=resource(rows))
    return dict(counts=counts,winner=winner)


def solve(q,prepared,hard,triggers,thresholds):
    methods={tag:optimize(extra,prepared,triggers,thresholds,q) for extra,tag in enumerate(("direct","check"))}
    legal=[key for key,v in methods.items() if v["winner"] is not None and v["winner"]["resource"][0]>=0]
    preferred=max(legal,key=lambda key:methods[key]["winner"]["resource"][0]) if legal else None
    for value in methods.values():
        item=value["winner"]
        if item is not None:
            capped=account(hard[item["extra"],item["timeout"]],item["extra"],item["validation"])
            item["hard"]=dict(laws=capped,resource=resource(capped))
    return dict(selected=preferred,methods=methods)


def begin(raw,base,body):
    models,policy=s.scenarios(raw,base,body)
    weights=t.previous.load(raw)
    steps=list(struct.unpack_from("<"+"h"*t.a.N,body))
    laws=f.movement(weights,k.K,steps)
    check(KINDS==("hidden","one","independent","sizes"))
    traces={name:f.d.trace(policy,k.K,[v["row"]]*M) for name,v in laws.items()}
    return models["selected"],policy,laws,traces,probabilities(laws)


def history(laws,traces,width):
    if width>0:
        return prepare({key:(traces[key],f.l.survival(f.l.backward(row["row"],width,N-1),f.EPS))
                        for key,row in laws.items()})
    return prepare({key:(traces[key],f.l.exact(N-1,1)) for key in laws})


def run(raw,base,body):
    files=identity()
    start=t.start()
    model,policy,laws,traces,thresholds=begin(raw,base,body)
    hard=prepare({name:(trace,f.l.exact(N-1,8)) for name,trace in traces.items()})
    records={}
    costs=dict(setup=t.elapsed(start),trials={})
    with k.compiled() as (kernel,prior),a.compiled() as (fn,binary):
        for q in a.DELTAS:
            mark=t.start()
            triggers=a.risks(kernel,policy,model,q)
            c,bound,adjacent=a.choose(fn,model,q)
            report=solve(q,history(laws,traces,c),hard,triggers,thresholds)
            report.update(duration=span(bound),threshold=c,
                          next_duration=span(adjacent) if adjacent else None,unmodified=span(triggers[M]))
            costs["trials"][str(q)]=t.elapsed(mark)
            records[q]=report
            print(q,c,report["selected"],[(w["winner"] or {}).get("resource")
                  for w in report["methods"].values()],file=sys.stderr,flush=True)
        main=records[a.MAIN]
        controls={}
        if main["selected"]:
            chosen=main["methods"][main["selected"]]["winner"]
            for q in a.DELTAS:
                result,_=k.run(kernel,a.shorten(policy,chosen["timeout"]),model["rows"],False,q)
                risk=s.interval(result,model["error"],False)
                limit=a.lifetime(fn,model,q,main["threshold"],N-1) if main["threshold"] else (Q(1),Q(1))
                check_rate=worst(chosen["validation"],q)
                controls[q]=dict(trigger=span(risk),check=check_rate,risk=product(span(risk),check_rate),
                                 duration=span(limit))
            check(controls[a.MAIN]["risk"]==chosen["risk"])
    check(files==identity())
    costs["total"]=t.elapsed(start)
    return dict(files=files,main=a.MAIN,denominator=D,grid=G,thresholds=len(thresholds),compiler=prior,
                lifetime=binary,results=records,sensitivity=controls),costs


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
