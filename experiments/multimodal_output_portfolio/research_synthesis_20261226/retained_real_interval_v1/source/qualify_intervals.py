"""Exactly eighteen tiny synthetic cases; no saved RESULT or models are read."""
from fractions import Fraction as Q
from exact_core import Engine, Interval, Refused, Limited, point, polynomial
from scalar_reference import exp_reference, ce_reference, candidate_from_reference

NAMES = (
    "E01_zero_exact", "E02_plus16", "E03_minus16", "E04_plus_third", "E05_minus_third",
    "T01_cross_zero", "T02_evenness", "C01_exact_nonlinear_root", "C02_interval_rhs",
    "CE01_unequal_mass_nonconstant", "CE02_unnormalized_mass", "CE03_zero_support",
    "R01_bad_cubic_hint", "R02_bad_ce_hint", "R03_exp_domain", "R04_degenerate_laws",
    "R05_rational_bit_bound", "G01_two_levels_fee_outside")
RADIUS = Q(1,1<<38)
# Requested/attempted, returned, exceptions. Two failed endpoint predicates
# return their complete certificate before raising; four domain refusals throw.
EXPECTED = {"qualification_case": (18,18,0), "exp_enclosure": (31,29,2),
            "tanh_squared": (5,5,0), "cubic_certificate": (5,5,0),
            "ce_certificate": (5,5,0), "law_box_gate": (4,2,2),
            "independent_exp_reference": (5,5,0),
            "independent_ce_reference": (2,2,0)}


def contains(outer, inner):
    return outer.lo <= inner.lo <= inner.hi <= outer.hi


