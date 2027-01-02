"""Five frozen policy-frontier cases; independent rational witnesses, no reference roots."""
from dataclasses import replace
from fractions import Fraction as F
from math import isqrt

from exact_law import Profile,Direction,fraction_json
from directed_decimal import I
from policy_schema import Leaf,Mark,Action,Choice,Problem
from policy_select import select_root


def profile(beta=0.0):
    return Profile(1.0,1.0,0.0,beta,0.0)


def deterministic(label,child):
    return Action(label,profile(),Direction(),child,(Mark(child,0.0),))


def cases():
    first=Problem("root",{
        "fixed":Leaf(F(-1),F(0)),
        "zero":Leaf(F(0),F(0)),
        "negative":Leaf(F(-1,5),F(1)),
        "child":Choice("child",(deterministic("higher","zero"),
                                 deterministic("lower","negative"))),
        "root":Choice("root",(Action("evaluate",profile(3.0),Direction(),
                                      "fixed",(Mark("child",0.5),)),))})
    tie=Problem("root",{
        "minus":Leaf(F(-1),F(-1)),"plus":Leaf(F(-1),F(1)),
        "root":Choice("root",(deterministic("minus","minus"),
                               deterministic("plus","plus")))})
    tiny=Problem("root",{
        "negative":Leaf(F(-1),F(0)),"zero":Leaf(F(0),F(0)),
        "root":Choice("root",(
            Action("B",profile(),Direction(),"negative",(Mark("zero",0.0),)),
            Action("A",profile(),Direction(),"negative",(Mark("zero",2.0**-55),))))})
    repeated=Problem("root",{
        "first":Leaf(F(-1),F(1,2)),"second":Leaf(F(-3,2),F(-1)),
        "child":Choice("child",(deterministic("A","first"),deterministic("B","second"))),
        "root":Choice("root",(Action("evaluate",profile(1.0),Direction(),"child",
            (Mark("child",0.25,0.0,0.25,0.125),
             Mark("child",0.125,0.0,0.5,-0.0625))),))})
    coupled=Problem("root",{
        "zero":Leaf(F(0),F(0)),"negative":Leaf(F(-2),F(0)),
        "left":Choice("shared",(deterministic("A","zero"),
                                deterministic("B","negative"))),
        "right":Choice("shared",(deterministic("A","negative"),
                                 deterministic("B","zero"))),
        "root":Choice("root",(Action("evaluate",profile(),Direction(),
                                      "left",(Mark("right",0.5),)),))})
    return [
        ("nonmonotone_child_choice",first,4,4,0),
        ("exact_point_tie",tie,2,2,0),
        ("sub_ulp_true_gap",tiny,2,2,0),
        ("repeated_marks_one_child",repeated,4,4,0),
        ("shared_decision_key",coupled,8,6,2)]


def within(box,value):
    return F(box.lo)<=value<=F(box.hi)


def range_within(box,bounds):
    return within(box,bounds[0]) and within(box,bounds[1])


def record_contains(record,value):
    return F(record["lower"])<=value<=F(record["upper"])


def square_bracket(n,work):
    scale=2**512
    radicand=n*scale*scale
    work.rational_square_witnesses+=1
    lower=isqrt(radicand)
    assert lower*lower<radicand<(lower+1)*(lower+1)
    a,b=F(lower,scale),F(lower+1,scale)
    return a,b,{"integer":n,"scale_power":512,"integer_lower":str(lower),
        "lower":fraction_json(a),"upper":fraction_json(b),
        "exact_integer_square_inequalities_checked":True}


def reference_interval(bounds):
    return {"lower":fraction_json(bounds[0]),"upper":fraction_json(bounds[1])}


