"""Lock a grid and integer policy from the four synthetic laws before old replay."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys
import zlib

from . import dynamic as d
from ..student_teacher_decide import train as previous
from ..student_teacher_roc import train as bit

g,a,check=d.g,previous.a,d.check
HERE=Path(__file__).parent
GRID=10**12
LEVEL=Q(1,20)
FILES=("PLAN.md","__init__.py","grid.py","dynamic.py","test_dynamic.py","train.py","test_train.py",
       "../student_teacher_decide/laws.json","../student_teacher_decide/train.py",
       "../student_teacher_roc/selection.json","../student_teacher_roc/train.py")
PENALTY=2*g.N*g.M*a.EPS


def identity():
    return {file:sha256((HERE/file).read_bytes()).hexdigest() for file in FILES}


def start():
    return perf_counter_ns(),process_time_ns()


def elapsed(mark):
    return dict(cpu=process_time_ns()-mark[1],wall=perf_counter_ns()-mark[0])


def lo(v):
    return (v.numerator*GRID)//v.denominator


def hi(v):
    return -lo(-v)


def encode(outcomes):
    return {key:[lo(lower),hi(upper)] for key,(lower,upper) in outcomes.items()}


def metadata(raw):
    return dict(bytes=len(raw),digest=sha256(raw).hexdigest(),zlib=len(zlib.compress(raw,9)))


def assess(model,actions):
    scores={}
    info={}
    for name,row in zip(a.KINDS,model["masses"],strict=True):
        probabilities=d.rates(row,model["total"])
        point=d.trace(actions,model["k"],[probabilities]*g.M)
        scores[name]=d.summary(point,a.EPS)
        info[name]=dict(measures=encode(scores[name]),missing=point[-1],
                        rates=metadata(b"".join(j.to_bytes(15,"little") for j in probabilities)))
    low=scores["hidden"]["active"][0]-scores["independent"]["sent"][1]
    high=scores["hidden"]["active"][1]-scores["independent"]["sent"][0]
    valid=all(scores[name]["declare"][1]<=LEVEL for name in ("independent","sizes"))
    return info,low,high,valid


def trial(rows,base):
    mark=start()
    model=g.projection(rows,base)
    costs=dict(partition=elapsed(mark))
    mark=start()
    actions,bound=d.optimize(model)
    costs["relaxation"]=elapsed(mark)
    mark=start()
    info,low,high,valid=assess(model,actions)
    costs["forward"]=elapsed(mark)
    upper=bound+PENALTY
    check(low<=upper)
    k=model["k"]
    width=2*k+1
    bands=[actions[j:j+width] for j in range(0,len(actions),width)]
    monotone=all(row==bytes(sorted(row)) for row in bands)
    record=dict(base=base,radius=k,table=metadata(model["payload"]),policy=metadata(actions),
                elevated=hi(upper),lower=lo(low),upper=hi(high),admitted=valid,mechanisms=info,
                start=actions[k],monotone=monotone,
                low_tail=[hi(Q(v,model["total"])) for v in model["low"]],
                high_tail=[hi(Q(v,model["total"])) for v in model["high"]])
    return record,costs,actions,model["payload"],low,upper


def run(raw):
    mark=start()
    files=identity()
    prior=json.loads((bit.HERE/"selection.json").read_bytes())
    check(prior["files"]==bit.identity() and prior["scale"]==GRID)
    rows=previous.load(raw)
    known=Q(prior["lower"],GRID)
    accepted=dict(base=None,lower=known)
    receipts={}
    timings={}
    ceiling=Q(g.N)
    for base in g.BASES:
        item,costs,actions,payload,value,upper=trial(rows,base)
        receipts[base]=item
        timings[str(base)]=costs
        ceiling=min(ceiling,upper)
        if item["admitted"] and value>accepted["lower"]:
            accepted=dict(base=base,lower=value,actions=actions,payload=payload)
        print(base,item["admitted"],item["lower"],item["elevated"],file=sys.stderr,flush=True)
    low=accepted["lower"]
    check(identity()==files and low<=ceiling)
    result=dict(files=files,scale=GRID,binary=prior["lower"],binary_upper=prior["upper"],
                variation=str(a.EPS),penalty=str(PENALTY),precision=g.S,selected=accepted["base"],
                lower=lo(low),upper=hi(ceiling),gap=hi(ceiling-low),trials=receipts)
    body=accepted.get("payload",b"")+accepted.get("actions",b"")
    result["packet"]=metadata(body)
    timings["full"]=elapsed(mark)
    return result,body,timings


if __name__=="__main__":
    record,packet,clock=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as timing,Path(sys.argv[3]).open("xb") as out:
        out.write(packet)
        print(json.dumps(clock,sort_keys=True,indent=2),file=timing)
    print(json.dumps(record,sort_keys=True,indent=2))
