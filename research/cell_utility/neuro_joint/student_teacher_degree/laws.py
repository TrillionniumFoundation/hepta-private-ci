"""Hypergeometric marginalization of the previous exchangeable flag model."""
import json
from math import comb
from pathlib import Path
import sys

from ..student_teacher_bit import law as a

x,p,check,np = a.x,a.b.p,a.check,a.np
HERE = Path(__file__).parent
DEGREES = (0,1,3,7,15,31,47)
FILES = ("__init__.py","PLAN.md","laws.py","test_laws.py","../student_teacher_bit/lookup.json",
         "../student_teacher_bit/law.py","../student_teacher_bit/solve.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def project(table,total,k,maximum=47):
    check(0<=k<=maximum)
    check(all(len(row)==maximum+1 and sum(row)==total for row in table))
    weights = [[comb(h,j)*comb(maximum-h,k-j) for h in range(maximum+1)] for j in range(k+1)]
    reduced = [[sum(prob*mass for prob,mass in zip(row,coeff,strict=True)) for coeff in weights] for row in table]
    norm = total*comb(maximum,k)
    check(all(sum(row)==norm for row in reduced))
    return norm,reduced


def lookup(rows):
    check(len(rows) in {v+1 for v in DEGREES} and all(len(row)==96 for row in rows))
    mantissa = np.asarray([[v for v,d in row] for row in rows],dtype=np.uint64)
    scale = np.asarray([[d for v,d in row] for row in rows],dtype=np.int32)
    table = np.ldexp(mantissa.astype(a.k.F),-scale)
    check(table.min()>0 and (table.max(axis=1)==1).all())
    return table


def run():
    files = identity()
    original = json.loads((a.HERE/"lookup.json").read_bytes())
    check(original["files"]==a.identity() and original["selected"]==6)
    start = x.source.timestamp()
    den,weights = a.probabilities()
    hist = [a.histogram(rows,den,a.m.B) for rows in weights]
    check(x.digest(json.dumps(hist,separators=(",",":")).encode())==original["histogram"])
    denominator = 132*den**a.m.B
    theta = [sum(row[original["selected"]:]) for row in hist]
    norm,law = a.peer_law(theta,denominator)
    times = dict(full=p.interval(start))
    reports = {}
    previous = None
    for k in DEGREES:
        begin = x.source.timestamp()
        scale,projected = project(law,norm,k)
        data = a.encode(projected)
        model = lookup(data)
        lo,hi = a.risk(hist,denominator,projected,scale)
        if k==0:
            check((model==1).all() and list(map(str,(lo,hi)))==original["prior"])
        if k==47:
            check(json.loads(json.dumps(data))==original["lookup"] and list(map(str,(lo,hi)))==original["exact"])
        reports[k] = dict(risk=[str(lo),str(hi)],lookup=data,bytes=(k+1)*96*10 if k>0 else 0,
                          gain_min=str(previous-hi) if previous is not None else None)
        previous = lo
        times[str(k)] = p.interval(begin)
    check(files==identity())
    times["all"] = p.interval(start)
    return dict(files=files,threshold=original["selected"],degree=reports),times


if __name__=="__main__":
    report,cost = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(cost,indent=2,sort_keys=True),file=f)
    print(json.dumps(report,indent=2,sort_keys=True))
