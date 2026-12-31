"""Exact rational budgets for the fixed finite-time Volterra proof."""
from fractions import Fraction as F
from math import factorial
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,time,uuid

def gamma_lower(x):
    x=F(x)
    if x.denominator==1 and x>=1:
        return F(factorial(x.numerator-1))
    if x.denominator==2 and x>0:
        m=(x.numerator-1)//2
        return F(factorial(2*m),4**m*factorial(m))
    raise ValueError("Only positive integer and half-integer Gamma arguments")

def tail(start,beta,z,weighted=False):
    total=F(0)
    for n in (start,start+1):
        shape=F(n,2)+beta
        ratio=z*z/shape
        assert 0<=ratio<1
        first=z**n/gamma_lower(shape)
        multiplier=F(1)/(1-ratio)
        if weighted:
            multiplier=n/(1-ratio)+2*ratio/(1-ratio)**2
        total+=first*multiplier
    return total

def weighted_sum(beta,z):
    head=sum((n*z**n/gamma_lower(F(n,2)+beta) for n in range(1,17)),F(0))
    return head+tail(17,beta,z,True)

def record(x):
    return {"exact":str(x),"approximate_float_not_used_for_gate":float(x)}

def main():
    start=time.perf_counter()
    D,T,B,L,epsilon=F(8,25),F(6,5),F(101,1000),F(16),F(1,10)
    sigma,h=F(4,5),F(1,5)
    z=F(1,5)
    checks={}
    checks["common_drift_bound"]=epsilon*(1+F(1,10**12))<B
    checks["z_majorant"]=B*B*T/D<z*z
    checks["gradient_prefactor"]=D*T>F(1,4)
    value_tail=B*T/L/z*tail(17,F(3,2),z)+tail(17,F(1),z)
    gradient_tail=tail(17,F(1),z)/L+2*tail(17,F(1,2),z)
    value_field=epsilon/B*(B*T/L/z*weighted_sum(F(3,2),z)+weighted_sum(F(1),z))
    gradient_field=epsilon/B*(weighted_sum(F(1),z)/L+2*weighted_sum(F(1,2),z))
    checks["value_series_tail_1e_15"]=value_tail<F(1,10**15)
    checks["state_gradient_series_tail_1e_15"]=gradient_tail<F(1,10**15)
    checks["value_field_coefficient_below_one"]=value_field<1
    checks["state_gradient_field_coefficient_below_two"]=gradient_field<2
    exponent=(L-B*T)**2/(2*sigma*sigma*T)
    checks["finite_window_exponent_above_160"]=exponent>160
    exp5_lower=sum((F(5**j,factorial(j)) for j in range(13)),F(0))
    checks["finite_positive_exp5_sum_above_140"]=exp5_lower>140
    max_k=(T/h).__ceil__()-1
    reset_factor=sum(range(1,max_k+2))
    checks["six_terms_and_twenty_one_amplification"]=(max_k==5 and reset_factor==21)
    tail_bound=F(max_k+1,140**32)
    checks["halfline_cumulative_tail_1e_67"]=tail_bound<F(1,10**67)
    result={"schema":"hepta.hcsn.finite-time-volterra.rational-budgets.v1",
        "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
        "accepted":all(checks.values()),"checks":checks,
        "constants":{k:str(v) for k,v in dict(D=D,T=T,B=B,L=L,epsilon=epsilon,sigma=sigma,h=h,z_majorant=z).items()},
        "degree_in_drift":16,"first_omitted_drift_degree":17,
        "value_series_tail":record(value_tail),"state_gradient_series_tail":record(gradient_tail),
        "value_field_error_multiplier":record(value_field),
        "state_gradient_field_error_multiplier":record(gradient_field),
        "upper_exit_gaussian_exponent":record(exponent),"exp5_positive_partial_sum":record(exp5_lower),
        "halfline_cumulative_count_tail":record(tail_bound),
        "new_financial_calls":0,"heat_kernel_evaluations":0,"time_or_space_integrations":0,
        "monte_carlo_paths":0,"training_calls":0,
        "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope":"Gamma majorants, geometric tails and exact constants only; no numerical CDF solver qualified",
        "seconds":time.perf_counter()-start}
    (Path(__file__).parent/"RATIONAL_BUDGETS.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
    return 0 if result["accepted"] else 1

if __name__=="__main__":
    raise SystemExit(main())
