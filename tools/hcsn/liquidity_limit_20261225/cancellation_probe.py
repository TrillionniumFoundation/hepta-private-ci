"""Compare literal f64 Eq12 cancellation with the qualified native evaluator."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import mpmath as mp
from validate import BASE, invoke, oracle

def literal_boundary(row):
    r, delta, alpha, tax, coupon, principal, sigma, liquidity, maturity = row
    s2=sigma*sigma
    rate=r+liquidity
    a=(r-delta-s2/2)/s2
    z=math.sqrt(a*a+2*r/s2)
    zq=math.sqrt(a*a+2*rate/s2)
    eta=z-a
    s=sigma*math.sqrt(maturity)
    normal=lambda x:math.erfc(-x/math.sqrt(2))/2
    def B(y):
        return (normal(y*s)-math.exp((z*z-y*y)*s*s/2)*normal(-z*s))/(z+y)
    c=coupon/maturity
    gap=principal/maturity-c/rate
    discount=math.exp(-rate*maturity)
    cost=(1-tax)*coupon+(1-discount)*gap
    bs=B(-zq)+B(zq)
    return (cost/eta+discount*gap*(B(-a)+B(a))+c/rate*bs)/(delta/(eta-1)+alpha/maturity*bs)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--binary",required=True,type=Path)
    parser.add_argument("--frozen-binary",required=True,type=Path)
    parser.add_argument("--output",type=Path,default=Path(__file__).with_name("CANCELLATION.json"))
    args=parser.parse_args()
    mp.mp.dps=100
    rows=[]
    for liquidity in [.01,.002,.001,1e-6,1e-8,1e-10,1e-12,1e-14,0.]:
        physical=BASE.copy()
        physical[7]=liquidity
        row=physical+[.05]
        expected=oracle(list(map(mp.mpf,row)))[0]
        native=invoke(args.binary,[row])[0]["values"][0]
        code,_=invoke(args.frozen_binary,[row],check=False)
        observed={"liquidity":liquidity,"reference_boundary":float(expected),"native_boundary":native,
            "native_absolute_error":float(abs(mp.mpf(native)-expected)),"frozen_returncode":code}
        try:
            literal=literal_boundary(physical)
            observed.update(literal_f64_boundary=literal,
                            literal_f64_absolute_error=float(abs(mp.mpf(literal)-expected)))
        except ZeroDivisionError:
            observed["literal_f64_error"]="zero denominator at the removable q=r limit"
        rows.append(observed)
    result={"schema":"hepta.hcsn.zero-liquidity.cancellation.v1","rows":rows,
        "validator_sha256":hashlib.sha256(Path(__file__).with_name("validate.py").read_bytes()).hexdigest(),
        "probe_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "binary_sha256":hashlib.sha256(args.binary.read_bytes()).hexdigest(),
        "frozen_binary_sha256":hashlib.sha256(args.frozen_binary.read_bytes()).hexdigest(),
        "scope":"The literal Eq12 f64 calculation is a diagnostic reference. Frozen R22 already uses stable integral kernels; its actual defect addressed here is domain rejection below 0.002, not the literal formula's cancellation."}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