def run(audit):
    engine = Engine(audit)
    outcomes = []
    refused = []

    def expect(label, kind, function):
        try:
            function()
        except kind as error:
            result = {"name": label, "type": type(error).__name__, "message": str(error)}
            refused.append(result)
            return result
        raise AssertionError("Expected explicit bounded refusal: "+label)

    def exp_case(x):
        value = engine.exp(x)
        reference = audit.call("independent_exp_reference", {"x":x},
                               lambda:exp_reference(x,audit.tick))
        return {"value":value,"reference":reference,"passed":contains(value,reference)}

    def zero():
        value=engine.exp(Q(0))
        return {"value":value,"passed":value==point(Q(1))}

    def crossing():
        value=engine.tanh_squared(Interval(Q(-1,3),Q(1,2)))
        e=audit.call("independent_exp_reference",{"x":Q(1)},
                     lambda:exp_reference(Q(1),audit.tick))
        reference=Interval(Q(0),((e.hi-1)/(e.hi+1))**2)
        return {"value":value,"reference":reference,
                "passed":value.lo==0 and contains(value,reference)}

    def even():
        a=engine.tanh_squared(point(Q(1,3)))
        b=engine.tanh_squared(point(Q(-1,3)))
        return {"positive":a,"negative":b,"passed":a==b and 0<a.lo<a.hi<1}

    def cubic_exact():
        # F(1/2)=141/256 for rho=3/32,kappa=1/32, independently expanded.
        result=engine.cubic_certificate(point(Q(141,256)),Q(3,32),Q(1,32),Q(1,2),Q(1,1<<42))
        return {"value":result,"expected":Q(1,2),"passed":contains(result,point(Q(1,2)))}

    def cubic_range():
        a,b=Q(1,2)-Q(1,1<<45),Q(1,2)+Q(1,1<<45)
        # Hand algebra for (35*y+y^3)/32, separate from polynomial().
        rhs=Interval((35*a+a**3)/32,(35*b+b**3)/32)
        result=engine.cubic_certificate(rhs,Q(3,32),Q(1,32),Q(1,2),Q(1,1<<42))
        return {"value":result,"exact_roots":Interval(a,b),"passed":contains(result,Interval(a,b))}

    def ce_case(values,weights):
        reference=audit.call("independent_ce_reference",{"values":values,"weights":weights},
                            lambda:ce_reference(values,weights,audit.tick))
        hint=candidate_from_reference(reference)
        value=engine.ce(tuple(point(x) for x in values),hint,RADIUS,rational_weights=weights)
        return {"value":value,"reference":reference,"passed":contains(value,reference)}

    def zero_support():
        value=engine.ce((point(Q(3,5)),point(Q(-100)),point(Q(100))),Q(3,5),RADIUS,
                        log_weights=(Q(0),None,None))
        return {"value":value,"expected":Q(3,5),"passed":contains(value,point(Q(3,5)))}

    def rejected_cubic():
        r=expect("bad_cubic_hint",Refused,lambda:engine.cubic_certificate(
            point(Q(141,256)),Q(3,32),Q(1,32),Q(3,4),RADIUS))
        return {"refusal":r,"passed":True}

    def rejected_ce():
        r=expect("bad_ce_hint",Refused,lambda:engine.ce((point(Q(1,2)),),Q(3,4),RADIUS,
                                                       rational_weights=(Q(1),)))
        return {"refusal":r,"passed":True}

    def rejected_domain():
        r=expect("exp17",Refused,lambda:engine.exp(Q(17)))
        return {"refusal":r,"passed":True}

    def rejected_laws():
        a=expect("zero_weight",Refused,lambda:engine.law_gate((Q(0),Q(1)),(Q(-1),Q(1))))
        b=expect("same_increment",Refused,lambda:engine.law_gate((Q(1),Q(1)),(Q(1),Q(1))))
        return {"refusals":(a,b),"passed":True}

    def rejected_bits():
        r=expect("overlarge_rational",Limited,lambda:engine.exp(Q(1<<8193)))
        return {"refusal":r,"passed":True}

    def two_levels():
        w,x=(Q(1),Q(3)),(Q(-1),Q(1))
        c=(Q(1,8),Q(0),Q(3,16));fee=Q(1,100)
        first_exact=Q(4,9)-fee
        first=engine.c0(w,x,(point(Q(1,2)),)*2,fee,Q(4,9),Q(1,1<<42),c)
        second_cubic=Q(8,9)*first_exact
        second_exact=second_cubic-fee
        second=engine.c0(w,x,(first,first),fee,second_cubic,Q(1,1<<40),c)
        final=engine.ce((second,second),second_exact,RADIUS,rational_weights=(Q(1,2),)*2)
        return {"first":first,"second":second,"context":final,
                "expected_first":first_exact,"expected_final":second_exact,
                "passed":contains(first,point(first_exact)) and contains(second,point(second_exact))
                           and contains(final,point(second_exact))}

    functions=(zero,lambda:exp_case(Q(16)),lambda:exp_case(Q(-16)),
        lambda:exp_case(Q(1,3)),lambda:exp_case(Q(-1,3)),crossing,even,cubic_exact,cubic_range,
        lambda:ce_case((Q(0),Q(1,4)),(Q(3,4),Q(1,4))),
        lambda:ce_case((Q(1,3),),(Q(3,4),)),zero_support,rejected_cubic,rejected_ce,
        rejected_domain,rejected_laws,rejected_bits,two_levels)
    for name,function in zip(NAMES,functions):
        result=audit.call("qualification_case",{"name":name},function)
        if result.get("passed") is not True:
            raise AssertionError("Recorded interval qualification failed: "+name)
        outcomes.append({"name":name,"return":result})
        audit.flush("QUALIFICATION_CASE_"+name)
    if len(outcomes)!=18 or len(refused)!=6 or audit.counts()["records"]!=152:
        raise AssertionError("Fixed qualification/refusal matrix differs")
    counts=audit.counts()["calls"]
    if set(counts)!=set(EXPECTED) or any(
        counts[k]["requested"]!=n or counts[k]["attempted"]!=n or
        counts[k]["returned"]!=r or counts[k]["returned_recorded"]!=r or
        counts[k]["exceptions"]!=e for k,(n,r,e) in EXPECTED.items()):
        raise AssertionError("Fixed pure logical-call matrix differs")
    audit.check()
    return {"schema":"ndu.saved-reference.rational-qualification.v1",
            "passed":True,"cases":tuple(outcomes),"case_names":NAMES,
            "case_count":18,"expected_refusals":tuple(refused),"expected_refusal_count":6,
            "logical_requests":75,"actual_returns":71,
            "expected_role_counts":EXPECTED,
            "read_saved_RESULT":False,"native_model_tree_targets":0}
