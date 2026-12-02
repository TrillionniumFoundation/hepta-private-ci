"""Independent algebraic examples for exact residual-completed certificates."""
from fractions import Fraction as F
import copy
import json
import math
import certificate_math as cm


def run(rows,rhs,weights,outer):
    lp={"pointers":list(range(len(rows)+1)),"columns":[0]*len(rows),"coefficients":rows,"rhs":rhs}
    certificate=cm.construct(lp,weights,outer)
    report=cm.verify(lp,outer,json.loads(json.dumps(certificate)))
    return lp,certificate,report


def main():
    lp,certificate,report=run([1.,-1.],[1.,-2.],[.5,.5],[1.,-2.])
    assert report["inner_exact_farkas"] and F(report["inner_rhs_exact"]) == F(-1,2)
    assert report["box_support_rows"] == 0
    _,certificate,report=run([1.,-1.],[1.,-2.],[.5,math.nextafter(.5,math.inf)],[1.,-2.])
    assert report["inner_exact_farkas"] and report["box_support_rows"] == 1
    assert F(certificate["box_correction_exact"]) == 8*F(2**-53)
    _,_,report=run([-1.],[-9.],[1.],[-9.])
    assert report["inner_exact_farkas"] and F(report["inner_rhs_exact"]) == -1
    _,_,report=run([-1.],[-7.],[1.],[-7.])
    assert not report["inner_exact_farkas"] and F(report["inner_rhs_exact"]) == 1
    _,_,report=run([-1.],[-9.],[-1.],[-9.])
    assert not report["inner_exact_farkas"] and report["projected_negative_action_entries"] == 1
    _,_,report=run([-1.],[-9.],[1.],[-7.])
    assert report["inner_exact_farkas"] and not report["relaxed_mathematical_outer_exact_farkas"]
    lp,certificate,_=run([-1.],[-9.],[1.],[-9.])
    corrupted=copy.deepcopy(certificate)
    corrupted["box_multipliers"][0]["direction"]=-1
    try:
        cm.verify(lp,[-9.],corrupted)
    except AssertionError:
        pass
    else:
        raise AssertionError("corrupt stationarity certificate accepted")
    print(json.dumps({"schema":"hepta.b49.exact-certificate.synthetic-controls.v1","pass":True,
        "opposing_action_contradiction":True,"rounded_residual_exactly_completed":True,
        "box_only_obstruction":True,"feasible_box_case_rejected":True,
        "negative_projection_not_false_proof":True,"inner_outer_scope_distinguished":True,
        "corrupt_certificate_rejected":True,"model_calls":0,"solver_calls":0,"private_inputs":0},indent=2))


if __name__ == "__main__":
    main()
