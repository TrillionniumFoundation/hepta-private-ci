"""Exact rational checks supplementing the NDU theorem and counterexamples.

No data, checkpoint, optimizer, gradient, model or native invocation is used.
"""
from fractions import Fraction as F
from pathlib import Path
from math import isqrt
from decimal import Decimal, localcontext
import hashlib
import json
import os
import time

ROOT = Path(__file__).resolve().parent
BETA = F.from_float(0.1)


def record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def decimal(value):
    with localcontext() as ctx:
        ctx.prec = 70
        return str(Decimal(value.numerator)/Decimal(value.denominator))


def save(path, value):
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def sqrt_interval(value, digits=40):
    assert value >= 0
    scale = 10**digits
    lower_word = isqrt(value.numerator*scale*scale//value.denominator)
    lower = F(lower_word, scale)
    upper = lower if lower*lower == value else F(lower_word+1, scale)
    assert lower*lower <= value <= upper*upper
    return lower, upper


def ln2_interval(terms=32):
    x = F(1, 3)
    lower = 2*sum((x**(2*k+1)/F(2*k+1) for k in range(terms)), F(0))
    tail_upper = 2*x**(2*terms+1)/(F(2*terms+1)*(1-x*x))
    return lower, lower+tail_upper


def two_value_moments(first, rest, p):
    return p*first+(1-p)*rest, p*(1-p)*(first-rest)**2


def run():
    sources = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
               for name in ("verify_ndu_structure.py", "NDU_GLOBAL_OPTIMIZATION_ZH.md")}
    declaration = {"schema":"hepta.ndu-structure.rational-protocol.v1", "sources":sources,
        "beta_binary64_exact":record(BETA), "epsilon":1,
        "uniform_populations":[2,1000,3498,4097,4098],
        "safe_beta":record(F(1,64)), "nonuniform_probability":["1/10","1/5","7/10"],
        "coordinate_counterexample":{"n":1000,"first_before":-1,"first_after":0,"all_others":-100},
        "curvature_counterexample":{"n":1000,"first_loss":"log(1+exp(-theta))",
                                    "other_loss":100,"theta":0,"lambda":"1/4096"},
        "model_calls":0,"gradient_calls":0,"checkpoint_reads":0,"numerical_optimizer_calls":0}
    save(ROOT/"PROTOCOL.declared.json", declaration)
    started = time.monotonic(); cpu = time.process_time()
    result={"schema":"hepta.ndu-structure.rational-result.v1","status":"STARTED",
            "model_calls":0,"gradient_calls":0,"checkpoint_reads":0,"numerical_optimizer_calls":0,
            "protocol_sha256":hashlib.sha256((ROOT/"PROTOCOL.declared.json").read_bytes()).hexdigest()}
    try:
        threshold=[]
        for n in declaration["uniform_populations"]:
            bound = F(1,n-1)
            admissible = F(1,64)**2 <= bound
            assert admissible == (n<=4097)
            threshold.append({"n":n,"threshold_squared":record(bound),"beta_1_64_admissible":admissible,
                              "beta_binary64_0_1_admissible":BETA*BETA<=bound})
        result["uniform_thresholds"]=threshold
        probabilities=[F(v) for v in declaration["nonuniform_probability"]]
        assert sum(probabilities)==1
        threshold_sq=min(p/(1-p) for p in probabilities)
        assert threshold_sq==F(1,9) and F(1,4)**2<threshold_sq<F(1,2)**2
        result["nonuniform_threshold_squared"]=record(threshold_sq)

        p=F(1,1000)
        m0,v0=two_value_moments(F(-1),F(-100),p)
        m1,v1=two_value_moments(F(0),F(-100),p)
        d=m1-m0; A=1+v1; B=1+v0
        C=BETA*BETA*(A-B)**2/(d*d)-A-B
        assert A>B>0 and d>0 and C>0 and C*C>4*A*B
        loA,hiA=sqrt_interval(A);loB,hiB=sqrt_interval(B)
        delta_lower=d-BETA*(hiA-loB);delta_upper=d-BETA*(loA-hiB)
        assert delta_lower<=delta_upper<0
        result["ordered_result_counterexample"]={
            "coordinate_improvement":1,"mean_improvement":record(d),
            "C_positive":C>0,"C_squared_gt_4AB":C*C>4*A*B,
            "NDU_delta_lower":record(delta_lower),"NDU_delta_upper":record(delta_upper),
            "NDU_delta_decimal_interval":[decimal(delta_lower),decimal(delta_upper)]}
        centered=(1-p)*100
        assert BETA*centered>0 and (BETA*centered)**2 > A
        result["negative_coordinate_derivative_proven"]=True

        ell_lo,ell_hi=ln2_interval()
        assert F(69,100)<ell_lo<ell_hi<F(7,10)
        q=1-p; u_lo=ell_lo-100;u_hi=ell_hi-100
        sig2_lo=1+p*q*u_hi*u_hi;sig2_hi=1+p*q*u_lo*u_lo
        sigma_lo=sqrt_interval(sig2_lo)[0];sigma_hi=sqrt_interval(sig2_hi)[1]
        assert 0<sigma_lo<=sigma_hi and u_lo<=u_hi<0
        r1_lower=p*(1+BETA*q*u_lo/sigma_lo)
        r1_upper=p*(1+BETA*q*u_hi/sigma_hi)
        r2_lower=BETA*p*q/(sigma_hi**3)
        r2_upper=BETA*p*q/(sigma_lo**3)
        h_lower=F(1,4096)+(r1_lower+r2_lower)/4
        h_upper=F(1,4096)+(r1_upper+r2_upper)/4
        assert h_lower<=h_upper<0
        result["regularized_loss_negative_curvature"]={
            "ln2_rational_series_terms":32,"sqrt_decimal_grid_digits":40,
            "ln2_lower":record(ell_lo),"ln2_upper":record(ell_hi),
            "hessian_lower":record(h_lower),"hessian_upper":record(h_upper),
            "hessian_decimal_interval":[decimal(h_lower),decimal(h_upper)],
            "strictly_negative_upper_bound":True}
        for name,digest in sources.items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest
        result.update(status="PASS_EXACT_RATIONAL_CHECKS",source_identities_unchanged=True,
            theorem_scope="analytic proofs in companion note; finite checks supplement the all-input proof")
    except BaseException as error:
        result.update(status="FAILED_RETAINED",error={"type":type(error).__name__,"message":str(error)})
        raise
    finally:
        result.update(wall_seconds=time.monotonic()-started,CPU_seconds=time.process_time()-cpu)
        save(ROOT/"RESULT.json",result)
        print(json.dumps({k:result[k] for k in ("status","wall_seconds","CPU_seconds","model_calls")}))


if __name__=="__main__":
    run()