def check(name,computed,roots,selection,compiled,budget,progress):
    assert len(roots)==2
    by_witness=lambda key,label:next(c for c in roots if dict(c.plan.witness).get(key)==label)
    result={}
    if name=="nonmonotone_child_choice":
        low,high=by_witness("child","lower"),by_witness("child","higher")
        assert selection["status"]=="UNIQUE_GLOBAL_BRANCH"
        assert selection["selected_candidate"]==low.plan.identity
        child=next(c for c in computed.values() if c.plan.node=="child"
                   and dict(c.plan.witness)["child"]=="lower")
        assert within(child.value,F(-1,10)) and within(child.tangent,F(1,2))
        assert child.exact_value==F(-1,10) and child.exact_tangent==F(1,2)
        a,b,s481=square_bracket(481,budget.work)
        c,d,s5=square_bracket(5,budget.work)
        low_value=((49-3*b)/40,(49-3*a)/40)
        high_value=((5-3*d)/4,(5-3*c)/4)
        low_jvp=((1-27/a)/8,(1-27/b)/8)
        assert low_value[0]>high_value[1]
        assert range_within(low.value,low_value) and range_within(high.value,high_value)
        assert range_within(low.tangent,low_jvp)
        assert low.exact_value is None and high.exact_value is None
        wide=I(I.rational(F(-1)).lo,I.rational(F(0)).hi)
        for value in roots:
            assert wide.lo<=value.value.lo<=value.value.hi<=wide.hi
        projected=[replace(value,value=wide,exact_value=None,exact_tangent=None) for value in roots]
        uncertain=select_root(projected,compiled.alphabets,budget.work)
        assert uncertain["status"]=="UNSEPARATED_ACTIVE_HULL"
        assert uncertain["selected_candidate"] is None
        assert set(uncertain["possible_active"])=={r.plan.identity for r in roots}
        assert uncertain["jvp_interval"]["lower"]==str(min(c.tangent.lo for c in roots))
        assert uncertain["jvp_interval"]["upper"]==str(max(c.tangent.hi for c in roots))
        result={"selected_locally_lower_child":True,"terminal_leaf":fraction_json(F(-1,5)),
            "terminal_direction":fraction_json(F(1)),"child_direction":fraction_json(F(1,2)),
            "sqrt481":s481,"sqrt5":s5,"independent_selected_value":reference_interval(low_value),
            "independent_rejected_value":reference_interval(high_value),
            "independent_selected_jvp":reference_interval(low_jvp),
            "jvp_formula":"(1-27/sqrt(481))/8",
            "coarsened_root_view":{"selection":uncertain,"value_box":wide.json(),
                "contains_original_certificates":True,"additional_roots":0,
                "additional_enclosures":0,"kind":"conservative_comparison_view_only"}}
    elif name=="exact_point_tie":
        assert selection["status"]=="EXACT_POINT_TIE_DIRECTIONAL_MAX"
        assert selection["exact_point_tie_proved"]
        assert all(c.exact_value==F(-1,2) for c in roots)
        plus=by_witness("root","plus")
        assert selection["unique_directional_candidate"]==plus.plan.identity
        assert record_contains(selection["jvp_interval"],F(1,2))
        assert plus.exact_tangent==F(1,2)
        assert by_witness("root","minus").exact_tangent==F(-1,2)
        result={"exact_value":fraction_json(F(-1,2)),
            "right_directional_max":fraction_json(F(1,2)),
            "active_branches":["minus","plus"],"unique_value_branch":False}
    elif name=="sub_ulp_true_gap":
        a,b=by_witness("root","A"),by_witness("root","B")
        gap=F(1,2**56)
        assert roots[0] is b
        assert a.record["point_result"]["value"]==b.record["point_result"]["value"]==-0.5
        assert a.exact_value==F(-1,2)+gap and b.exact_value==F(-1,2)
        assert a.value.lo>b.value.hi
        assert selection["status"]=="UNIQUE_GLOBAL_BRANCH"
        assert selection["selected_candidate"]==a.plan.identity
        assert not selection["exact_point_tie_proved"]
        result={"first_enumerated_action":"B","correct_action":"A",
            "same_F64_proposal_value":-0.5,"exact_rate":fraction_json(F(1,2**55)),
            "exact_value_gap":fraction_json(gap),"strict_interval_separation":True}
    elif name=="repeated_marks_one_child":
        assert selection["status"]=="UNIQUE_GLOBAL_BRANCH"
        assert selection["selected_candidate"]==by_witness("child","A").plan.identity
        for value in roots:
            record=value.record
            assert record["distinct_child_count"]==1 and record["mark_count"]==2
            assert record["source_index"]==0 and record["destination_indices"]==[0,0]
            law=record["interval_certificate"]["law"]
            assert len(law["pair_records"])==3
            assert all(p["same_child"] for p in law["pair_records"])
            assert record_contains(law["variance"],F(1,32))
            assert record_contains(law["variance_jvp"],F(1,512))
        result={"joint_child_candidates":2,"independent_mark_combination_count_not_used":8,
            "exact_random_fee_variance":fraction_json(F(1,32)),
            "exact_random_fee_variance_jvp":fraction_json(F(1,512)),
            "all_three_atoms_share_same_child_candidate":True}
    elif name=="shared_decision_key":
        assert selection["status"]=="EXACT_POINT_TIE_DIRECTIONAL_MAX"
        conflicts=progress["planning"]["conflicts"]
        assert len(conflicts)==2 and all(c["conflict"]["key"]=="shared" for c in conflicts)
        assert {dict(c.plan.witness)["shared"] for c in roots}=={"A","B"}
        assert all(c.exact_value==F(-1,4) and c.exact_tangent==0 for c in roots)
        for root in roots:
            labels={dict(child.witness)["shared"] for child in root.plan.children}
            assert len(labels)==1
        assert all(c["proposal_calls"]==c["enclosure_calls"]==0 for c in conflicts)
        result={"compatible_bindings":["AA","BB"],"rejected_bindings":["AB","BA"],
            "exact_common_value":fraction_json(F(-1,4)),"exact_directional_max":fraction_json(F(0)),
            "incompatible_combinations_rejected_before_numeric_calls":True}
    else:
        raise AssertionError("unknown frozen case")
    return result
