"""Standard-library checks for the published records and exact witness inequalities."""
from pathlib import Path
from fractions import Fraction
import json

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def check(ok):
    if not ok:
        raise ArithmeticError("inconsistent result")


def verify():
    model = read("WEIGHTS")
    forward = read("SYNTHETIC")
    evidence = read("REDUCTION")
    counter = read("COUNTEREXAMPLE")
    quad = read("QUADRATIC")
    clock = read("TIMING")
    check(evidence["primary"] == 48 and evidence["horizon"] == 96 and len(model)==3)
    check(len(evidence["heads"])==7 and len(evidence["cases"])==10)
    check(forward["native"]["source_sha256"]==counter["native"]["source_sha256"])
    check(forward["native"]["pairs"]==175964160)
    for w,s,v,q,c in zip(model,forward["records"],evidence["records"],quad["records"],counter["results"],strict=True):
        name = v["size"]
        check(name==w["size"]==s["name"]==q["size"]==c["size"])
        check(clock["physical"][name]>0 and clock["eval"][name]["48"]["calls"]==7)
        for r in evidence["orders"]:
            policy = v["realizations"][str(r)]
            size = w["orders"][str(r)]["scalars"]
            check(size==r*r+60*r+924 and policy["bytes"]==8*size)
            cert = policy["stability"]
            check(cert["certified"] and int(cert["numerator"]) < int(cert["denominator"]))
            check(policy["response_resume_bitwise"] and policy["witness_roundoff"]<1.e-10)
            check(policy["observed_linear_peak"]<=policy["linear_bound"]["peak"]+1.e-10)
            scores = policy["physical"]
            check(scores["peak"]==max(scores["by_case"])==max(scores["by_head"]))
        check(v["realizations"]["48"]["physical"]["failed_cases"] == 6)
        check(q["diagnostics"]["first_order_gap"]<1.e-9 and q["tensor_bytes"]==44*48*48*8)
        for tag in ("affine_first","affine_32","quadratic_first","quadratic_32"):
            d = c[tag]
            rx = [0,2,-2,1,-1]
            for power in range(3 if tag.startswith("quadratic") else 2):
                check(sum(k*(i**power) for i,k in zip(rx,d["weights"],strict=True))==0)
            err = abs(sum(v*Fraction(x) for x,v in zip(d["values"],d["weights"],strict=True)))
            cert = err/sum(abs(k) for k in d["weights"])
            check(cert==Fraction(int(d["numerator"]),int(d["denominator"])))
            check((cert>Fraction(1,100))==d["exceeds_cent"])
        check(c["affine_first"]["exceeds_cent"] and c["quadratic_32"]["exceeds_cent"])
        print(name,"checked")


if __name__=="__main__":
    verify()
