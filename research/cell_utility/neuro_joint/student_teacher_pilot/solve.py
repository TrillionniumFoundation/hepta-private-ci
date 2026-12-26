"""Policy lock and full-tree resource bounds at the declared panel law."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys

from . import tree as b

check=b.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","tree.py","test_tree.py","solve.py","test_solve.py",
       "../student_teacher_decide/selection.json","../student_teacher_decide/power.py",
       "../student_teacher_decide/laws.json","../student_teacher_decide/audit.py")
GRID=10**12
KINDS=("hidden","one","independent","sizes")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def rates():
    decision=HERE.parent/"student_teacher_decide"
    record=json.loads((decision/"selection.json").read_bytes())
    check(all(sha256((decision/key).read_bytes()).hexdigest()==v for key,v in record["files"].items()))
    check(record["scale"]==b.SCALE and record["main"]==5)
    table=record["levels"]["5"]["tables"]["hidden"]
    values=table["rates"]
    check(set(values)==set(KINDS) and sha256(bytes.fromhex(table["bits"])).hexdigest()==table["digest"])
    check(all(0<low<=high<b.SCALE for low,high in values.values()))
    check(values["independent"][0]>=values["sizes"][1])
    return values,table["digest"]


def floor(value):
    check(isinstance(value,Q))
    return value.numerator*GRID//value.denominator


def ceil(value):
    return -floor(-value)


def span(low,high):
    check(low<=high)
    return [floor(low),ceil(high)]


def endpoint(values,dimension,interval):
    if dimension=="pilot":
        low=max(Q(0),values[0]["sent"]-values[1]["active"])
        high=min(Q(b.LAST),values[1]["sent"]-values[0]["active"])
    else:
        low,high=(record[dimension] for record in values)
    check(low<=high)
    check(high-low<=2*b.EPOCH*b.LAST*Q(interval[1]-interval[0],b.SCALE))
    return span(low,high)


def certificate(policy,values):
    support=b.monotone(policy)
    states={}
    for kind,interval in values.items():
        rows=[b.summary(policy,p) for p in interval]
        states[kind]={name:endpoint(rows,name,interval) for name in ("declare","active","sent","pilot")}
    return dict(policy=policy,coverage=support,states=states)


def bracket(negative,positive,values):
    h=values["hidden"]
    i=values["independent"]
    check(negative==i[1] and positive==h[0])
    eps_h=b.LAST*Q(h[1]-h[0],b.SCALE)
    eps_i=b.LAST*Q(i[1]-i[0],b.SCALE)
    low,high,ratio=b.search(positive,negative)
    mixed=ratio*low["objective"]+(1-ratio)*high["objective"]
    bound=high["value"]+high["penalty"]*(b.LEVEL+eps_i)+b.EPOCH*(eps_h+eps_i)
    check(high["cost"]<=b.LEVEL and high["objective"]<=mixed<=bound)
    lower=certificate(low["policy"],values)
    chosen=certificate(high["policy"],values)
    for kind in ("independent","sizes"):
        check(chosen["states"][kind]["declare"][1]<=b.LEVEL*GRID)
        p=values[kind][1]
        active=ratio*b.summary(low["policy"],p)["declare"]+(1-ratio)*b.summary(high["policy"],p)["declare"]
        check(active<=b.LEVEL)
    return dict(selected=chosen,other=lower,penalty=str(high["penalty"]),other_penalty=str(low["penalty"]),
                mixed_probability=str(ratio),lower=floor(high["objective"]),mixed_lower=floor(mixed),
                upper=ceil(bound),loss=ceil(bound-high["objective"]),relaxation=ceil(bound-mixed),
                errors=[str(eps_h),str(eps_i)],dual=str(high["value"]))


def fixed(values):
    positive=values["hidden"][0]
    negative=values["independent"][1]
    rows=[]
    winner=None
    for t in range(1,b.LAST+1):
        for threshold in range(t+2):
            policy=b.fixed(t,threshold)
            pos=b.summary(policy,positive)
            neg=b.summary(policy,negative)
            usable=neg["declare"]<=b.LEVEL
            gain=pos["active"]-neg["sent"]
            rows.append(dict(trials=t,threshold=threshold,usable=usable,objective=floor(gain),
                             false=ceil(neg["declare"]),power=floor(pos["declare"])))
            if usable and (winner is None or gain>winner[0]):
                winner=gain,t,threshold
    score,t,threshold=winner
    best=certificate(b.fixed(t,threshold),values)
    return dict(best=best,trials=t,threshold=threshold,lower=floor(score),entries=rows)


def run():
    files=identity()
    values,digest=rates()
    negative=values["independent"][1]
    positive=values["hidden"][0]
    best=bracket(negative,positive,values)
    flat=fixed(values)
    controls={name:certificate(b.fixed(0,j),values) for name,j in (("all",0),("local",1))}
    check(files==identity())
    return dict(files=files,signal=digest,rates=values,epoch=b.EPOCH,limit=b.LAST,alpha=str(b.LEVEL),
                scale=GRID,probability_scale=b.SCALE,adaptive=best,fixed=flat,controls=controls)


if __name__=="__main__":
    wall,cpu=perf_counter_ns(),process_time_ns()
    result=run()
    clock=dict(wall=perf_counter_ns()-wall,cpu=process_time_ns()-cpu)
    with Path(sys.argv[1]).open("x") as file:
        print(json.dumps(clock,sort_keys=True,indent=2),file=file)
    print(json.dumps(result,sort_keys=True,indent=2))
