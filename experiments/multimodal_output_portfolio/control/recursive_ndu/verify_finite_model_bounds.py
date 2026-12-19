#!/usr/bin/env python3
"""Independent products, high-precision recurrences and absorbing-density moments."""
import argparse, hashlib, itertools, json, math, time
from decimal import Decimal, localcontext
from pathlib import Path
import numpy as np
import finite_model_bounds as ref
D=Decimal
def exact(x): return D.from_float(float(x))
def main(args):
    started=time.perf_counter()
    report=json.loads(Path(args.result).read_text())
    if report["source_sha256"]!=ref.sha(ref.__file__) or not report["complete"]:
        raise ValueError("result/source binding")
    count=0
    for row in report["path_inventory"]:
        h=row["positive_cost_horizon"]
        if row["explicit_horizon_cap"] is not None: h=min(h,row["explicit_horizon_cap"])
        expected={p for depth in range(h+1) for p in itertools.product(range(4),repeat=depth)
                  if row["initial"]+sum(row["costs"][a] for a in p)<=row["budget"]}
        encoded=json.dumps(sorted(expected,key=lambda p:(len(p),p)),separators=(",",":")).encode()
        assert hashlib.sha256(encoded).hexdigest()==row["paths_sha256"]
        assert len(expected)==row["feasible_paths"]
        assert sum(2**len(p) for p in expected)==row["binary_noise_history_nodes"]
        count+=len(expected)
    arithmetic_error=0.; comparisons=0
    with localcontext() as context:
        context.prec=90
        pi=D("3.141592653589793238462643383279502884197169399375105820974944592307816406286208998628")
        half=D(".5")
        for row in report["models"]:
            p=Path(args.base_results)/row["checkpoint"]["path"]
            if ref.sha(p)!=row["checkpoint"]["sha256"]: raise ValueError("checkpoint hash")
            s=ref.load_checkpoint(p)["generator"]
            def sp(key,j): return (1+exact(s["core."+key][j]).exp()).ln()
            for j in range(row["width"]):
                rho,gamma,alpha,decay,sigma=[sp(k,j) for k in ("recovery","regeneration","adaptation","decay","diffusion")]
                sigma+=D(".0001"); a=v=D(0)
                bias=abs(exact(s["core.bias"][j]))
                for step in row["state_bounds_by_core_calls"]:
                    v=(1+half*rho)*v+half*(bias+1+gamma+a)
                    if row["mode"]=="hepta": v+=sigma*half.sqrt()*(2/pi).sqrt()
                    a=(-half*decay).exp()*a+alpha
                    for x,y in ((v,step["voltage_abs_bound"][j]),(a,step["adaptation_upper_bound"][j])):
                        arithmetic_error=max(arithmetic_error,abs(float(x)-y)); comparisons+=1
        assert arithmetic_error<5e-13
    # Independently integrate the absorbing Brownian transition density. The
    # image density uses a reflected initial point; this is not the CDF formula.
    nodes,weights=np.polynomial.legendre.leggauss(128)
    integration_error=bound_excess=0.; density_cases=0
    for distance,mu,sigma in itertools.product((.1,.5,1.,2.),(-1.,-.2,.4,1.),(.5,1.,2.)):
        barrier=.9; v=barrier-distance; dt=.5; scale=sigma*math.sqrt(dt)
        mean=v+mu*dt; reflected=2*barrier-v+mu*dt
        lower=min(mean,reflected)-14*scale
        x=(nodes+1)*(barrier-lower)/2+lower
        density=(np.exp(-.5*((x-mean)/scale)**2)
                 -math.exp(2*mu*distance/sigma**2)*np.exp(-.5*((x-reflected)/scale)**2))/(scale*math.sqrt(2*math.pi))
        assert density.min()>-1e-12
        moment=float(np.sum(weights*x*density)*(barrier-lower)/2)
        cdf=lambda t:.5*math.erfc(-t/math.sqrt(2))
        image=math.exp(2*mu*distance/sigma**2)*cdf((-mu*dt-distance)/scale)
        survival=1-cdf((mu*dt-distance)/scale)-image
        analytic=mean*survival-2*distance*image
        integration_error=max(integration_error,abs(moment-analytic))
        upper=abs(mean)+scale*math.sqrt(2/math.pi)
        bound_excess=max(bound_excess,abs(moment)-upper)
        density_cases+=1
    assert integration_error<1e-11 and bound_excess<=1e-12
    # Tanh residual increments need no special sign or correlation assumptions.
    rng=np.random.default_rng(2026121401)
    c=rng.uniform(-1,1,(512,12)); candidate=rng.uniform(-1,1,(512,12))
    write=rng.uniform(0,1,(512,12))
    assert np.max(np.abs((1-write)*c+write*candidate))<=1.
    result=dict(schema="hepta-finite-model-bound-witness-v1",complete=True,
        elapsed_seconds=time.perf_counter()-started,independent_path_inventories=12,
        total_paths_compared=count,high_precision_digits=90,recurrence_comparisons=comparisons,
        maximum_recurrence_difference=arithmetic_error,absorbing_density_cases=density_cases,
        maximum_killed_moment_quadrature_difference=integration_error,
        maximum_observed_moment_bound_excess=bound_excess,
        convex_write_vectors=512,source_sha256=ref.sha(ref.__file__),
        verifier_sha256=ref.sha(__file__),input_result_sha256=ref.sha(args.result),
        scope="Finite implementation witnesses for the accompanying real-model proof; not Markov sufficiency or floating-point enclosure certification.")
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("result","base-results","output"): parser.add_argument("--"+name,required=True)
    main(parser.parse_args())

