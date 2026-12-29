"""Exact saved-number consequence of an existing feasible spectral certificate."""
from pathlib import Path
from fractions import Fraction
from decimal import Decimal, localcontext
import hashlib,json,sys

def identity(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def wire(v):
    return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def decimal_display(v):
    with localcontext() as ctx:
        ctx.prec=40
        return str(Decimal(v.numerator)/Decimal(v.denominator))
def main():
    assert len(sys.argv)==3
    source=Path(__file__).read_bytes()
    p=Path(sys.argv[1]);raw=p.read_bytes();q=json.loads(raw)
    assert q["source"]==identity(source)
    values=q["supplied_exact_fields"]
    fD=Fraction(values["spectral_objective"])
    fA=Fraction(values["adam_objective"])
    eps=Fraction(values["spectral_suboptimality_upper"])
    assert eps>=0 and fA>0
    delta=fA-fD
    assert delta>0
    lower=max(Fraction(0),delta)
    upper=delta+eps
    assert upper-lower==eps
    Q=1<<64
    def outward(v):
        a=v.numerator*Q;b=v.denominator
        return {"scale":str(Q),"lower_integer":str(a//b),"upper_integer":str(-(-a//b))}
    result={
      "schema":"hepta.lsq159.saved-objective-gap-derivation.v1",
      "completed":True,"source":identity(source),"protocol":identity(raw),
      "source_results":q["source_results"],"shared_Gram_manifest":q["shared_Gram_manifest"],
      "conditional_preconditions":q["accepted_original_preconditions"],
      "strict_saved_objective_dominance":True,
      "spectral_objective":str(fD),"adam_objective":str(fA),
      "exact_objective_difference":str(delta),
      "original_spectral_gap_upper":str(eps),
      "shared_optimum_interval":{"lower":str(fD-eps),"upper":str(fD)},
      "derived_adam_optimality_gap_interval":{"lower":str(lower),"upper":str(upper)},
      "relative_objective_decrease_from_adam":str(delta/fA),
      "decimal_displays_are_approximations":{
        "difference":decimal_display(delta),"gap_lower":decimal_display(lower),
        "gap_upper":decimal_display(upper),"interval_width":decimal_display(eps),
        "relative_decrease":decimal_display(delta/fA)},
      "difference_Q64_outward":outward(delta),
      "gap_upper_Q64_outward":outward(upper),
      "original_Adam_certificate_unchanged":True,
      "original_FULL_RESULT_files_independently_revalidated_here":False,
      "original_LDL_or_residual_recomputed_here":False,
      "new_model_calls":0,"new_optimization":0,"new_worlds":0,
      "new_PMFs":0,"gradient_updates":0,
      "scope":"the same declared 159-coordinate ball and sealed compiled F64 quadratic; no NDU or model-quality conclusion"
    }
    assert p.read_bytes()==raw and Path(__file__).read_bytes()==source
    out=Path(sys.argv[2])
    with out.open("xb") as f:f.write(wire(result))
    print(json.dumps({"completed":True,"result":identity(out.read_bytes()),
      "decimal_displays":result["decimal_displays_are_approximations"],
      "difference_Q64_outward":result["difference_Q64_outward"]},sort_keys=True))
if __name__=="__main__":main()
