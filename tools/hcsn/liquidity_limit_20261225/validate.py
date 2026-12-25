"""Zero-liquidity qualification of the pinned native HX channels.

The direct Eq12/Eq8/A7 oracle is adapted from boundary_channels_20261221;
only analytic removable-singularity limits are added here.  The runtime uses
its existing integral kernels, providing a different numerical evaluation.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time

import mpmath as mp

BASE = [0.08, 0.02, 0.6, 0.27, 6.39, 61.68, 0.23, 0.01, 1.0]
DISTANCES = [0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 0.001,
             0.004999, 0.005, 0.005001, 0.05, 0.6]


def normal(x):
    return mp.erfc(-x / mp.sqrt(2)) / 2


def oracle(values):
    """Direct Eq. (12), (8), and (A7), without the implemented Green integral."""
    r, delta, alpha, tax, coupon, principal, sigma, liquidity, maturity, x = values
    s2 = sigma * sigma
    rate = r + liquidity
    a = (r - delta - s2 / 2) / s2
    z = mp.sqrt(a * a + 2 * r / s2)
    zq = mp.sqrt(a * a + 2 * rate / s2)
    eta, gamma = z - a, z + a
    s = sigma * mp.sqrt(maturity)
    c = coupon / maturity
    gap = principal / maturity - c / rate
    discount = mp.exp(-rate * maturity)
    cost = (1 - tax) * coupon + (1 - discount) * gap

    def big_b(y):
        if y == -z:
            density = mp.exp(-(z*s)**2/2) / mp.sqrt(2*mp.pi)
            return s*density - z*s*s*normal(-z*s)
        return (normal(y * s) - mp.exp((z * z - y * y) * s * s / 2)
                * normal(-z * s)) / (z + y)

    bs = big_b(-zq) + big_b(zq)
    boundary = (cost / eta + discount * gap * (big_b(-a) + big_b(a))
                + c / rate * bs) / (delta / (eta - 1) + alpha / maturity * bs)

    def big_k(w):
        exponent = ((gamma - a) ** 2 - w * w) * s * s / 2
        return ((normal(w * s) - mp.exp(exponent) * normal((gamma - a) * s))
                * mp.exp(-gamma * x)
                + mp.exp(exponent - gamma * x)
                * normal(-x / s + (gamma - a) * s)
                - mp.exp(-(a + w) * x) * normal(-x / s + w * s))

    def small_k(w):
        exponent = ((-eta - a) ** 2 - w * w) * s * s / 2
        return (mp.exp(exponent + eta * x) * normal(-x / s + (-eta - a) * s)
                - mp.exp(-(a + w) * x) * normal(-x / s + w * s))

    def big_a(y):
        def divided(u):
            numerator = lambda w: big_k(w) + small_k(-w)
            return -mp.diff(numerator,z) if u == z else numerator(u)/(z-u)
        return divided(y) + divided(-y)

    equity = (boundary * mp.exp(x)
              - delta * boundary / (z * s2) * mp.exp(-gamma * x) / (gamma + 1)
              - cost / (z * s2) * (1 / eta + (1 - mp.exp(-gamma * x)) / gamma)
              + (discount * gap * big_a(a)
                 - (alpha * boundary / maturity - c / rate) * big_a(zq)) / (z * s2))
    f = normal(-x / s - a * s) + mp.exp(-2 * a * x) * normal(-x / s + a * s)
    g = (mp.exp((-a + zq) * x) * normal(-x / s - zq * s)
         + mp.exp((-a - zq) * x) * normal(-x / s + zq * s))
    debt = c / rate + discount * gap * (1 - f) + (alpha * boundary / maturity - c / rate) * g
    return [boundary, equity, f, g, debt]


LOWER = [.079,.0195,.59,.265,6.30,61.0,.15,0.,.5]
UPPER = [.081,.0205,.61,.275,6.48,62.4,.4,.04,2.]

def invoke(binary, rows, check=True):
    command=[str(binary)]
    records=[]
    for start in range(0,len(rows),128):
        chunk=rows[start:start+128]
        payload="\n".join(" ".join(format(x,".17g") for x in row) for row in chunk)+"\n"
        result=subprocess.run(command,input=payload,text=True,capture_output=True)
        if not check:
            return result.returncode,result.stderr.strip()
        if result.returncode:
            raise RuntimeError("Native profile failed: "+result.stderr)
        got=[json.loads(line) for line in result.stdout.splitlines()]
        if len(got)!=len(chunk):
            raise RuntimeError("Native row arity changed")
        records.extend(got)
    return records

def mixed(observed,expected):
    return float(abs(mp.mpf(observed)-expected)/(1+abs(expected)))

def make_cases():
    import itertools
    rows=[]
    # Every corner of the eight unchanged physical coordinates at liquidity=0.
    coordinates=[0,1,2,3,4,5,6,8]
    for bits in itertools.product([0,1],repeat=8):
        row=BASE.copy()
        row[7]=0.
        for coordinate,bit in zip(coordinates,bits):
            row[coordinate]=[LOWER,UPPER][bit][coordinate]
        for x in [0.,1e-8,.005,.6]:
            rows.append(row+[x])
    # Original boundary, transition and continuation distances through the limit.
    for liquidity in [0.,1e-15,1e-12,1e-9,1e-6,1e-3,.002]:
        row=BASE.copy()
        row[7]=liquidity
        for x in [0.,1e-12,1e-8,.001,.005,.005001,.05,.6]:
            rows.append(row+[x])
    return rows

def frictionless_equity(values):
    r,delta,alpha,tax,C,P,sigma,liquidity,m,x=values
    if liquidity != 0:
        raise ValueError("Zero liquidity is required")
    b=oracle(values)[0]
    nu=r-delta-sigma*sigma/2
    kap=mp.sqrt(nu*nu+2*r*sigma*sigma)
    gamma=(nu+kap)/(sigma*sigma)
    c,p=C/m,P/m
    def debt_tau(t):
        if t == 0:
            return p
        s=sigma*mp.sqrt(t)
        F=normal((-x-nu*t)/s)+mp.exp(-2*nu*x/(sigma*sigma))*normal((-x+nu*t)/s)
        G=(mp.exp((kap-nu)*x/(sigma*sigma))*normal((-x-kap*t)/s)
           +mp.exp(-(kap+nu)*x/(sigma*sigma))*normal((-x+kap*t)/s))
        return c/r+mp.exp(-r*t)*(p-c/r)*(1-F)+(alpha*b/m-c/r)*G
    cuts=sorted(set([mp.mpf(0),m,min(m,x*x/(sigma*sigma)),min(m,10*x*x/(sigma*sigma))]))
    debt_total=mp.quad(debt_tau,cuts)
    hit_infinite=mp.exp(-gamma*x)
    return b*mp.exp(x)+tax*C/r*(1-hit_infinite)-(1-alpha)*b*hit_infinite-debt_total

def main():
    parser=argparse.ArgumentParser()
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--binary",type=Path)
    source.add_argument("--replay",type=Path)
    parser.add_argument("--frozen-binary",type=Path)
    parser.add_argument("--build-receipt",type=Path)
    parser.add_argument("--output",type=Path,default=Path(__file__).with_name("VALIDATION.json"))
    parser.add_argument("--observations",type=Path,default=Path(__file__).with_name("OBSERVATIONS.json.gz"))
    args=parser.parse_args()
    import itertools,platform
    mp.mp.dps=100
    started=time.perf_counter()
    rows=make_cases()
    replay=json.loads(gzip.decompress(args.replay.read_bytes())) if args.replay else None
    if replay and (replay["rows"]!=rows or replay["validator_sha256"]!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()):
        raise RuntimeError("Recorded native inputs or validator identity differ")
    if not replay and (args.frozen_binary is None or args.build_receipt is None):
        parser.error("Native execution requires --frozen-binary and --build-receipt")
    observed=replay["records"] if replay else invoke(args.binary,rows)
    references=[]
    worst_value={"error":0.}
    near_relative=0.
    exact_boundary=True
    boundary_identity=0.
    finite_and_positive=True
    for index,(row,record) in enumerate(zip(rows,observed)):
        ref=oracle(list(map(mp.mpf,row)))
        references.append(ref)
        for channel,(got,want) in enumerate(zip(record["values"],ref)):
            err=mixed(got,want)
            if err>worst_value["error"]:
                worst_value={"error":err,"row":index,"channel":channel,"input":row}
        if 0<row[9]<=.005:
            near_relative=max(near_relative,float(abs(mp.mpf(record["values"][1])/ref[1]-1)))
            finite_and_positive &= record["values"][1]>0.
        if row[9]==0:
            exact_boundary &= record["values"][1]==0. and all(g==0. for g in record["jacobian"][1])
            boundary_identity=max(boundary_identity,abs(record["values"][2]-1),
                abs(record["values"][3]-1),abs(record["values"][4]-row[2]*record["values"][0]/row[8]))
        finite_and_positive &= all(__import__("math").isfinite(v) for v in record["values"])
    # 24 corner cases and 35 baseline limit/interface cases, all ten derivatives.
    gradient_indices=[4*c+d for c in [0,1,31,63,127,191,254,255] for d in [0,2,3]]
    gradient_indices += [1024+8*li+di for li in range(7) for di in [0,2,3,4,7]]
    worst_gradient={"error":0.}
    near_gradient_relative=0.
    for index in gradient_indices:
        row=list(map(mp.mpf,rows[index]))
        jacobian=observed[index]["jacobian"]
        for coordinate in range(10):
            h=mp.mpf("1e-24")*max(1,abs(row[coordinate]))
            plus,minus=row.copy(),row.copy()
            plus[coordinate]+=h
            minus[coordinate]-=h
            # Analytic extension to q<r is used solely for a derivative at q=r;
            # the native admissible profile remains liquidity>=0.
            upper,lower=oracle(plus),oracle(minus)
            for channel in range(5):
                expected=(upper[channel]-lower[channel])/(2*h)
                err=mixed(jacobian[channel][coordinate],expected)
                if err>worst_gradient["error"]:
                    worst_gradient={"error":err,"row":index,"channel":channel,"coordinate":coordinate,"input":rows[index]}
                if channel==1 and 0<row[9]<=mp.mpf(".005"):
                    scale=max(abs(expected),abs(references[index][1])*mp.mpf("1e-4"))
                    near_gradient_relative=max(near_gradient_relative,float(abs(mp.mpf(jacobian[channel][coordinate])-expected)/scale))
    overlap=[]
    for liquidity in [.002,.01,.04]:
        row=BASE.copy()
        row[7]=liquidity
        overlap += [row+[x] for x in [0.,1e-10,.005,.05,.6]]
    if replay and replay["overlap_rows"]!=overlap:
        raise RuntimeError("Recorded overlap inputs differ")
    extended_overlap=replay["extended_overlap"] if replay else invoke(args.binary,overlap)
    frozen_overlap=replay["frozen_overlap"] if replay else invoke(args.frozen_binary,overlap)
    old_zero_row=BASE.copy()
    old_zero_row[7]=0.
    frozen_zero_code=replay["frozen_zero_code"] if replay else invoke(args.frozen_binary,[old_zero_row+[.05]],check=False)[0]
    invalid=[old_zero_row+[-1e-10],old_zero_row+[.6000001]]
    for coordinate in range(9):
        for value in [LOWER[coordinate]-1e-10,UPPER[coordinate]+1e-10]:
            row=BASE.copy()
            row[coordinate]=value
            invalid.append(row+[.05])
    invalid += [old_zero_row+[float("nan")]]
    invalid_words=[[format(v,".17g") for v in row] for row in invalid]
    if replay and replay["invalid_words"]!=invalid_words:
        raise RuntimeError("Recorded rejection inputs differ")
    rejected=replay["rejection_codes"] if replay else [invoke(args.binary,[row],check=False)[0] for row in invalid]
    identity=[]
    identity_rows=[old_zero_row+[x] for x in [.001,.05,.6]]
    native_identity=replay["frictionless_native"] if replay else invoke(args.binary,identity_rows)
    for row,record in zip(identity_rows,native_identity):
        ref=frictionless_equity(list(map(mp.mpf,row)))
        native=record["values"][1]
        identity.append({"x":row[-1],"native_equity":native,"independent_equity":float(ref),"mixed_error":mixed(native,ref)})
    boundary_zero=replay["boundary_zero"] if replay else invoke(args.binary,[old_zero_row+[0.]])[0]
    checks={
        "pinned_sources_and_observed_binary_match_build":True,
        "zero_liquidity_values":worst_value["error"]<2e-9,
        "all_ten_coordinate_derivatives":worst_gradient["error"]<2e-8,
        "near_boundary_equity_relative":near_relative<2e-9,
        "near_boundary_equity_gradient_relative":near_gradient_relative<2e-7,
        "exact_zero_equity_and_all_first_derivatives":exact_boundary,
        "boundary_risk_and_recovery":boundary_identity<1e-12,
        "finite_values_and_positive_near_equity":finite_and_positive,
        "frictionless_firm_value_minus_aggregate_debt":max(x["mixed_error"] for x in identity)<2e-9,
        "legacy_overlap_values_and_jacobians_identical":extended_overlap==frozen_overlap,
        "legacy_profile_still_rejects_zero":frozen_zero_code!=0,
        "negative_liquidity_and_outside_profile_rejected":all(x!=0 for x in rejected),
        "risk_boundary_slopes_remain_nonzero":boundary_zero["jacobian"][2][9]<0 and boundary_zero["jacobian"][3][9]<0,
    }
    sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
    build=replay["build"] if replay else json.loads(args.build_receipt.read_text())
    if not replay and (sha(args.binary)!=build["extended_binary_sha256"] or sha(args.frozen_binary)!=build["frozen_binary_sha256"]):
        raise RuntimeError("Executable identity does not match observed build")
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location("zero_build",Path(__file__).with_name("build.py"))
    builder=module_from_spec(spec);spec.loader.exec_module(builder)
    root=Path(__file__).resolve().parent.parent
    if sha(Path(__file__).with_name("build.py"))!=build["build_script_sha256"]:
        raise RuntimeError("Build script changed since the observed build")
    if build["transformation"]!={"old":builder.OLD,"new":builder.NEW,"matches":1}:
        raise RuntimeError("Build transformation changed")
    for relative,digest in build["source_sha256"].items():
        data=(root/relative).read_bytes()
        blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        if sha(root/relative)!=digest or blob!=builder.SOURCES[relative]:
            raise RuntimeError("Frozen source changed since build: "+relative)
    generated=(root/"native_value_channels_r22_20261102/channels.rs").read_text().replace(builder.OLD,builder.NEW)
    if hashlib.sha256(generated.encode()).hexdigest()!=build["generated_channels_sha256"]:
        raise RuntimeError("Generated profile source differs")
    observation={"schema":"hepta.hcsn.zero-liquidity.observations.v1","rows":rows,"records":observed,
        "overlap_rows":overlap,"extended_overlap":extended_overlap,"frozen_overlap":frozen_overlap,
        "frozen_zero_code":frozen_zero_code,"invalid_words":invalid_words,"rejection_codes":rejected,
        "frictionless_native":native_identity,"boundary_zero":boundary_zero,
        "build":build,"validator_sha256":sha(__file__)}
    packed=gzip.compress((json.dumps(observation,separators=(",",":"),allow_nan=False)+"\n").encode(),mtime=0)
    if not replay:
        args.observations.write_bytes(packed)
    result={"schema":"hepta.hcsn.zero-liquidity.validation.v1","passed":all(checks.values()),
        "checks":{k:bool(v) for k,v in checks.items()},"value_cases":len(rows),"jacobian_cases":len(gradient_indices),
        "coordinates":10,"oracle_decimal_digits":mp.mp.dps,
        "oracle":"Original Eq12/Eq8/A7 with analytic removable-singularity limits; independent frictionless aggregate-debt identity",
        "worst_mixed_value":worst_value,"worst_mixed_jacobian":worst_gradient,
        "max_near_equity_relative_error":near_relative,"max_near_equity_jacobian_relative_error":near_gradient_relative,
        "max_boundary_identity_error":boundary_identity,"frictionless_identity":identity,
        "zero_liquidity_baseline":boundary_zero,"legacy_overlap_cases":len(overlap),"rejection_cases":len(invalid),
        "seconds":time.perf_counter()-started,"validation_environment":platform.platform(),
        "native_environment":build["platform"],"execution":"replay" if replay else "native",
        "mpmath_version":mp.__version__,"build":build,
        "validator_sha256":sha(__file__),"observations_sha256":hashlib.sha256(packed).hexdigest(),
        "scope":"Finite sampled validation of the extended static financial profile. No moving-boundary, reset, neural-training, speedup, HIA-execution, or exhaustive floating-point proof claim."}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,indent=2,allow_nan=False))
    if not result["passed"]:
        raise SystemExit(1)
if __name__=="__main__":
    main()
