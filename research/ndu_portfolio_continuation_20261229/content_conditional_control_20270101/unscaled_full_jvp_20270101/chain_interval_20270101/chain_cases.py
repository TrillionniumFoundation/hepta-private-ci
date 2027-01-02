"""Declared fixed-chain and algebraic boundary cases; no reference inverse calls."""
from decimal import Decimal as D
from fractions import Fraction as F
from exact_law import Profile, Direction, word, fraction_json
from directed_decimal import I
from interval_law import ChainWork, euler_law, law_record
from interval_node import euler_interval_node, ChainBound


def leaf(value,name,work):
    return I.rational(word(value,name,work))


def contains(box,value):
    return F(box.lo)<=value<=F(box.hi)


def point_radius(box,value):
    x=F.from_float(value)
    return max(abs(x-F(box.lo)),abs(x-F(box.hi)))


def feasible_neighborhood(case):
    radius=F(1,16)
    def ends(x,dx):
        a,b=F.from_float(float(x)),F.from_float(float(dx))
        return min(a-radius*b,a+radius*b),max(a-radius*b,a+radius*b)
    for x,dx in zip(case["terminal"],case["terminal_direction"]):
        assert ends(x,dx)[1]<0
    for stage,h in enumerate(case["steps"]):
        hlo,hhi=ends(h,case["step_direction"][stage]);assert hlo>0
        for name in ("beta","c"):
            assert ends(case["profile"][name],case["direction"][name])[0]>0
        rho,lam=case["profile"]["rho"],case["profile"]["lam"]
        drho,dlam=case["direction"]["rho"],case["direction"]["lam"]
        assert ends(lam,dlam)[0]>0
        assert F.from_float(rho)-F.from_float(lam)-radius*abs(F.from_float(drho)-F.from_float(dlam))>0
        for tr in case["transitions"]:
            qhi=F(0)
            for q,dq in zip(tr["rates"],tr["rate_direction"]):
                lo,hi=ends(q,dq);assert lo>0;qhi+=hi
            for fee,df in zip(tr["fees"],tr["fee_direction"]):
                assert ends(fee,df)[0]>0
            assert hhi*qhi<1
    assert sum((F.from_float(x) for x in case["step_direction"]),F(0))==0
    return {"radius":fraction_json(radius),"two_sided_feasible":True,
        "fixed_total_horizon":fraction_json(sum((F.from_float(x) for x in case["steps"]),F(0)))}


def fixed_chain(sealed,historical,work,progress):
    case=sealed["fixture"]
    assert case==historical["fixture"] and case["kind"]=="recursive"
    count=len(case["terminal"])
    assert 1<=count<=8 and 1<=len(case["steps"])<=8
    assert [tr["source"] for tr in case["transitions"]]==list(range(count))
    proposals={row["stage"]:row for row in sealed["actual"]["backward_path"]}
    assert set(proposals)==set(range(len(case["steps"])))
    neighborhood=feasible_neighborhood(case)
    values=[leaf(x,"terminal_value",work) for x in case["terminal"]]
    tangents=[leaf(x,"terminal_tangent",work) for x in case["terminal_direction"]]
    progress["leaves"]=[{"state":i,"value":u.json(),"tangent":z.json()} for i,(u,z) in enumerate(zip(values,tangents))]
    progress["stages"]=[]
    for stage in reversed(range(len(case["steps"]))):
        p=Profile(**dict(case["profile"],h=case["steps"][stage]))
        d=Direction(**dict(case["direction"],h=case["step_direction"][stage]))
        proposed=proposals[stage]
        assert proposed["h"]==p.h and proposed["dh"]==d.h and len(proposed["nodes"])==count
        log={"stage":stage,"children":[{"state":i,"value":u.json(),"tangent":z.json()}
            for i,(u,z) in enumerate(zip(values,tangents))],"nodes":[]}
        progress["stages"].append(log)
        next_values=[];next_tangents=[]
        for state,tr in enumerate(case["transitions"]):
            point=proposed["nodes"][state]
            u,z,record=euler_interval_node(p,d,values,tangents,tr["source"],tr["destinations"],
                tr["rates"],tr["rate_direction"],tr["fees"],tr["fee_direction"],
                point["value"],point["jvp"],work=work)
            record["source_state"]=state
            log["nodes"].append(record);next_values.append(u);next_tangents.append(z)
        values,tangents=next_values,next_tangents
    point=proposals[0]["nodes"][0]
    eu,ez=point_radius(values[0],point["value"]),point_radius(tangents[0],point["jvp"])
    assert eu<=F(1,2**45)*(1+abs(F.from_float(point["value"])))
    assert ez<=F(1,2**42)*(1+abs(F.from_float(point["jvp"])))
    reference=F(historical["reference_value"])
    errors=[abs(F(row["central_jvp"])-F.from_float(point["jvp"])) for row in historical["central_differences"]]
    assert len(errors)==8 and min(errors[-3:])<F("2e-11")*(1+abs(F.from_float(point["jvp"])))
    assert contains(values[0],reference)
    return {"value_interval":values[0].json(),"jvp_interval":tangents[0].json(),
        "point_value":point["value"],"point_jvp":point["jvp"],
        "final_value_error_upper":fraction_json(eu),"final_jvp_error_upper":fraction_json(ez),
        "chain_certificate_scope":"fixed_policy_chain_from_the_declared_leaf_enclosures",
        "child_midpoints_used_for_propagation":False,"neighborhood":neighborhood,
        "old_reference_value_contained_diagnostic":True,
        "old_reference_is_not_an_outward_certificate":True,
        "old_last_three_difference_min_error":fraction_json(min(errors[-3:])),
        "new_reference_inverse_solves":0}


