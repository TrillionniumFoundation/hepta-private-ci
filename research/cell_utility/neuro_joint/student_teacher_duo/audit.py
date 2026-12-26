"""Stdlib check of both simultaneous confidence statements from posted paired frequencies."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import prod
from pathlib import Path

HERE=Path(__file__).parent
UNIT=471859200
GRID=10**9


def check(ok):
    if not ok:
        raise ValueError("independent group check failed")


def verify(raw,active,base,B,M):
    row=raw["proof"]
    counts=raw["frequencies"]
    check(Q(row["B"])==B and Q(row["M"])==M and row["level"]=="1/40")
    check(counts==sorted(counts) and len({(a,b) for a,b,k in counts})==len(counts))
    check(all(type(k) is int and k>0 for a,b,k in counts))
    n=sum(k for a,b,k in counts)
    check(n==row["panels"] and (B*UNIT).denominator==1)
    check(min(a+int(B*UNIT) for a,b,k in counts)>=0)
    observed=Q(sum((a+b)*k for a,b,k in counts),n*UNIT)
    positive=Q(sum(a*k for a,b,k in counts),n*UNIT)
    check(observed==Q(row["average_x"]) and positive==Q(row["average_y"]))
    check(observed-positive==Q(row["omitted"]))
    score=raw["observed"]
    check(observed==Q(score["pairs"]["four_local"]["delta"]))
    check(observed==Q(score["stats"]["four"]["within"])-Q(score["stats"]["local"]["within"]))
    numerator=prod((a+int(B*UNIT))**k for a,b,k in counts)
    def verdict(value):
        denom=UNIT*(B+M+value)
        if denom<0:
            return 1
        return numerator*denom.denominator**n-40*denom.numerator**n
    bound=Q(row["lower"])
    check((GRID*bound).denominator==1 and verdict(bound)>=0 and verdict(bound+Q(1,GRID))<0)
    check((verdict(Q(0))>0)==row["positive"])
    scale=64*10**12
    report=raw["primary"]
    check(list(map(Q,report["admit_rate"]))==[Q(v,scale) for v in active])
    diff=[active[0]-base[1],active[1]-base[0]]
    check(list(map(Q,report["delta_rate"]))==[Q(v,scale) for v in diff])
    low=min(bound*v/scale for v in active)
    check(low==Q(report["lower"]) and report["passed"]==(low>0))
    if min(diff)<0:
        check(report["improvement"] is None)
    else:
        check(Q(report["improvement"])==min(bound*v/scale for v in diff))
    return dict(panels=n,base_lower=str(bound),policy_lower=str(low),passed=low>0)


def run():
    digest=lambda path:sha256((HERE/path).read_bytes()).hexdigest()
    result=json.loads((HERE/"results.json").read_bytes())
    receipt=json.loads((HERE/"decisions.json").read_bytes())
    settings=json.loads((HERE/"selection.json").read_bytes())
    constants=json.loads((HERE/"../student_teacher_tilt/constants.json").read_bytes())
    check(result["receipt"]==digest("decisions.json") and result["clock"]==digest("decisions_runtime.json"))
    check(receipt["seed"]==digest("seed.txt") and result["unit"]==UNIT and result["simultaneous"]=="19/20")
    check(all(digest(p)==v for p,v in receipt["files"].items()))
    check(constants["rest"]==458 and Q(constants["limits"]["B"])==Q(112897,115200))
    check(settings["grid"]==10**12)
    groups={}
    for kind,B in (("hidden",Q(112897,115200)),("one",Q(458,300))):
        info=receipt["groups"][kind]
        check(info["epochs"]==96 and info["windows"]==6144*48 and info["events"]==6144*48*512)
        check(info["network"]["ledger"]["wire"]==145*6144)
        read=lambda name:settings[name]["laws"][kind]["active"]
        groups[kind]=verify(result["groups"][kind],read("checked"),read("control"),B,Q(constants["limits"]["M"]))
        check(groups[kind]["panels"]==6144)
    check(result["passed"]==all(record["passed"] for record in groups.values()))
    return groups


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
