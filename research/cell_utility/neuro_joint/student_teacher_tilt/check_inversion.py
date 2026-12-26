"""Counterexamples to ignoring the test threshold, plus two exact published endpoints."""
from fractions import Fraction as Q
from math import prod
from pathlib import Path
import json

HERE=Path(__file__).parent
LEVEL=Q(1,20)
ULP=Q(1,10**9)


def check(ok):
    if not ok:
        raise ArithmeticError("invalid inversion")


def example(n,B,M):
    # A two-point Y=X with mean zero. This tests the bound logic, not simulator reachability.
    high=Q(1,2*(n-1))
    low=Q(-1,2)
    p=Q(n-1,n)
    check(p*high+(1-p)*low==0 and -B<=low<0<high<=B)
    all_high=p**n
    check(high-M>0 and all_high>LEVEL)
    check(LEVEL*(B+high)**n<=(B+M)**n)
    return dict(n=n,high=str(high),low=str(low),p=str(p),
                omission_fails_at_least=float(all_high),corrected_passes_all_high=False)


def verify(name,B,M):
    raw=json.loads((HERE.parent/name/"results.json").read_bytes())
    n=raw["primary"]["panels"]
    rows=raw["counts"]
    unit=raw["unit"]
    check(n==sum(w for _,_,w in rows)==6144)
    check(B==Q(raw["primary"]["B"]) and M==Q(raw["primary"]["M"]))
    base=B*unit
    check(base.denominator==1 and min(i+base for i,_,w in rows)>=0)
    numer=prod((i+int(base))**w for i,_,w in rows)
    lower=Q(raw["primary"]["lower"])
    floor=(B+M+lower)*unit
    ceiling=floor+ULP*unit
    check(20*floor.numerator**n<=numer*floor.denominator**n)
    check(numer*ceiling.denominator**n<20*ceiling.numerator**n)
    # Without 20, even the next grid point would be incorrectly accepted.
    check(ceiling.numerator**n<numer*ceiling.denominator**n)
    return dict(name=name,n=n,lower=str(lower),next_rejected=str(lower+ULP))


def run():
    limits=json.loads((HERE/"constants.json").read_bytes())["limits"]
    B,M=Q(limits["B"]),Q(limits["M"])
    return dict(examples=[example(n,B,M) for n in (2,6144)],
                published=[verify("student_teacher_"+k,B,M) for k in ("tilt","confirm")])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
