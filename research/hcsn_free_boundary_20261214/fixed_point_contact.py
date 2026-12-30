"""Q31 reference and exact-integer bounds relative to fixed FP64 polynomials.

This does not certify financial pricing error, floating coefficient generation,
native-code refinement, learned trajectories, or quantized backpropagation.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import torch

import polynomial_contact as kernel

Q = 1 << 31
MARGIN_SCALE = Fraction(2,25)
I64_MAX = (1 << 63)-1


def nearest(value):
    """Round a rational to nearest integer, half ties away from zero."""
    absolute=abs(value)
    n=(2*absolute.numerator+absolute.denominator)//(2*absolute.denominator)
    return -n if value<0 else n


def rounded_product(left,right):
    product=left*right
    if abs(product)+Q//2>I64_MAX:
        raise OverflowError("int64 product plus rounding offset")
    result=(abs(product)+Q//2)//Q
    return -result if product<0 else result


def evaluate(coefficients,value):
    if not -Q<=value<=Q:raise ValueError("normalized Q31 margin outside [-1,1]")
    result=coefficients[-1]
    for coefficient in reversed(coefficients[:-1]):
        result=rounded_product(result,value)+coefficient
        if abs(result)>I64_MAX:raise OverflowError("int64 sum")
    return result


def fractional_horner(coefficients,value):
    result=coefficients[-1]
    for coefficient in reversed(coefficients[:-1]):result=result*value+coefficient
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError("new evidence output required")
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    physical=(torch.tensor(kernel.LOWER)+torch.tensor(kernel.UPPER))/2
    model=kernel.prepare(physical,16)
    rho=float(model[2]/model[3])
    call=model[-3].tolist()
    debt=model[-2].tolist()
    scale=float(MARGIN_SCALE)
    float_tables={"call_positive":[c*scale**i for i,c in enumerate(call)],
        "risk_positive":[(1-rho) if i==0 else -c/float(model[3])*scale**i for i,c in enumerate(debt)],
        "risk_negative":[1-rho]}
    coefficient=1.
    for order in range(1,17):
        coefficient=coefficient*scale/order
        float_tables["risk_negative"].append(-rho*coefficient)
    # Explicit common first contact coefficients avoid distinct rounding paths.
    float_tables["risk_negative"][1]=float_tables["risk_positive"][1]
    records,all_checks={},{}
    for name,values in float_tables.items():
        exact=[Fraction.from_float(v) for v in values]
        quantized=[nearest(v*Q) for v in exact]
        degree=len(exact)-1
        coefficient_error=max(abs(Fraction(q,Q)-c) for q,c in zip(quantized,exact))
        arithmetic_bound=Fraction(2*degree+1,2*Q)
        lipschitz=sum(Fraction(i)*abs(c) for i,c in enumerate(exact))
        continuous_input_bound=arithmetic_bound+lipschitz/(2*Q)
        # With |t_q|<=Q, each rounded product has magnitude <= the prior
        # integer magnitude, hence sum |c_q| bounds every Horner state.
        state_bound=sum(abs(v) for v in quantized)
        product_bound=state_bound*Q+Q//2
        maximum_error=Fraction(0)
        for integer in [nearest(Fraction(i,1000)*Q) for i in range(-1000,1001)]:
            actual=Fraction(evaluate(quantized,integer),Q)
            expected=fractional_horner(exact,Fraction(integer,Q))
            maximum_error=max(maximum_error,abs(actual-expected))
        checks={"coefficient_nearest_bound":coefficient_error<=Fraction(1,2*Q),
            "all_input_int64_no_overflow":product_bound<=I64_MAX and state_bound<=I64_MAX,
            "sampled_error_inside_universal_rounding_bound":maximum_error<=arithmetic_bound}
        all_checks.update({name+"_"+k:v for k,v in checks.items()})
        records[name]={"float_coefficients":values,"q31_coefficients":quantized,
            "degree":degree,"maximum_horner_integer_magnitude_bound":state_bound,
            "maximum_product_plus_rounding_magnitude_bound":product_bound,
            "coefficient_rounding_error_max":float(coefficient_error),
            "arithmetic_bound_exact_fraction":str(arithmetic_bound),
            "arithmetic_absolute_bound":float(arithmetic_bound),
            "continuous_input_absolute_bound":float(continuous_input_bound),
            "polynomial_lipschitz_bound_in_normalized_margin":float(lipschitz),
            "sampled_maximum_arithmetic_error":float(maximum_error),"checks":checks}
    small=Fraction(1,100000000)
    integer=nearest(small/MARGIN_SCALE*Q)
    decoded=Fraction(integer,Q)*MARGIN_SCALE
    all_checks["one_e_minus_eight_positive_margin_survives"]=integer>0 and abs(decoded-small)<=MARGIN_SCALE/(2*Q)
    all_checks["risk_contact_coefficients_equal"]=all(records["risk_positive"]["q31_coefficients"][i]
        ==records["risk_negative"]["q31_coefficients"][i] for i in [0,1])
    all_checks["call_exact_double_zero"]=records["call_positive"]["q31_coefficients"][:2]==[0,0]
    here=Path(__file__).resolve().parent
    sources=[Path(__file__),Path(kernel.__file__),kernel.KERNEL]
    report={"status":"pass" if all(all_checks.values()) else "fail","scope":__doc__,
        "Q":Q,"margin_scale_exact":str(MARGIN_SCALE),"physical_parameters":physical.tolist(),
        "checks":all_checks,"channels":records,"points_per_polynomial":2001,
        "margin_quantization_absolute_bound":float(MARGIN_SCALE/(2*Q)),
        "near_boundary_example":{"target_margin":float(small),"encoded_normalized_q31":integer,
            "decoded_margin":float(decoded),"margin_error":float(abs(decoded-small))},
        "negative_call":"exact zero; choose risk_negative when encoded margin<=0",
        "sources":{str(p.relative_to(here.parents[1])):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"status":report["status"],"checks":all_checks,
        "margin_example":report["near_boundary_example"],"channel_error_bounds":{k:v["continuous_input_absolute_bound"] for k,v in records.items()}},indent=2))
    if report["status"]!="pass":raise SystemExit(1)


if __name__=="__main__":main()
