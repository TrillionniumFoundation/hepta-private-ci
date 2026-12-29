"""Exact rational implications of declared binary64 words; no calibration claim."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct

def ratio(x):
    return {"numerator":str(x.numerator),"denominator":str(x.denominator)}

def bracket(x, places=12):
    scale=10**places
    return {"lower_integer":x.numerator*scale//x.denominator,
            "upper_integer":-((-x.numerator*scale)//x.denominator),"scale":scale}

def derive(declaration):
    if declaration["schema"]!="hepta.ndu-kernel-error-profile.v1":
        raise ValueError("frozen profile schema")
    values={}
    for key in ("delta","rho","lambda","beta","M"):
        word=declaration["binary64_words"][key]
        if len(word)!=16 or any(c not in "0123456789abcdef" for c in word):
            raise ValueError("canonical binary64 word")
        values[key]=Fraction.from_float(struct.unpack(">d",bytes.fromhex(word))[0])
    d,r,lam,b,m=(values[k] for k in ("delta","rho","lambda","beta","M"))
    if not (d>0 and r>lam>=0 and b>=0 and m>0 and b*m<=1):
        raise ValueError("theorem hypotheses")
    horizon=declaration["horizon"]
    if type(horizon) is not int or not 1<=horizon<=39:
        raise ValueError("declared finite horizon")
    contraction=1/(1+d*(r-lam))
    law_lipschitz=m+b*m*m/2
    multiplier=2*law_lipschitz*sum((contraction**k for k in range(1,horizon+1)),Fraction(0))
    target=Fraction(declaration["illustrative_model_regret_budget"])
    if not 0<target<=m:
        raise ValueError("illustrative positive budget")
    fields=dict(contraction=contraction,law_lipschitz=law_lipschitz,
                generation_regret_per_uniform_tv=multiplier,
                sufficient_uniform_tv_for_illustrative_budget=target/multiplier)
    return dict(schema="hepta.ndu-kernel-error-exact-consequences.v1",horizon=horizon,
        assumptions="uniform TV; zero rate and terminal errors; generation only; gamma separate",
        values={k:{"exact":ratio(v),"decimal_bracket":bracket(v)} for k,v in fields.items()},
        actual_sampling_or_calibration=False,native_calls=0,model_calls=0,training_updates=0)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--expected-sha256",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    raw=args.input.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=args.expected_sha256:
        raise ValueError("declared inputs changed")
    result=derive(json.loads(raw))
    result["input_sha256"]=args.expected_sha256
    with args.output.open("x") as handle:
        json.dump(result,handle,sort_keys=True,indent=2,allow_nan=False)
        handle.write("\n")
