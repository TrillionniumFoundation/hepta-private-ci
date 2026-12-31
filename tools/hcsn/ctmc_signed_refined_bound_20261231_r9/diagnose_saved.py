#!/usr/bin/env python3
"""Reproduce saved-bound arithmetic; no scientific model imports or transform calls.
Created after the two original inline diagnostics. This source has not been run.
"""
import argparse, hashlib, json, time
from decimal import Decimal, localcontext, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction as F
from pathlib import Path

R7_SHA="4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612"
R8_SHA="9bb02045eacf761508aa5c3f5320ea2946c7ec52009fc18a2e158408170a2d4f"

def display(x, rounding=ROUND_CEILING):
    with localcontext() as context:
        context.prec=35
        context.rounding=rounding
        return str(Decimal(x.numerator)/Decimal(x.denominator))

def load(path, expected):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("Saved input hash mismatch")
    return json.loads(raw)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--r7", required=True)
    ap.add_argument("--r8", required=True)
    ap.add_argument("--output", required=True)
    a=ap.parse_args()
    start=time.monotonic()
    destination=Path(a.output)
    if destination.exists():
        raise ValueError("Output exists; do not overwrite an earlier identity")
    old=load(a.r7,R7_SHA); r=load(a.r8,R8_SHA)
    old={x["name"]:x for x in old["rows"]}
    result={"scope":"Reproduction of fixed saved Fraction arithmetic only",
            "new_core_calls":0,"raw_input_sha256":{"r7":R7_SHA,"r8":R8_SHA},
            "full_band":[],"low_band":[]}
    for row in r["rows"]:
        source=old[row["name"]]
        ids=row["selected_leaf_ids"]
        low=[i for i in ids if F(source["nodes"][i]["right"])<=256]
        high=[i for i in ids if F(source["nodes"][i]["left"])>=256]
        if len(low)+len(high)!=row["leaf_count"]:
            raise ValueError("Original Lambda partition")
        for ch in ("fresh","mixed"):
            p=row["preparation"][ch]
            factor_low=F(p["low_frequency_time_derivative_K"][0])/F(p["weighted_integral"][1])
            factor_high=F(p["low_frequency_time_derivative_K"][1])/F(p["weighted_integral"][0])
            def weighted_s(nodes, first_derivative=False):
                total=F(0)
                for i in nodes:
                    n=source["nodes"][i]
                    half=(F(n["right"])-F(n["left"]))/2
                    term=F(n["evidence"][ch]["M2_upper"])*half**3/3
                    total+=term*(F(1,2)+F(n["right"]) if first_derivative else 1)
                return total
            def k2(nodes):
                return factor_high*sum(((F(1,4)+F(source["nodes"][i]["right"])**2)
                     *F(source["nodes"][i]["local"][ch][1]) for i in nodes),F(0))
            full=k2(ids)
            result["full_band"].append({
                "configuration":row["name"],"channel":ch,
                "factor_from_saved_K_W_interval":[display(factor_low,ROUND_FLOOR),display(factor_high)],
                "K2_upper":display(full),
                "time_quadratic_fee_upper":display(full*F(3,640)**2/2),
                "slope_frequency_error_fee_after_one_bisection_upper":display(factor_high*weighted_s(ids,True)/4*F(3,640)),
                "frequency_S_quarter_upper":display(F(p["frequency_taylor_S"][1])/4),
                "time_quadratic_fee_alone_over_gate":full*F(3,640)**2/2>F(1,50)})
            kl=k2(low)
            fee=kl*F(3,640)**2/2
            high_fee=factor_high*sum((F(source["nodes"][i]["local"][ch][1]) for i in high),F(0))
            result["low_band"].append({
                "configuration":row["name"],"channel":ch,
                "low_parent_count":len(low),"high_parent_count":len(high),
                "new_center_jet_count":2*len(low),"K2_low_upper":display(kl),
                "quadratic_time_fee_upper":display(fee),
                "unresolved_high_band_value_fee_upper":display(high_fee),
                "sum_fixed_time_and_high_fees_upper":display(fee+high_fee),
                "frequency_value_remainder_uniform_upper_after_bisection":display(factor_high*weighted_s(low)/4),
                "slope_frequency_remainder_fee_upper_after_bisection":display(factor_high*weighted_s(low,True)/4*F(3,640))})
    result["seconds"]=time.monotonic()-start
    destination.write_text(json.dumps(result,indent=2)+"\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
