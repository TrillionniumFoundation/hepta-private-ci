"""Deterministic one-sided constants. Reconstruct both the calibration and the support."""
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from ..student_teacher_exchange import evaluate as e

r,g,x,m,np,check = e.r,e.g,e.x,e.m,e.np,e.check
b,c,p,l = r.b,r.b.c,r.p,r.b.l
HERE = Path(__file__).parent
Q0 = Q(47,55)
EULER = 1024
UNIT = 1<<50
FILES = ("PLAN.md","__init__.py","certificate.py","test_certificate.py","PROOF.md",
         "../student_teacher_exchange/projection.json","../student_teacher_exchange/selection.json",
         "../student_teacher_exchange/train.py","../student_teacher_exchange/generator.py",
         "../student_teacher_exchange/evaluate.py","../student_teacher_predictable/arms.py",
         "../student_teacher_stopping/selection.json","../student_teacher_stopping/law.py",
         "../student_teacher_stopping/calibrate.py","../student_teacher_stopping/bellman.cc",
         "../student_teacher_stopping/policy.py","../student_teacher_response/curve.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def upper(prob):
    return -((-prob*UNIT)//1)


def gain(z):
    check(0<=z<96)
    return Q(2048-55*z,614400)


def prefix_slope():
    check(Q0==x.a.Q0 and len(l.profiles())==8)
    base = [x.multiplier(244,code) for code in x.ALPHABET]
    result = []
    for blind,color in l.profiles():
        def moment(row):
            return sum(v*w for v,w in zip(row,base,strict=True))/96
        a,d = moment(blind),moment(color)
        check(0<d<1<a and Q0*a+(1-Q0)*d==1)
        result.append(a-d)
        for i,code in enumerate(x.ALPHABET):
            boundary = Q0*blind[i]+(1-Q0)*color[i]
            for rate in x.RATES:
                u = Q(rate,256)
                check(boundary*x.multiplier(rate,code)==u*blind[i]+(1-u)*color[i])
    return min(result),result


def coefficients(data):
    constant = None
    rest = 0
    records = []
    check(l.SHORT==479 and m.N==512 and m.B==32)
    for row,rate in zip(data,x.RATES,strict=True):
        steps = l.steps(rate)
        check(row["rate"]==rate and row["steps"]==steps.tolist())
        price = row["short"]["min_price"]
        values = {}
        for t in range(1,l.SHORT+1):
            remaining = l.SHORT+1-t
            needed = price-row["cutoff"][remaining]
            if t*int(steps.max())<needed:
                continue
            values[remaining] = Q(2*needed-t,2*l.GRID)/(Q(rate,256)-Q0)
        check(values and min(values.values())>0)
        value = min(values.values())
        records.append(dict(rate=rate,min_price=price,maximum_left=max(values),
                            feasible=len(values),coefficient=str(value),
                            attained_left=max(j for j,s in values.items() if s==value)))
        rest = max(rest,max(values))
        constant = value if constant is None else min(value,constant)
    return rest,constant,records


def bounds(rest,constant,slope):
    check(0<rest<=l.SHORT and constant>0 and slope>0 and c.BUDGET==Q(1,960))
    bound = rest*sum(gain(z) for z in (0,8,32))/3
    rows = {}
    for z in range(38,96):
        delta = Q0-(1-Q(z,256))
        check(delta>0 and gain(z)<0 and 0<1-slope*delta<1)
        raw = -gain(z)*rest*c.BUDGET/192
        factor = 1/(1+constant*delta/EULER)**EULER
        prefix = (1-delta*slope)**m.B
        rows[z] = dict(no_tilt=upper(raw),suffix=upper(raw*factor),both=upper(raw*factor*prefix))
    totals = {key:Q(sum(row[key] for row in rows.values()),UNIT) for key in next(iter(rows.values()))}
    check(0<totals["both"]<totals["suffix"]<totals["no_tilt"] and gain(37)>0)
    return dict(B=str(bound),M=str(totals["both"]),no_tilt=str(totals["no_tilt"]),
                suffix=str(totals["suffix"]),unit=UNIT,euler=EULER,rows=rows)


def run():
    start = x.source.timestamp()
    files = identity()
    projection,_,(earlier,_,_) = r.sources()
    previous = json.loads((r.HERE/"selection.json").read_bytes())
    check(previous["files"]==r.identity() and projection["cumulative"]==previous["projection"])
    g.tables(projection)
    check(tuple(g.t.t.INTERVALS)==((0,8),(8,32),(32,96)) and m.P==48)
    check(all(gain(z)==Q(int(v),e.UNIT) for z,v in enumerate(e.gain_table()[:96])))
    slope,slopes = prefix_slope()
    dynamic = earlier["methods"][p.DYNAMIC]
    clock = dict(start=p.interval(start))
    noted = x.source.timestamp()
    limits = p.every_limit()
    check(len(limits)==58905)
    with c.library() as (dll,cc):
        check(cc==earlier["compiler"])
        for row in dynamic:
            line = np.asarray(row["cutoff"],dtype=np.int32)
            short,_ = c.intervals(dll,row["rate"],line)
            check(row["short_array"]==p.summarize(short) and row["short"]==p.coverage(short,limits))
    clock["calibration"] = p.interval(noted)
    rest,constant,records = coefficients(dynamic)
    report = bounds(rest,constant,slope)
    check(files==identity())
    clock["all"] = p.interval(start)
    return dict(files=files,rest=rest,C=str(constant),beta=str(slope),slopes=list(map(str,slopes)),
                arms=records,prices=m.K*len(limits),limits=report),clock


if __name__=="__main__":
    result,clock = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,indent=2,sort_keys=True),file=f)
    print(json.dumps(result,indent=2,sort_keys=True))
