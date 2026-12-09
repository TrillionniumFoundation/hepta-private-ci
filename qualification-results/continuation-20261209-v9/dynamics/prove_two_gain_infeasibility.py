"""Exact finite-endpoint risk-polynomial certificates for every disjoint view interval."""
import hashlib
import io
import json
from fractions import Fraction as F
from pathlib import Path
import resource
import time
import traceback

import numpy as np

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
OUT = Path(__file__).resolve().parent
PINS = {"theta": "b8ea751135da2c82b65e9ea2907e48f6873859f416bc4a2e33025802c8e2aec6",
        "recurrence": "a1dd7a1c3a3e29184c6035bd54057e7bd25cf1d4e55a6ba212025b188ee2e77b"}
UROUND = F(1, 2**53)
def gamma(n):
    return n * UROUND / (1 - n * UROUND)

def read(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("original input changed " + str(path))
    return raw

def integers(array):
    data = [float(v).as_integer_ratio() for v in array.flat]
    denom = max(d for n,d in data)
    return np.asarray([n*(denom//d) for n,d in data],dtype=object).reshape(array.shape), denom

def certificate(a, family, cut):
    z = a["paired_actual_feature"] / a["original_s"]
    W,Y,U,Q = (a[k] for k in ("original_w","original_target","original_u","original_q"))
    if z.shape != (2,64,4,226) or W.shape != (226,4) or any(not np.isfinite(x).all() for x in (z,W,Y,U,Q)):
        raise ValueError("original coordinates")
    if max(float(np.max(np.abs(x))) for x in (z,W,Y,U,Q,1/Q)) > 1e6 or np.any(Q <= 0):
        raise ValueError("outside finite arithmetic envelope")
    views = []
    for view in (0,1):
        rows, den = integers(z[view].reshape(256,226))
        a2, a1, a0, err = F(0), F(0), F(0), F(0)
        for j in (2*family,2*family+1):
            weights, wden = integers(W[:,j])
            sums = rows @ weights
            abs_sums = abs(rows) @ abs(weights)
            unit, scale = F(float(U[j])), F(float(Q[j]))
            for dot, absolute, truth in zip(sums,abs_sums,Y[:,:,j].flat,strict=True):
                pred = F(dot, den*wden)*unit
                y = F(float(truth))
                scaled = pred/scale
                residual = (pred-y)/scale
                a2 += scaled*scaled
                a1 += 2*residual*scaled
                a0 += residual*residual
                # Relative-model absolute envelope for gain rounding, 226 rounded products,
                # accumulation, physical scaling, subtraction and normalization.
                eps = gamma(468)*(F(65,64)*abs(unit)*F(absolute,den*wden)+abs(y))/scale + F(1,10**250)
                rmax = max(abs(residual+scaled/64),abs(residual-scaled/64))
                err += 2*rmax*eps + eps**2 + gamma(1024)*(rmax+eps)**2
        cap = F(float(a["center_six"][1+2*view+family]))
        coeff = [a2/512, a1/512, a0/512-cap]
        if coeff[0] <= 0:
            raise ValueError("strict convexity required")
        value = coeff[0]*cut**2 + coeff[1]*cut + coeff[2]
        slope = 2*coeff[0]*cut + coeff[1]
        error_bound = err/512 + F(1,10**250)
        views.append({"view":view,"coefficients_exact":list(map(str,coeff)),"cut_value_exact":str(value),"cut_slope_exact":str(slope),
                      "cut_value":float(value),"cut_slope":float(slope),"rounding_bound_exact":str(error_bound),
                      "rounding_bound":float(error_bound),"exact_value_positive":value>0,"beyond_roundoff_bound":value>error_bound,
                      "slope_sign":1 if slope>0 else -1 if slope<0 else 0})
    separation = {v["slope_sign"] for v in views} == {-1,1} and all(v["exact_value_positive"] for v in views)
    return {"separator":str(cut),"view_proofs":views,"no_real_family_gain_preserves_both":separation,
            "conditional_fp64_obstruction_in_box":separation and all(v["beyond_roundoff_bound"] for v in views)}

def write(name, obj):
    path=OUT/name
    data=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:
        f.write(data)
    if path.read_bytes()!=data:
        raise OSError("receipt readback")
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def main():
    t=time.perf_counter_ns()
    cpu=time.process_time_ns()
    rows=[]
    for scheme, pin in PINS.items():
        report=json.loads(read(BASE/f"native_finite_profile_two_gain_{scheme}_root_v1/RESULT.json",pin))
        for case in report["rows"]:
            sol=case["solution"]
            if sol["status"]!="DISJOINT_VIEW_INTERVALS":
                continue
            info=case["origin"]
            data=read(BASE/f"native_finite_joint_{scheme}_readout_root_v1"/info["file"],info["sha256"])
            with np.load(io.BytesIO(data),allow_pickle=False) as bundle:
                a={n:bundle[n] for n in ("paired_actual_feature","original_s","original_w","original_target","original_u","original_q","center_six")}
            family=sol["family"]
            lo,hi=map(F,sol["box"][family])
            if lo<=hi:
                raise ValueError("not the declared disjoint pair")
            result=certificate(a,family,(lo+hi)/2)
            rows.append({"scheme":scheme,"point":case["point"],"axis":case["axis"],"family":family,
                         "source":info,"profile_report_sha256":pin,**result})
    if len(rows)!=3:
        raise ValueError("three observed disjoint cases")
    report={"rows":rows,"exact_proved":sum(r["no_real_family_gain_preserves_both"] for r in rows),
            "fp64_conditional_proved":sum(r["conditional_fp64_obstruction_in_box"] for r in rows),
            "definitions":"Z is the stored-FP64 feature divided by S with FP64 rounding. Polynomial uses exact real Z*W, stored U,Q,Y and actual FP64 centre risk as its cap. Strictly convex derivatives with opposite signs certify opposite half-lines at the common rational separator.",
            "roundoff_assumptions":"binary64 round-to-nearest with standard dot products, no reduced precision or fast value approximation, no overflow. Standard relative model plus absolute underflow term. Gain displacement in [-1/64,1/64]; original positive units and scales. Bound permits rounded multiplication by (1+d) before dot products and up to 512 sequential terms for protected-risk aggregation.",
            "independent_tasks":0,"new_head_evaluations":0,"adoption":False,"wall_ns":time.perf_counter_ns()-t,
            "cpu_ns":time.process_time_ns()-cpu,"rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    print(json.dumps({"artifact":write("CERTIFICATES.json",report),"exact_proved":report["exact_proved"],
                      "fp64_conditional_proved":report["fp64_conditional_proved"],"cpu_ns":report["cpu_ns"]}),flush=True)
if __name__=="__main__":
    try:main()
    except BaseException as e:
        write("FAILURE.json",{"error":repr(e),"traceback":traceback.format_exc()})
        raise
