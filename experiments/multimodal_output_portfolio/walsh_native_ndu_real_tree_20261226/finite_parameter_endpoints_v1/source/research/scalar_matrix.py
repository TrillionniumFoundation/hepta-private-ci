"""Sixteen fixed exact-scalar groups; zero model/native/data calls."""
from fractions import Fraction as Q
import finite_step_checks as subject

BASE = {"weight_minus":"3ff0000000000000","weight_plus":"4008000000000000",
 "increment_minus":"bff0000000000000","increment_plus":"3ff0000000000000",
 "rho":"3fd0000000000000","kappa":"3fb0000000000000","a":"3fc0000000000000",
 "lower":"0000000000000000","upper":"3ff0000000000000"}
EXPECTED={"groups":16,"predicate_requests":20,"predicate_attempts":20,
          "predicate_returns":12,"expected_refusals":8}

def counterexample_reference():
    P=Q(1,2000);old_leaf=Q(4,5)-9*P
    f=lambda x:Q(9,8)*x+Q(1,16)*x*x*x
    return {"old_leaf":old_leaf,"first_cubic_upper":f(Q(3,5)),
      "first_strict_gap":old_leaf-f(Q(3,5)),
      "second_cubic_upper":f(Q(1,2)),
      "second_strict_gap":Q(3,5)-18*P-f(Q(1,2)),
      "root_strict_gap_lower":Q(1,2)-18*P-Q(1,10),
      "extra_fee_counterexample":Q(1,32)-Q(2,32),
      "real_N2_reachability_claimed":False,"cubic_CE_or_model_evaluated":False}

def dispatch(name,args):
    functions={k:getattr(subject,k) for k in ("word","compare_saved_returns",
        "local_c0_box_certificate","compare_valid_enclosures","hard_ce_constraint_if_enclosed")}
    functions["independent_counterexample_reference"]=counterexample_reference
    if name not in functions:raise ValueError("Fixed pure operation")
    try:
        value=functions[name](*args)
    except Exception as error:
        return {"operation":name,"returned":False,
                "error":{"type":type(error).__name__,"message":str(error)}}
    return {"operation":name,"returned":True,"value":value}

class Pure:
    def __init__(self,meter):
        self.meter=meter;self.requests=0;self.returns=0;self.refusals=0;self.rows=[]
    def call(self,label,name,*args,refusal=False):
        self.requests+=1;self.meter.case=label
        # Both success and error envelopes are physically retained by Meter
        # before any assertion about the expected outcome.
        value=self.meter.call("scalar_predicate",dispatch,name,args)
        if refusal:
            self.refusals+=1
            if value.get("returned") is not False or value.get("error",{}).get("type")!="ValueError":
                raise AssertionError("Expected actual ValueError: "+label)
            return value
        self.returns+=1
        if value.get("returned") is not True:raise AssertionError("Unexpected predicate error: "+label)
        return value["value"]
    def case(self,name,passed,evidence):
        row={"name":name,"passed":bool(passed),"evidence":evidence}
        self.meter.keep("pure16_case_"+name,row);self.rows.append(row)
        if not passed:raise AssertionError("Exact scalar group: "+name)

