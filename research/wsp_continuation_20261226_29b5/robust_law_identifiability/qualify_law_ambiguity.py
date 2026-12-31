"""Frozen source-level CTMC ambiguity experiment; no checkpoint or training.

Interval arithmetic bounds an exact conservative CTMC built from the original
generator's stored off-diagonal rates. All synthetic physical parameters and
the finite schedule are fixed before execution. This is not benchmark data.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse, hashlib, importlib.util, json, math, os, platform, sys, time

SOURCE_SHA = "2e7f19a2534567e31370eea24dec096a309e4db4aa42770efbf544bed84bcf65"
DENOMINATOR = 1 << 40
POISSON_TERMS = 512
EXP_TERMS = 1024

def wire(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def pin(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def rational(q):
    return {"numerator_hex":hex(q.numerator),"denominator_hex":hex(q.denominator),
            "encoding":"exact-signed-integer-base16",
            "display":float(q),"display_is_not_an_outward_bound":True}

def outward(q,direction):
    d=1<<64
    n=(q*d).__floor__() if direction=="down" else -((-q*d).__floor__())
    value=rational(F(n,d));value["rounding"]=direction;value["rounding_denominator"]=d
    return value

def save(path,data):
    raw = wire(data)
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return pin(raw)

def exp_enclosure(x,n):
    assert x >= 0 and n+2 > x
    term = F(1); total = term
    for k in range(1,n+1):
        term *= x/k
        total += term
    next_term = term*x/(n+1)
    remainder = next_term/(1-x/(n+2))
    assert remainder > 0
    return total,total+remainder

def rate_ctmc_bounds(q_float,prior,positive,horizon):
    n=len(prior); d=DENOMINATOR
    q=[[F(float(q_float[i,j])) for j in range(n)] for i in range(n)]
    source_diag_residual=[]
    for i in range(n):
        assert all(q[i][j]>=0 for j in range(n) if i!=j)
        exact_diag=-sum((q[i][j] for j in range(n) if i!=j),F())
        source_diag_residual.append(abs(q[i][i]-exact_diag))
        q[i][i]=exact_diag
    max_rate=max(-q[i][i] for i in range(n))
    rate=1
    while F(rate)<max_rate:
        rate*=2
    counts=[]
    for i in range(n):
        row=[(q[i][j]*d/rate).__floor__() if i!=j else 0 for j in range(n)]
        row[i]=d-sum(row)
        assert min(row)>=0 and sum(row)==d
        counts.append(row)
    epsilon=max(sum((abs(F(rate*counts[i][j],d)-F(rate if i==j else 0)-q[i][j])
                     for j in range(n)),F()) for i in range(n))
    perturbation=horizon*epsilon
    x=F(rate)*horizon
    assert POISSON_TERMS+2>x and EXP_TERMS>=POISSON_TERMS
    initial=[F(float(p)) for p in prior]
    assert sum(initial,F())==1 and all(p>=0 for p in initial)
    lower=[(p*d).__floor__() for p in initial]
    upper=[-((-p*d).__floor__()) for p in initial]
    incoming=[[(i,counts[i][j]) for i in range(n) if counts[i][j]] for j in range(n)]
    term=F(1); poisson_partial=F(); weighted_lower=F(); weighted_upper=F()
    positive_indices=[i for i,v in enumerate(positive) if bool(v)]
    for k in range(POISSON_TERMS+1):
        if k:
            lower=[sum(lower[i]*c for i,c in edges)//d for edges in incoming]
            upper=[min(d,(sum(upper[i]*c for i,c in edges)+d-1)//d) for edges in incoming]
            term*=x/k
        assert all(0<=a<=b<=d for a,b in zip(lower,upper))
        poisson_partial+=term
        weighted_lower+=term*F(sum(lower[i] for i in positive_indices),d)
        weighted_upper+=term*F(sum(upper[i] for i in positive_indices),d)
    exp_lower,exp_upper=exp_enclosure(x,EXP_TERMS)
    # Exact positive-term series and geometric remainder bound exp(x).
    tail_upper=1-poisson_partial/exp_upper
    assert 0<=tail_upper<=1
    quant_lower=max(F(),weighted_lower/exp_upper)
    quant_upper=min(F(1),weighted_upper/exp_lower+tail_upper)
    low=max(F(),quant_lower-perturbation)
    high=min(F(1),quant_upper+perturbation)
    assert 0<=low<=high<=1
    details={"uniformization_rate":rate,"horizon":rational(horizon),
        "quantization_denominator":d,"positive_state_indices":positive_indices,
        "transition_row_counts":counts,"source_offdiagonal_F64_hex":[
            [[j,float(q_float[i,j]).hex()] for j in range(n) if i!=j and q_float[i,j]!=0] for i in range(n)],
        "source_diagonal_conservation_adjustment_max":rational(max(source_diag_residual)),
        "generator_row_L1_error":rational(epsilon),
        "semigroup_function_error_bound":rational(perturbation),
        "poisson_tail_upper":rational(tail_upper),
        "quantized_probability_interval":[rational(quant_lower),rational(quant_upper)],
        "rate_CTMC_probability_interval":[rational(low),rational(high)]}
    return low,high,details

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,required=True)
    ap.add_argument("--protocol",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    cpu=time.process_time(); wall=time.monotonic()
    src=a.source.read_bytes(); assert hashlib.sha256(src).hexdigest()==SOURCE_SHA
    pr=a.protocol.read_bytes(); protocol=json.loads(pr)
    assert protocol["schema"]=="hepta.wsp.synthetic-law-ambiguity-protocol.v1"
    assert protocol["raw_cases"]=={"positive":[0,-4,3,1,0,0,0,0],"negative":[0,-4,-3,-1,0,0,0,0]}
    assert protocol["schedule"]=={"drive":1,"duration":"1/2","ticks":6,"prior_distance":"3/8","observations":[]}
    assert protocol["denominator"]==DENOMINATOR and protocol["poisson_terms"]==POISSON_TERMS and protocol["exp_terms"]==EXP_TERMS
    a.out.mkdir(parents=True,exist_ok=False)
    save(a.out/"STARTED.public.json",{"protocol":pin(pr),"source":pin(src),
        "runner":pin(Path(__file__).read_bytes()),"start_unix_ns":time.time_ns(),
        "new_entropy":0,"new_Actor_calls":0,"new_checkpoints":0,"new_benchmark_worlds":0,
        "synthetic_schedules":1,"synthetic_physical_parameterizations":2})
    spec=importlib.util.spec_from_file_location("frozen_joint_law",a.source)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    import numpy as np
    import scipy
    cases={}; exact_intervals={}
    for label,raw in protocol["raw_cases"].items():
        law=mod.IndependentLaw(raw,n_grid=31)
        q=law.generator(1)
        prior=law.initial_mass(.375)
        low,high,details=rate_ctmc_bounds(q,prior,law.positive,F(3))
        exact_intervals[label]=(low,high)
        steps=prior.copy()
        for _ in range(6):
            steps=steps @ law.transition(.5,1)
        scipy_probability=float(steps[law.positive].sum())
        source_diagonal=max(F(float(q[i,i]))+sum((F(float(q[i,j])) for j in range(33) if i!=j),F()) for i in range(33))
        assert math.isfinite(scipy_probability) and 0<=scipy_probability<=1
        cases[label]={"raw":raw,"physical":law.physical,
            "probability_lower":outward(low,"down"),"probability_upper":outward(high,"up"),
            "scipy_six_step_probability":scipy_probability,
            "scipy_observed_inside_conservative_interval":low<=F(scipy_probability)<=high,
            "flip_0_to_1_expected_return_interval":[outward(4*low-2,"down"),outward(4*high-2,"up")],
            "exact_rates_CTMC_not_a_proof_of_Scipy_hardware":True,
            "details":save(a.out/(label+"_RATES_AND_BOUNDS.private.json"),details)}
    assert exact_intervals["positive"][0]>F(1,2)
    assert exact_intervals["negative"][1]<F(1,2)
    lo=min(v[0] for v in exact_intervals.values()); hi=max(v[1] for v in exact_intervals.values())
    result={"schema":"hepta.wsp.synthetic-law-ambiguity-result.v1","passed":True,
        "protocol":pin(pr),"source":pin(src),"runner":pin(Path(__file__).read_bytes()),
        "scope":"fixed synthetic finite-CTMC counterexample; not checkpoint-quality or parameter-confidence evidence",
        "cases":cases,"robust_interval_hull":[outward(lo,"down"),outward(hi,"up")],
        "robust_interval_contains_half":lo<=F(1,2)<=hi,
        "same_public_schedule_and_empty_observation_history":True,
        "opposite_optimal_terminal_sides":True,"new_Actor_calls":0,"new_checkpoints":0,
        "new_entropy":0,"new_benchmark_worlds":0,"synthetic_schedules":1,
        "synthetic_physical_parameterizations":2,"gradient_steps":0,"HIA_calls":0,
        "selection_or_parameter_retuning_after_results":False,
        "all_unrestricted_physical_parameter_domains_proved":False,
        "libraries":{"python":sys.version.split()[0],"numpy":np.__version__,"scipy":scipy.__version__,
            "system":platform.system(),"machine":platform.machine()},
        "CPU_to_result_generation_seconds":time.process_time()-cpu,
        "wall_to_result_generation_seconds":time.monotonic()-wall}
    save(a.out/"RESULT.public.json",result)
    print(json.dumps({"passed":True,"cases":{k:{"lower":v["probability_lower"]["display"],
        "upper":v["probability_upper"]["display"],"scipy":v["scipy_six_step_probability"]} for k,v in cases.items()},
        "result":pin((a.out/"RESULT.public.json").read_bytes())}))
if __name__=="__main__":
    main()