def zero_rate_boundary(work):
    p,d=Profile(.25,0.,0.,.5,0.),Direction()
    values=[leaf(-.7,"boundary_terminal",work),leaf(-.2,"boundary_terminal",work)]
    tangents=[leaf(0.,"boundary_tangent",work),leaf(0.,"boundary_tangent",work)]
    y0,y1,fee,h,beta=map(F.from_float,(-.7,-.2,.1,.25,.5))
    delta=y1-fee-y0
    dmean=h*delta;dvariance=h*delta*delta
    expected=dmean-beta*dvariance/2
    u,z,record=euler_interval_node(p,d,values,tangents,0,[1],[0.],[1.],[.1],[0.],
        float(y0),float(expected),work=work)
    assert contains(u,y0) and contains(z,expected)
    assert F(record["law"]["variance"]["lower"])==F(record["law"]["variance"]["upper"])==0
    assert F(record["law"]["variance_jvp"]["lower"])<=dvariance<=F(record["law"]["variance_jvp"]["upper"])
    assert dvariance>0 and record["law"]["probabilities"][1]["numerator"]=="0"
    assert work.zero_probability_pair_visits==1
    return {"record":record,"exact_value":fraction_json(y0),"exact_jvp":fraction_json(expected),
        "exact_variance_jvp":fraction_json(dvariance),"right_feasible_t_interval":["0","1/16"],
        "zero_probability_derivative_pair_retained":True}


def wide_input_rejection(work):
    values=[I(D("-.9"),D("-.1"))]
    tangents=[I(D(-10),D(10))]
    try:
        euler_interval_node(Profile(1.,0.,0.,0.,0.),Direction(),values,tangents,0,[0],
            [0.],[0.],[0.],[0.],-.5,0.,work=work)
    except ChainBound as error:
        assert error.reason=="parent_value_error_gate"
        assert work.node_enclosure_attempts==1 and work.rejected_node_enclosures==1
        assert work.accepted_node_enclosures==0
        return {"expected_rejection":True,"reason":error.reason,"record":error.record,
                "work_at_error":error.work_after}
    raise AssertionError("wide interval incorrectly certified")


def algebraic_cases(rows):
    work=ChainWork()
    first={"name":"crossing_zero_square","work":work,"passed":False}
    rows.append(first)
    values=[I(D("-.7"),D("-.3")),I(D("-.6"),D("-.2"))]
    tangents=[I.rational(F(0)),I.rational(F(0))]
    _,_,law=euler_law(Profile(1.,0.,0.,0.,0.),Direction(),values,tangents,0,[1],
        [.5],[0.],[0.],[0.],work)
    assert law["variance"].lo==0 and law["variance"].hi==D(".0625")
    assert law["pair_records"][0]["delta_value_squared"]["lower"]=="0"
    first.update(law=law_record(law),passed=True)
    work=ChainWork()
    second={"name":"same_child_random_fee","work":work,"passed":False}
    rows.append(second)
    values=[I(D("-.8"),D("-.4"))];tangents=[I(D("-.1"),D(".2"))]
    _,_,law=euler_law(Profile(.4,0.,0.,0.,0.),Direction(),values,tangents,0,[0],
        [.5],[0.],[.23],[.1],work)
    h,q,fee,df=map(F.from_float,(.4,.5,.23,.1));p=h*q
    expected_v=p*(1-p)*fee*fee
    expected_dv=2*p*(1-p)*fee*df
    assert contains(law["variance"],expected_v) and contains(law["variance_jvp"],expected_dv)
    assert F(law["variance"].hi)-F(law["variance"].lo)<F("1e-90")
    assert work.same_child_cancellations==1
    second.update(law=law_record(law),passed=True,
        exact_variance=fraction_json(expected_v),exact_variance_jvp=fraction_json(expected_dv))
    return rows
