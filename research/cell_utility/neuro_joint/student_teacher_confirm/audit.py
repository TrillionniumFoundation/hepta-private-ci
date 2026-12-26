"""Check the frozen one-sided bound directly from aggregate frequencies with integer arithmetic."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from math import prod
import json

HERE=Path(__file__).parent


def check(ok):
    if not ok:
        raise ValueError("four-letter evidence mismatch")


def proof(raw,limits):
    sample=raw["primary"]
    unit=raw["unit"]
    rows=raw["counts"]
    B,M=(Q(limits[key]) for key in ("B","M"))
    check(B==Q(sample["B"]) and M==Q(sample["M"]) and sample["level"]=="1/20")
    n=sum(k for a,b,k in rows)
    check(unit==471859200 and n==sample["panels"] and min(k for a,b,k in rows)>0)
    check(all(type(v)==int for row in rows for v in row))
    check(rows==sorted(rows) and len(set((a,b) for a,b,k in rows))==len(rows))
    x=Q(sum((a+b)*k for a,b,k in rows),n*unit)
    y=Q(sum(a*k for a,b,k in rows),n*unit)
    check(x==Q(sample["average_x"]) and y==Q(sample["average_y"]) and x-y==Q(sample["average_omitted"]))
    check(x==Q(raw["comparisons"]["local"]["delta"]))
    check(x==Q(raw["methods"]["four"]["within"])-Q(raw["methods"]["local"]["within"]))
    check((B*unit).denominator==1 and min(a+B*unit for a,b,k in rows)>=0)
    numerator=prod((a+int(B*unit))**k for a,b,k in rows)
    def compare(lower):
        divisor=(B+M+lower)*unit
        if divisor<0:
            return 1
        return numerator*divisor.denominator**n-20*divisor.numerator**n
    lower=Q(sample["lower"])
    check((lower*10**9).denominator==1 and compare(lower)>=0 and compare(lower+Q(1,10**9))<0)
    check(sample["passed"]==(compare(0)>0))
    return dict(panels=n,mean=str(x),groups=len(rows),lower=str(lower),passed=sample["passed"])


def run():
    previous="../student_teacher_tilt/constants.json"
    posted=json.loads((HERE/"results.json").read_bytes())
    locked=json.loads((HERE/"selection.json").read_bytes())
    digest=lambda name:sha256((HERE/name).read_bytes()).hexdigest()
    check(posted["selection"]==digest("selection.json") and posted["runtime"]==digest("runtime.json"))
    check(locked["seed"]==digest("seed.txt") and locked["files"][previous]==digest(previous))
    check(locked["thresholds"]==[1,2,6] and locked["batch"]==16 and locked["panels"]==6144)
    verified=proof(posted,json.loads((HERE/previous).read_bytes())["limits"])
    check(verified["panels"]==6144)
    return verified


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
