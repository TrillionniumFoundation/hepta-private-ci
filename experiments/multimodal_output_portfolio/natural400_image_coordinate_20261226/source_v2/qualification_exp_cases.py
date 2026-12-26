"""Five exact-reference checks and five fixed admission refusals."""
from fractions import Fraction as Q
import image_coordinate_exact_gate as gate
from reference_exp64 import reference_exp64
from qualification_support import dyadic_prefixes, aggregates, verify_divisions, vector

EXP_CASES = (
    ("E01_zero",Q(0)), ("E02_plus_four",Q(4)), ("E03_minus_four",Q(-4)),
    ("E04_plus_third",Q(1,3)), ("E05_minus_third",Q(-1,3)),
)

def run_reference_cases(rec):
    rows = []
    for name, x in EXP_CASES:
        def run(x=x):
            actual = gate.exp_enclosure(x, check=rec.check, retain=rec.prefix)
            rec.reference_calls += 1
            reference = reference_exp64(x)
            rec.reference_returns += 1
            return {"actual": actual, "reference": reference}
        record, error, _ = rec.invoke(name,"direct_exp",{"x":x},run)
        value = record["answer"]
        p = dyadic_prefixes(rec.case_prefixes(record))
        checks = {"one_complete_prefix":len(p)==1 and p[0]["answer"] is not None}
        if value is not None and len(p)==1:
            a, ref = value["actual"], value["reference"]
            checks.update({
              "reference_is_contained":a["lower"] <= ref[0] <= ref[1] <= a["upper"],
              "complete_32_stage_prefix":len(p[0]["stages"])==32,
              "directed_integer_identities":verify_divisions(p[0]),
              "fixed_divisions":len(p[0]["divisions"])==(70 if x<0 else 68),
              "exact_zero":x!=0 or a["lower"]==a["upper"]==1,
              "original_argument":a["x"]==x,
              "zero_float_exp_log":a["floating_operations"]==a["math_exp_calls"]==a["math_log_calls"]==0})
        else:
            checks["complete_return"]=False
        rows.append(rec.verify(record,error,checks=checks))
    return rows

def run_refusal_cases(rec):
    rows = []
    fixed = (
      ("R01_non_fraction",0.0),
      ("R02_above_plus_four",Q(4)+Q(1,1<<128)),
      ("R03_below_minus_four",Q(-4)-Q(1,1<<128)),
      ("R04_original_denominator_257_bits",Q(1,1<<256)),
    )
    for name, x in fixed:
        record,error,_=rec.invoke(name,"direct_exp",{"x":x},
            lambda x=x:gate.exp_enclosure(x,check=rec.check,retain=rec.prefix))
        checks={"refused_before_series":not rec.case_prefixes(record),
                "no_answer":record["answer"] is None}
        rows.append(rec.verify(record,error,expected_error=ValueError,checks=checks))
    # Original reward fits256 bits, but multiplying by4 produces a258-bit numerator.
    value=Q((1<<255)+1,(1<<255)+3)
    name="R05_formed_argument_overflow"
    request={"old":vector(value),"new":vector(Q(1,4)),"historical":vector(Q(0)),
             "baseline":Q(0),"delta":Q(1,32)}
    record,error,_=rec.invoke(name,"gate",request,
        lambda:gate.certify_actual_net_rewards(request["old"],request["new"],
          request["historical"],request["baseline"],request["delta"],
          check=rec.check,retain=rec.prefix))
    p=rec.case_prefixes(record); a=aggregates(p)
    checks={"original_reward_fits":max(value.numerator.bit_length(),value.denominator.bit_length())<=256,
            "formed_numerator_exceeds":abs((-4*value).numerator).bit_length()>256,
            "no_dyadic_series":len(dyadic_prefixes(p))==0,
            "one_failed_aggregate":len(a)==1 and a[0]["result"] is None,
            "one_request_zero_complete":len(a)==1 and a[0]["requested"]==1 and len(a[0]["completed"])==0,
            "active_original_argument_retained":len(a)==1 and a[0]["active_request"]==
                {"label":"old_0","exact_x":-4*value}}
    rows.append(rec.verify(record,error,expected_error=ValueError,checks=checks))
    return rows
