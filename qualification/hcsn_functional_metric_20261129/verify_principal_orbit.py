"""Check both endpoints of the actual #7284 principal family and its wire gain."""
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

PIN = "fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pricing", type=Path)
    args = parser.parse_args()
    source = args.pricing.read_bytes()
    if hashlib.sha256(source).hexdigest() != PIN:
        raise ValueError("pricing.py source mismatch")
    spec = importlib.util.spec_from_file_location("hcsn_original_prices", args.pricing)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    base = module.Contract()
    rows = {}
    for scale in (.72, 1., 1.28):
        contract = replace(base, principal=scale*base.principal)
        law = module.Prices(contract)
        recovery = contract.recovery * law.boundary / contract.maturity
        principal_slack = law.par-recovery
        coupon_slack = law.c/law.q-recovery
        if min(law.boundary, principal_slack, coupon_slack) <= 0:
            raise ArithmeticError("principal segment incomplete")
        rows[str(scale)] = dict(boundary=law.boundary,per_bond_recovery=recovery,
                                par_slack=principal_slack,coupon_slack=coupon_slack)
    low, mid, high = (rows[key]["boundary"] for key in ("0.72","1.0","1.28"))
    g = (high-low)/(2*mid)
    print(json.dumps(dict(rows=rows,pinned_source_sha256=PIN,log_wire_gain=g,
                          max_abs_wire_derivative=2*g/(1+math.sqrt(1-g*g)),
                          min_log_wire=math.log1p(-g),max_log_wire=math.log1p(g),
                          midpoint_error=abs((high+low)/2-mid)), indent=2))
if __name__=="__main__":
    main()
