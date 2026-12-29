#!/usr/bin/env python3
"""Exact-arithmetic mathematical checks for the independent v9 specification."""
from __future__ import annotations
import argparse
import json
from fractions import Fraction as F
from pathlib import Path
from cell_v9_oracle import S, Request, evaluate, flatten_tasks, fraction_reference

def quantization_bounds(mode: int) -> dict:
    q = F(1, S)
    dy, dh = 16*q, F(32, 3)*q
    max_residual, max_feature = F(40, 3), F(16, 3)
    gradient = max_residual*dh + max_feature*dy + dy*dh + 2*q
    if mode == 0:
        gradient = F(0)
    elif mode == 3:
        gradient = 17*q
    elif mode == 4:
        gradient += q
    return {"state": 8*q, "trace": F(16, 3)*q, "gradient": gradient,
            "loss": max_residual*dy + dy*dy/2 + 2*q,
            "update": gradient/4 + q}

def check_request(r: Request) -> dict:
    integer = evaluate(r)
    real = fraction_reference(r)
    bounds = quantization_bounds(r.mode)
    differences = {}
    differences["state"] = max(abs(F(integer[i], S)-real["states"][-1][i]) for i in range(2))
    differences["trace"] = max(abs(F(integer[2+2*i+j], S)-real["traces"][-1][i][j])
                               for i in range(2) for j in range(2))
    differences["gradient"] = max(abs(F(integer[6+i], S)-real["gradient"][i]) for i in range(2))
    differences["loss"] = abs(F(integer[8], S)-real["loss"])
    differences["update"] = max(abs(F(integer[11+i], S)-real["updated"][i]) for i in range(2))
    for name, observed in differences.items():
        assert observed <= bounds[name], (r.mode, name, observed, bounds[name])
    return {"mode": r.mode, "n": len(r.rows),
            "error": {k: str(v) for k,v in differences.items()},
            "upper_bound": {k: str(v) for k,v in bounds.items()}}

def matrix_checks(fixtures: dict) -> dict:
    rows = flatten_tasks(fixtures["train"])
    r = Request(1, S//4, 0, 0, rows)
    ref = fraction_reference(r)
    n = len(rows)
    H = [[sum(h[i]*h[j] for h in ref["features"])/n for j in range(2)] for i in range(2)]
    rhs = [sum(h[j]*F(row[2],S) for h,row in zip(ref["features"],rows))/n for j in range(2)]
    target_square = sum(F(row[2],S)**2 for row in rows)/n
    lo = min(H[0][0]-abs(H[0][1]),H[1][1]-abs(H[1][0]))
    hi = max(H[0][0]+abs(H[0][1]),H[1][1]+abs(H[1][0]))
    assert lo > F(23,100) and hi < F(12,25)
    determinant = H[0][0]*H[1][1]-H[0][1]*H[1][0]
    optimum = [(H[1][1]*rhs[0]-H[0][1]*rhs[1])/determinant,
               (H[0][0]*rhs[1]-H[1][0]*rhs[0])/determinant]
    assert all(-1 < v < 1 for v in optimum)
    alpha = sum(rhs)/sum(sum(row) for row in H)
    assert -1 < alpha < 1
    common_floor = (target_square-2*alpha*sum(rhs)+alpha*alpha*sum(sum(row) for row in H))/2
    assert common_floor > F(3,100)
    full_minimum = (target_square-sum(optimum[i]*rhs[i] for i in range(2)))/2
    assert F(0) <= full_minimum < F(1, S*S)
    # The central difference of a quadratic is exactly its derivative.
    point = [S//8,-S//8]
    at_point = fraction_reference(Request(1,0,*point,rows))
    delta_q = 64
    for j in range(2):
        plus, minus = point[:], point[:]
        plus[j] += delta_q
        minus[j] -= delta_q
        upper = fraction_reference(Request(1,0,*plus,rows))["loss"]
        lower = fraction_reference(Request(1,0,*minus,rows))["loss"]
        assert (upper-lower)/(2*F(delta_q,S)) == at_point["gradient"][j]
    return {
        "hessian_exact": [[str(v) for v in row] for row in H],
        "hessian_decimal_display_only": [[float(v) for v in row] for row in H],
        "gershgorin_lower_exact": str(lo), "gershgorin_upper_exact": str(hi),
        "verified_mu_lower": "23/100", "verified_L_upper": "12/25",
        "real_GD_contraction_bound_per_update": "377/400",
        "64_update_contraction_decimal_display_only": float(F(377,400)**64),
        "real_optimum": [str(v) for v in optimum],
        "real_optimum_decimal_display_only": [float(v) for v in optimum],
        "common_direction_optimum": str(alpha),
        "common_direction_loss_floor": str(common_floor),
        "common_direction_loss_floor_decimal_display_only": float(common_floor),
        "full_vector_minimum_loss": str(full_minimum),
        "gradient_central_difference_exact": True,
    }

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fixtures",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    fixtures=json.loads(args.fixtures.read_text())
    train=flatten_tasks(fixtures["train"])
    boundary=tuple((S if k%2 else -S, S if k%3 else -S,
                    8*S if k%5 else -8*S, int(k%11==0)) for k in range(128))
    checks=[]
    for mode in range(5):
        checks.append(check_request(Request(mode,S//4,S//2,-S//3,train)))
        checks.append(check_request(Request(mode,S//4,S,-S,boundary)))
    report={"kind":"exact_Fraction_proof_checks_not_native_execution",
            "matrix":matrix_checks(fixtures),"quantization":checks,
            "all_passed":True}
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"all_passed":True,"matrix":report["matrix"],"quantization_cases":len(checks)},indent=2))

if __name__=="__main__":
    main()
