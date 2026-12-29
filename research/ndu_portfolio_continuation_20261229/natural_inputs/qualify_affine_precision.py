"""Numerical qualification of the pinned small-gap affine kernel, not a proof."""
import argparse
from decimal import Decimal, localcontext
import json
import math
from pathlib import Path
import sys

import numpy as np
import torch

from text_models import UPSTREAM_SHA256, hcsn_types


def polynomial_remainder_checks():
    records = []
    with localcontext() as context:
        context.prec = 80
        for text in ("-0.0001", "-0.000099", "-0.000001", "-0.000000000001", "0",
                     "0.000000000001", "0.000001", "0.000099", "0.0001"):
            x = Decimal(text)
            exact = (1-(-x).exp())/x if x else Decimal(1)
            approximation = 1-x/2+x*x/6-x*x*x/24
            error = exact-approximation
            upper = abs(x).exp()*abs(x)**4/120
            records.append(dict(gap=text, remainder=str(error), upper=str(upper), passed=0 <= error <= upper))
    return records


def qualified_grid(module, dtype, lower, upper):
    lo, hi = 0., 10.
    for _ in range(80):
        mid = (lo+hi)/2
        if (.625+.5*mid)*math.exp(-2*mid) > .25:
            lo = mid
        else:
            hi = mid
    critical_drive = .825-(lo+hi)/2
    offsets = torch.tensor([0., -1e-10, 1e-10, -1e-8, 1e-8, -1e-6, 1e-6,
                            -1e-4, 1e-4, -1e-3, 1e-3, -.005, .005], dtype=dtype)
    drives = torch.cat((torch.linspace(-8, 8, 257, dtype=dtype), critical_drive+offsets))[:, None]
    times = torch.linspace(-20, 20, 129, dtype=dtype)[None, :]
    q = module.affine_coefficients(drives, times, lower, upper)
    dt = q["dt"].double().numpy()
    row_sum = torch.maximum(q["db"]+q["g"], q["da"]).double().numpy()
    row_excess = float(np.max(row_sum-np.exp(-.5*dt)))
    lower_corner = min(float(q["rb"].min()), float(q["ra"].min()))
    upper_corner = max(float((q["db"]+q["g"]+q["rb"]).max()), float((q["da"]+q["ra"]).max()))
    first = module.affine_coefficients(drives, times, lower*.37, upper*.37)
    second = module.affine_coefficients(drives, times, lower*.63, upper*.63)
    combined = dict(db=second["db"]*first["db"], da=second["da"]*first["da"],
        g=second["db"]*first["g"]+second["g"]*first["da"],
        rb=second["db"]*first["rb"]+second["g"]*first["ra"]+second["rb"],
        ra=second["da"]*first["ra"]+second["ra"])
    composition_error = max(float((combined[key]-q[key]).abs().max()) for key in combined)
    near_count = int((((.5+q["hit"]-.75)*q["dt"]).abs() < 1e-4).sum())
    tolerance = 5e-15 if dtype == torch.float64 else 8e-7
    finite = all(bool(torch.isfinite(value).all()) for value in q.values())
    return dict(dtype=str(dtype), dt_min=lower, dt_max=upper, cases=int(row_sum.size),
        near_branch_count=near_count, signed_row_sum_excess=row_excess,
        minimum_state_corner=lower_corner, maximum_state_corner=upper_corner,
        semigroup_composition_max_abs_error=composition_error, tolerance=tolerance,
        passed=finite and row_excess <= tolerance and lower_corner >= -tolerance and
               upper_corner <= 1+tolerance and composition_error <= tolerance,
        exact_real_semigroup_claim=False, universal_floating_point_proof=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    _, model_type = hcsn_types(args.repo)
    module = sys.modules[model_type.__module__]
    torch.set_num_threads(2)
    result = dict(schema="hepta.hcsn-affine-precision-grid.v1", upstream_sha256=UPSTREAM_SHA256,
        polynomial_remainders=polynomial_remainder_checks(),
        grids=[qualified_grid(module, dtype, lower, 1.) for dtype in (torch.float64, torch.float32)
               for lower in (.05, .0001)])
    result["passed"] = all(item["passed"] for item in result["polynomial_remainders"]+result["grids"])
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(result, allow_nan=False))
    if not result["passed"]:
        raise AssertionError("affine floating-point grid qualification failed")


if __name__ == "__main__":
    main()