def run(meter):
    p=Pure(meter);call=p.call;case=p.case
    v=call("P01","compare_saved_returns","3fe0000000000000","3fe0000200000000","3ea0000000000000")
    case("P01",v["strict_saved_return_improvement"] is True and
         v["returned_value_difference"]==(1,1048576) and
         v["difference_minus_margin"]==(1,2097152),v)
    v=call("P02","compare_saved_returns","3fe0000000000000","3fe0000200000000","3eb0000000000000")
    case("P02",v["strict_saved_return_improvement"] is False and
         v["difference_minus_margin"]==(0,1),v)
    values=tuple(call("P03_"+str(i),"word",w) for i,w in enumerate(
        ("0000000000000000","8000000000000000","0000000000000001")))
    case("P03",values==(Q(0),Q(0),Q(1,1<<1074)),{"returned":values,
         "signed_zero_input_words_both_retained":True})
    v=call("P04","local_c0_box_certificate",dict(BASE))
    case("P04",v["whole_box_monotonicity_certified"] is True and
         v["normalized_weights"]==((1,4),(3,4)) and
         v["exact_population_covariance"]==(3,4) and
         v["absolute_penalty_child_slope_upper"]==(1,16) and
         v["child_numerator_lower"]==(3,16) and
         v["sum_of_child_derivatives_upper"]==(4,5),v)
    v=call("P05","local_c0_box_certificate",
         dict(BASE,a="3fd0000000000000",lower="bff0000000000000"))
    case("P05",v["full_box_width"]==(2,1) and v["child_numerator_lower"]==(0,1)
         and v["whole_box_monotonicity_certified"] is False,
         {"actual":v,"meaning":"sufficient certificate not established; not infeasibility"})
    good=call("P06_good","compare_valid_enclosures",((0,1),(1,2)),((3,4),(1,1)),(1,8))
    touch=call("P06_touch","compare_valid_enclosures",((0,1),(1,2)),((5,8),(1,1)),(1,8))
    case("P06",good["gain_lower"]==(1,4) and good["strict_improvement_if_enclosures_valid"]
         and touch["gain_lower"]==(1,8) and not touch["strict_improvement_if_enclosures_valid"],
         {"good":good,"touch":touch})
    equal=call("P07_equal","hard_ce_constraint_if_enclosed",(1,2),(1,2))
    below=call("P07_below","hard_ce_constraint_if_enclosed",(1,4),(1,2))
    case("P07",equal["feasible_if_bounds_are_valid_actual_hard_ce"] and
         not below["feasible_if_bounds_are_valid_actual_hard_ce"] and below["margin"]==(-1,4),
         {"equal":equal,"below":below,"new_hard_score_used":False})
    v=call("P08","independent_counterexample_reference")
    case("P08",v["old_leaf"]==Q(1591,2000) and v["first_cubic_upper"]==Q(1377,2000)
         and v["first_strict_gap"]==Q(107,1000) and v["second_cubic_upper"]==Q(73,128)
         and v["second_strict_gap"]==Q(331,16000)
         and v["root_strict_gap_lower"]==Q(391,1000)
         and v["extra_fee_counterexample"]==Q(-1,32),v)
    rows=(
       ("R01","word",("7ff8000000000000",)),
       ("R02","local_c0_box_certificate",(dict(BASE,weight_minus="0000000000000000"),)),
       ("R03","local_c0_box_certificate",(dict(BASE,increment_plus="bff0000000000000"),)),
       ("R04","local_c0_box_certificate",(dict(BASE,kappa="bfb0000000000000"),)),
       ("R05","compare_valid_enclosures",(((1,1),(0,1)),((2,1),(3,1)),(0,1))),
       ("R06","hard_ce_constraint_if_enclosed",((True,1),(1,2))),
       ("R07","word",("3FF0000000000000",)),
       ("R08","compare_saved_returns",("0000000000000000","3ff0000000000000","bff0000000000000")),
    )
    for label,name,args in rows:
        v=call(label,name,*args,refusal=True);case(label,True,v)
    counts={"groups":len(p.rows),"predicate_requests":p.requests,"predicate_attempts":p.requests,
       "predicate_returns":p.returns,"expected_refusals":p.refusals}
    result={"schema":"ndu.finite-step.scalar16.v1","passed":counts==EXPECTED,
       "actual":counts,"expected":EXPECTED,"groups":tuple(p.rows),
       "outer_meter_envelope_returns":20,"new_models_or_hard_CE_or_C0":0,
       "scope":"conditional scalar predicates; no authentication or outward graph proof",
       "maximum_bit_cap_exhaustion_qualified":False}
    meter.keep("pure16_complete_return_before_assert",result)
    if not result["passed"]:raise AssertionError("Pure sixteen complete count")
    return result
