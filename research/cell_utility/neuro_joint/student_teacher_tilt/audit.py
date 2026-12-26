"""Verify the published grouped panel statistic using only the Python standard library."""
from fractions import Fraction as Q
from hashlib import sha256
from math import prod
from pathlib import Path
import json

HERE = Path(__file__).parent
UNIT = 48*256*600*64


def check(value):
    if not value:
        raise ValueError("grouped panel certificate mismatch")


def digest(name):
    return sha256((HERE/name).read_bytes()).hexdigest()


def audit(report,selection,constants):
    check(report["selection"]==digest("selection.json") and report["runtime"]==digest("runtime.json"))
    check(selection["seed"]==digest("seed.txt") and selection["files"]["constants.json"]==digest("constants.json"))
    primary = report["primary"]
    n = primary["panels"]
    check(n==selection["panels"]==6144 and selection["devices"]==n*48 and selection["events"]==n*48*512)
    check(report["unit"]==UNIT and primary["level"]=="1/20")
    B,M = (Q(constants["limits"][k]) for k in ("B","M"))
    check(B==Q(primary["B"]) and M==Q(primary["M"]))
    rows = report["counts"]
    check(rows==sorted(rows) and len({(i,j) for i,j,w in rows})==len(rows))
    check(all(type(v)==int for row in rows for v in row))
    check(sum(w for i,j,w in rows)==n and min(w for i,j,w in rows)>0)
    y = Q(sum(i*w for i,j,w in rows),UNIT*n)
    omitted = Q(sum(j*w for i,j,w in rows),UNIT*n)
    check(y==Q(primary["average_y"]) and omitted==Q(primary["average_omitted"]))
    check(y+omitted==Q(primary["average_x"])==Q(report["descriptive"]["delta"]))
    check(y+omitted==Q(report["peer"]["within"])-Q(report["local"]["within"]))
    offset = B*UNIT
    check(offset.denominator==1 and all(i+offset>=0 for i,j,w in rows))
    # Work directly in original panel integers. No binary search or expanded sample.
    whole = prod((i+int(offset))**w for i,j,w in rows)
    def compare(value):
        divisor = (B+M+value)*UNIT
        if divisor<0:
            return 1
        return whole*divisor.denominator**n-20*divisor.numerator**n
    lower = Q(primary["lower"])
    check((lower*10**9).denominator==1)
    check(compare(lower)>=0 and compare(lower+Q(1,10**9))<0)
    check((compare(0)>0)==primary["passed"])
    return dict(groups=len(rows),panels=n,mean=str(y+omitted),lower=str(lower),passed=primary["passed"])


if __name__=="__main__":
    data=[json.loads((HERE/name).read_bytes()) for name in ("results.json","selection.json","constants.json")]
    print(json.dumps(audit(*data),sort_keys=True))
