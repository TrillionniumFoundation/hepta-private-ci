"""Independent scalar late roots, moment-value roots, and two-variable optimization."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import time
import traceback

import numpy as np
from scipy.optimize import brentq, minimize

from .conditional import ConditionalController, Profile, solve, target_total


def verify_freeze():
    here = Path(__file__).resolve().parent; repo = here.parents[2]
    raw = (here/"SOURCE_FREEZE.json").read_bytes(); freeze = json.loads(raw)
    for name, digest in freeze["scientific_sources"].items():
        if hashlib.sha256((repo/name).read_bytes()).hexdigest() != digest:
            raise ValueError("frozen source changed: "+name)
    return json.loads((here/"PRE_RUN_PROTOCOL.json").read_text()), hashlib.sha256(raw).hexdigest()


def independent_value(profile, u, v):
    """Two unique scalar Brent roots; symmetric risk from two event moments."""
    dt = profile.dt; alpha = 51*profile.budget/160; den = -math.expm1(-alpha)
    g = lambda t: -math.expm1(-alpha*t)/den
    def h(x):
        log_cosh = abs(x)+math.log1p(math.exp(-2*abs(x)))-math.log(2)
        return (1+dt*profile.discount)*x+dt*profile.utility_curvature*log_cosh
    def inverse(rhs):
        low, high = min(-1., rhs-1), max(1., rhs+1)
        while h(low) > rhs:
            low *= 2
        while h(high) < rhs:
            high *= 2
        return brentq(lambda x:h(x)-rhs, low, high, xtol=5e-14, rtol=8*np.finfo(float).eps)
    cost = profile.service_cost*profile.budget
    early = -(g(u)-1)**2-3*g(u)**2
    late = inverse(-(g(u+v)-1)**2-3*g(u)**2-cost*v)
    delta = profile.deadline_probability; mean = delta*early+(1-delta)*late
    variance = delta*(1-delta)*(early-late)**2; scaled = variance/dt
    penalty = scaled/(math.sqrt(1+scaled)+1)
    return inverse(mean-4*cost*u-profile.risk_weight*dt*penalty)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir",type=Path,required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True,exist_ok=False)
    protocol, freeze_sha = verify_freeze(); spec = protocol["qualification"]
    report = dict(schema="hepta.conditional-ndu-qualification.v1",all_passed=False,
                  source_freeze_sha256=freeze_sha,scalar_cases=[],contexts=[],training_steps=0)
    started = time.perf_counter(); solutions = []
    try:
        for alpha in spec["scalar_alpha"]:
            den = -math.expm1(-alpha); threshold = 2*alpha/den
            costs = [0.,1e-9,.1,.8,threshold*(1-1e-8),threshold,1.2*threshold]
            for cost,u in itertools.product(costs,spec["scalar_early"]):
                remaining = 1-4*u; formula = max(0.,min(target_total(alpha,cost)-u,remaining))
                derivative = lambda v:2*alpha*math.exp(-alpha*(u+v))/den*(1+math.expm1(-alpha*(u+v))/den)-cost
                oracle = (0. if remaining == 0 or derivative(0) <= 0 else remaining
                          if derivative(remaining) >= 0 else brentq(derivative,0,remaining,xtol=5e-15))
                report["scalar_cases"].append(dict(alpha=alpha,cost=cost,u=u,formula=formula,
                                                  brent=oracle,error=abs(formula-oracle)))
        for budget,deadline,price in itertools.product(spec["budget"],spec["deadline"],spec["price"]):
            profile = Profile(budget=budget,deadline_probability=deadline,service_cost=price)
            cold, warm = solve(profile), solve(profile,warm_u=.075)
            row = dict(budget=budget,deadline=deadline,price=price,cold=cold["summary"],
                       warm=warm["summary"],trace=cold["trace"],references=[],slopes=[])
            solutions.append(cold)
            u,v = row["cold"]["u"],row["cold"]["v"]
            row["independent_value_error"] = abs(independent_value(profile,u,v)-row["cold"]["value"])
            row["cold_warm_u_error"] = abs(u-row["warm"]["u"])
            for initial in spec["independent_initial_uv"]:
                result = minimize(lambda uv:-independent_value(profile,*uv),initial,method="SLSQP",
                    bounds=[(0,.25),(0,1)],constraints={"type":"ineq","fun":lambda uv:1-4*uv[0]-uv[1]},
                    options={"maxiter":80,"ftol":1e-12})
                ru = float(np.clip(result.x[0],0,.25)); rv = float(np.clip(result.x[1],0,1-4*ru))
                value = independent_value(profile,ru,rv)
                row["references"].append(dict(uv=[ru,rv],value=value,success=bool(result.success),
                    calls=int(result.nfev),iterations=int(result.nit),message=str(result.message),
                    value_error=abs(value-row["cold"]["value"])))
            controller = ConditionalController(profile)
            for x in spec["slope_early"]:
                step = 2e-6; point = controller.point(x)[2]
                value = lambda t:independent_value(profile,t,controller.late_share(t)[0])
                fd = (value(x+step)-value(x-step))/(2*step)
                row["slopes"].append(dict(u=x,face=point["face"],difference=fd,
                    derivative=point["derivative"],error=abs(fd-point["derivative"])))
            row["passed"] = (row["cold"]["observed_gap_target_passed"] and row["warm"]["observed_gap_target_passed"]
                and row["cold_warm_u_error"] < 2e-10 and row["independent_value_error"] < 1e-11
                and all(x["success"] and x["value_error"] < 2e-7 for x in row["references"])
                and max(x["error"] for x in row["slopes"]) < 2e-6)
            report["contexts"].append(row)
        report["summary"] = dict(contexts=len(report["contexts"]),scalar_cases=len(report["scalar_cases"]),
            max_scalar_error=max(r["error"] for r in report["scalar_cases"]),
            max_independent_value_error=max(r["independent_value_error"] for r in report["contexts"]),
            max_independent_optimizer_error=max(x["value_error"] for r in report["contexts"] for x in r["references"]),
            max_slope_error=max(x["error"] for r in report["contexts"] for x in r["slopes"]),
            max_observed_gap=max(r["cold"]["observed_gap"] for r in report["contexts"]),
            cases_failed=sum(not r["passed"] for r in report["contexts"]))
        report["all_passed"] = (report["summary"]["max_scalar_error"] < 2e-12
                                 and all(r["passed"] for r in report["contexts"]))
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        np.savez_compressed(args.output_dir/"CONDITIONAL_POLICIES.npz",q=np.array([r["q"] for r in solutions]),
            value=np.array([r["summary"]["value"] for r in solutions]),
            z=np.array([r["result"]["z"][0] for r in solutions]),
            late_value=np.array([r["result"]["late_value"][0] for r in solutions]))
        (args.output_dir/"QUALIFICATION.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("scalar_cases","contexts")}),flush=True)
    if not report["all_passed"]:
        raise ArithmeticError("conditional qualification failed; all comparisons retained")


if __name__ == "__main__":
    main()
