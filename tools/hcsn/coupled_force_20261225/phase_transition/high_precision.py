"""Independent 80-digit quadrature for the recorded float64 roundoff-warning cases."""
import hashlib
import json
from pathlib import Path
from time import perf_counter
import mpmath as mp


def run():
    here=Path(__file__).resolve().parent
    out=here/"HIGH_PRECISION.json"
    if out.exists():
        raise FileExistsError("fresh high-precision evidence required")
    started=perf_counter()
    mp.mp.dps=80
    records=json.loads((here/"CHECKS.json").read_text())
    c=json.loads(here.parent.joinpath("CURVES.json").read_text())["physical_contract"]
    r,delta,sigma,alpha,tax,coupon,q,b=[mp.mpf(str(c[n])) for n in
        ["r","delta","financial_sigma","alpha","tax","coupon","q","boundary"]]
    diffusion=sigma*sigma/2
    drift=(r-delta-diffusion)/(2*diffusion)
    z=mp.sqrt(drift*drift+r/diffusion)
    eta,gamma=z-drift,z+drift
    root=mp.sqrt(drift*drift+q/diffusion)
    normal=lambda t:mp.erfc(-t/mp.sqrt(2))/2
    def integral(p,x):
        center=p+drift
        common=mp.exp(r-q)*(normal(-center*sigma)-normal(-x/sigma-center*sigma))
        return sum((normal(-w*sigma)-mp.exp(-(center-w)*x)*normal(-x/sigma-w*sigma)-common)/(center-w)
                   for w in [root,-root])
    def fields(x):
        def source(p):
            h=lambda s:-mp.expm1(-s*x)/s
            return delta*b*h(p-1)-(1-tax)*coupon*h(p)-(1-alpha*b)*integral(p,x)
        minus,plus=mp.exp(-gamma*x)*source(-gamma),mp.exp(eta*x)*source(eta)
        a=(minus-plus)/(diffusion*(eta+gamma)*b)
        ap=(-gamma*minus-eta*plus)/(diffusion*(eta+gamma)*b)
        pi=mp.exp(-gamma*x)
        return mp.mpf('.4')*a+mp.mpf('.7')*pi,mp.mpf('.4')*ap-mp.mpf('.7')*gamma*pi
    minimum=mp.findroot(lambda x:fields(x)[1],(mp.mpf('.3'),mp.mpf('.4')))
    rows=[]
    for group in ["alternative_fold_asymptotic","half_fold_asymptotic","nominal_endpoint_asymptotic"]:
        for original in records[group]:
            if original["message"]=="converged":
                continue
            epsilon=original["epsilon"]
            endpoint=group=="nominal_endpoint_asymptotic"
            threshold=records["nominal_input_threshold"] if endpoint else records["fold_input"]
            reset=records["nominal_reset"] if endpoint else (
                records["alternative_reset"] if group=="alternative_fold_asymptotic" else records["minimum_location"])
            current=mp.mpf(threshold-epsilon)
            reset=mp.mpf(reset)
            points={mp.mpf(0),reset}
            center=reset if endpoint else minimum
            for gap in [mp.mpf('.1'),mp.mpf('.01'),mp.mpf('.001'),mp.sqrt(mp.mpf(epsilon))]:
                for point in [center-gap,center,center+gap]:
                    if 0<point<reset:
                        points.add(point)
            value,error=mp.quad(lambda x:1/(fields(x)[0]-current),sorted(points),error=True,maxdegree=9)
            difference=abs(mp.mpf(original["period"])/value-1)
            assert difference<mp.mpf('5e-7')
            rows.append(dict(group=group,epsilon=epsilon,input_binary64_exact=str(current),reset_binary64_exact=str(reset),
                float64_period=original["period"],high_precision_period=str(value),
                quadrature_error_estimate=str(error),relative_difference=str(difference),
                original_message=original["message"]))
            print(json.dumps({"group":group,"epsilon":epsilon,"relative_difference":str(difference)}),flush=True)
    report=dict(status="passed",decimal_precision=80,minimum_location=str(minimum),rows=rows,
        seconds=perf_counter()-started,scope="Independent high-precision arithmetic and quadrature; numerical error estimate is not interval enclosure.",
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest() for name in ["high_precision.py","CHECKS.json"]})
    out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    run()
