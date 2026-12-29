"""Exploratory repricing of the fixed choices, without changing the primary score."""
from fractions import Fraction
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]/"research/hcsn_generation_20261228"


def fixed(actions,comparison,gains):
    steps = 48*192
    unit = 1<<58
    if int(gains["denominator"])!=steps*unit:
        raise ValueError("units")
    success = actions["successes"]-comparison["successes"]
    gap = Fraction(int(gains["net_numerator"]),unit)
    fee = success-gap
    slope = "smaller" if fee>0 else "larger"
    if fee==0:
        slope = "identical" if success==0 else ("always" if success>0 else "never")
    line = dict(extra_successes=success,extra_charges=float(fee),original_total=float(gap),
                positive_at_multiplier=slope,
                tie_multiplier=float(success/fee) if fee else None,
                per_tick_after_repricing={str(x):float((success-x*fee)/steps)
                                           for x in (Fraction(9,10),1,Fraction(11,10),2)})
    if float(gap/steps)!=gains["per_tick"]:
        raise ValueError("original payoff")
    return line


def details():
    data = json.loads((ROOT/"results.json").read_bytes())["final"]
    candidate = data["arms"]["physical"]["metrics"]
    return {k:fixed(candidate,data["arms"][k]["metrics"],v)
            for k,v in data["physical_minus"].items()}


if __name__=="__main__":
    print(json.dumps(details(),sort_keys=True,indent=1,allow_nan=False))
