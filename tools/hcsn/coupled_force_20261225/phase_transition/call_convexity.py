"""Extract a general force-family curvature condition from the recorded interval points."""
import hashlib
import json
from pathlib import Path
from convexity import iv, IntervalShape, lower, upper, point


def run():
    here=Path(__file__).resolve().parent
    output=here/"CALL_CONVEXITY.json"
    if output.exists():
        raise FileExistsError("fresh supplemental interval evidence required")
    source=here/"CONVEXITY.json"
    report=json.loads(source.read_text())
    assert report["status"]=="passed"
    shape=IntervalShape()
    points=[]
    for row in report["grid"]:
        x=iv.mpf(row["x"])
        combined=iv.mpf([row["lower"],row["upper"]])
        call=(combined-shape.rho*shape.gamma**2*iv.exp(-shape.gamma*x))/shape.kappa
        points.append(lower(call))
    total=point(upper(shape.third_derivative_bound()))
    call_third=upper((total-shape.rho*shape.gamma**3)/shape.kappa)
    global_lower=min(points)-call_third/1000
    assert global_lower>0
    at_top=shape.values(iv.mpf('.8'))[1]
    # g'(L)=kappa*A'(L)-rho*gamma*Pi(L).
    call_prime=(at_top+shape.rho*shape.gamma*iv.exp(-shape.gamma*iv.mpf('.8')))/shape.kappa
    ratio=shape.gamma*iv.exp(-shape.gamma*iv.mpf('.8'))/call_prime
    result=dict(status="passed",domain=[0,.8],minimum_point_call_curvature_lower=str(min(points)),
        call_third_derivative_upper=str(call_third),global_call_curvature_lower=str(global_lower),
        interior_minimum_condition="rho>0 and kappa/rho > gamma*Pi(L)/A_prime(L)",
        interior_minimum_ratio_interval=[str(lower(ratio)),str(upper(ratio))],
        interpretation="For this fixed financial curve on [0,.8], all nonzero nonnegative Call/Put force pairs are strictly convex; an interior minimum additionally requires the stated derivative-sign condition.",
        source_sha256={"CONVEXITY.json":hashlib.sha256(source.read_bytes()).hexdigest(),
            "call_convexity.py":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    run()
